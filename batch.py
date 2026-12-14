from collections import Counter, defaultdict
from collections.abc import Callable, Collection, Mapping
from dataclasses import dataclass, replace
from pathlib import Path
from queue import Empty, Queue
from threading import Event, Lock, Thread
import os
import stat
import unicodedata

from i18n import tr
from audio_engine import AUDIO_EXTENSIONS, Aligner, prepare_audio
from lyrics import countdown_starts, parse_lyrics, read_lrc, read_lyrics, render_lrc, save_lrc, save_text
from online_lyrics import AudioDurationUnavailable, LyricsSearch


LABELS = {'saved': 'Создано', 'existing': 'LRC уже есть', 'missing': 'Без текста',
          'ambiguous': 'Несколько совпадений', 'error': 'Ошибки'}
SONG_LABELS = {**LABELS, 'saved': 'LRC сохранён', 'error': 'Ошибка', 'queued': 'В очереди',
               'search': 'Ищет текст', 'ready': 'Текст загружен', 'align': 'Синхронизация', 'stopped': 'В ожидании'}
LOOKUP_WORKERS = 2


@dataclass(frozen=True)
class BatchOptions:
    language: str
    model: str
    enhanced: bool
    countdown: bool
    search_online: bool = False


@dataclass(frozen=True)
class BatchEntry:
    path: Path
    outcome: str
    note: str = ''


@dataclass(frozen=True)
class FolderSong:
    audio: Path
    transcript: Path | None
    lrc: Path | None
    state: str
    note: str = ''
    weak_positions: frozenset[tuple[int, int]] = frozenset()


@dataclass
class BatchReport:
    folder: Path
    entries: list[BatchEntry]
    remaining: int = 0
    cancelled: bool = False

    def summary(self) -> str:
        counts = Counter(entry.outcome for entry in self.entries)
        parts = [f'{tr(LABELS[outcome])}: {counts[outcome]}' for outcome in LABELS if counts[outcome]]
        if self.remaining:
            parts.append(tr('Осталось: {0}', self.remaining))
        if self.cancelled:
            parts.insert(0, tr('Обработка остановлена'))
        return '. '.join(parts) + '.' if parts else tr('Аудиофайлы поддерживаемых форматов не найдены.')


def _name(path: Path) -> str:
    return unicodedata.normalize('NFC', path.stem.casefold())


def walk_music_files(folder: Path, stop: Event, scan_error):
    pending = [folder]
    while pending and not stop.is_set():
        directory = pending.pop()
        try:
            with os.scandir(directory) as listing:
                entries = sorted(listing, key=lambda entry: entry.name.casefold())
        except OSError as error:
            scan_error(error)
            continue
        subdirs = []
        for entry in entries:
            if stop.is_set():
                break
            try:
                if entry.is_symlink():
                    continue
                if entry.is_dir(follow_symlinks=False):
                    # Windows junctions can point outside the selected folder.
                    if os.name != 'nt' or not (entry.stat(follow_symlinks=False).st_file_attributes
                                               & stat.FILE_ATTRIBUTE_REPARSE_POINT):
                        subdirs.append(Path(entry.path))
                    continue
            except OSError as error:
                scan_error(error)
                continue
            yield Path(entry.path)
        pending.extend(reversed(subdirs))


def _scan_folder(folder: Path, stop: Event, report: BatchReport, search_online: bool) -> list[FolderSong]:
    audio = []
    texts = defaultdict(list)
    local_texts = defaultdict(list)
    saved = {}

    def scan_error(error: OSError) -> None:
        report.entries.append(BatchEntry(Path(error.filename or folder), 'error', str(error)))

    for path in walk_music_files(folder, stop, scan_error):
        extension = path.suffix.casefold()
        if extension in AUDIO_EXTENSIONS:
            audio.append(path)
        elif extension == '.txt':
            name = _name(path)
            texts[name].append(path)
            local_texts[path.parent, name].append(path)
        elif extension == '.lrc':
            saved[path.parent, _name(path)] = path

    names = Counter(map(_name, audio))
    targets = Counter((path.parent, _name(path)) for path in audio)
    songs = []
    for track in audio:
        name = _name(track)
        target_key = (track.parent, name)
        local = local_texts.get(target_key, [])
        candidates = texts.get(name, [])
        transcript = local[0] if len(local) == 1 else None
        if transcript is None and len(candidates) == 1 and names[name] == 1:
            transcript = candidates[0]
        lrc = saved.get(target_key)
        if lrc is not None:
            song = FolderSong(track, transcript, lrc, 'existing')
        elif targets[target_key] > 1:
            song = FolderSong(track, transcript, None, 'ambiguous', tr('У нескольких аудиофайлов общее имя LRC.'))
        elif transcript is not None or (not candidates and search_online):
            song = FolderSong(track, transcript, None, 'queued')
        elif candidates:
            song = FolderSong(track, None, None, 'ambiguous', tr('Уточните имена аудиофайлов или TXT.'))
        else:
            song = FolderSong(track, None, None, 'missing')
        songs.append(song)
    return songs


def inspect_folder(folder: Path, stop: Event, search_online: bool) -> tuple[BatchReport, list[FolderSong]]:
    folder = folder.resolve(strict=True)
    report = BatchReport(folder, [])
    return report, _scan_folder(folder, stop, report, search_online)


def process_folder(folder: Path, preview: Path, aligner: Aligner, options: BatchOptions,
                   stop: Event, status: Callable[[str], None], *, search: LyricsSearch | None = None,
                   inventory: Callable[[Path, list[FolderSong]], None] | None = None,
                   changed: Callable[[FolderSong], None] | None = None,
                   selected: Collection[Path] | None = None, replace_lrcs: Mapping[Path, bytes] | None = None,
                   drafts: Mapping[Path, str] | None = None, paused: Event | None = None) -> BatchReport:
    report, songs = inspect_folder(folder, stop, options.search_online)
    drafts = drafts if selected is not None and drafts else {}
    replace_lrcs = replace_lrcs or {}
    if selected is not None:
        target_counts = Counter((song.audio.parent, _name(song.audio)) for song in songs)
        found = {song.audio for song in songs}
        songs = [song for song in songs if song.audio in selected]
        if not stop.is_set():
            songs.extend(FolderSong(path, None, None, 'error', tr('Аудиофайл больше не найден в папке.'))
                         for path in selected if path not in found)
        for index, song in enumerate(songs):
            if song.state == 'error' or not (song.lrc in replace_lrcs if song.lrc is not None else song.audio in drafts):
                continue
            if target_counts[song.audio.parent, _name(song.audio)] > 1:
                songs[index] = replace(song, state='ambiguous', note=tr('У нескольких аудиофайлов общее имя LRC.'))
            else:
                songs[index] = replace(song, state='queued', note='')
    if inventory is not None:
        inventory(report.folder, songs)
    local = [song for song in songs if song.state == 'queued' and (song.transcript or song.lrc or song.audio in drafts)]
    online = [song for song in songs if song.state == 'queued' and not (song.transcript or song.lrc or song.audio in drafts)]
    report.entries.extend(BatchEntry(song.audio, song.state, song.note) for song in songs if song.state != 'queued')
    total = report.remaining = len(local) + len(online)
    search = search or LyricsSearch()
    tasks: Queue[FolderSong] = Queue()
    ready: Queue[FolderSong | None] = Queue()
    report_lock = Lock()
    abort = Event()
    model_ready = False

    def stopped() -> bool:
        return stop.is_set() or abort.is_set()

    def wait_turn() -> bool:
        # Leave active requests and writes intact. Cancellation must also wake
        # paused workers when a failed model load aborts the whole batch.
        while paused is not None and paused.is_set() and not stopped():
            stop.wait(0.1)
        return not stopped()

    def publish(song: FolderSong) -> None:
        if changed is not None:
            changed(song)

    def finish(song: FolderSong, outcome: str, note: str = '', lrc: Path | None = None) -> None:
        detail = ' '.join(filter(None, (song.note, note)))
        with report_lock:
            report.entries.append(BatchEntry(lrc if outcome == 'saved' else song.audio, outcome, detail))
            report.remaining -= 1
        publish(replace(song, state=outcome, note=detail, lrc=lrc or song.lrc))

    def lookup(song: FolderSong, probe_preview: Path) -> None:
        target = song.audio.with_suffix('.lrc')
        transcript = song.audio.with_suffix('.txt')
        if target.is_file():
            finish(song, 'existing', lrc=target)
            return
        if transcript.is_file():
            updated = replace(song, transcript=transcript, state='ready')
        else:
            publish(replace(song, state='search'))
            try:
                match = search.find(song.audio, cancelled=stopped)
            except AudioDurationUnavailable:
                if stopped():
                    return
                match = search.find(prepare_audio(song.audio, probe_preview), cancelled=stopped)
            if stopped():
                return
            if target.is_file():
                finish(song, 'existing', lrc=target)
                return
            if match is None:
                finish(song, 'missing', tr('В онлайн-источниках нет подходящего текста.'))
                return
            parse_lyrics(match.text)
            note = tr('Текст из {0} сохранён рядом с песней.', match.source)
            try:
                save_text(transcript, match.text, replace_existing=False)
            except FileExistsError:
                note = ''
            updated = replace(song, transcript=transcript, state='ready', note=note)
        publish(updated)
        ready.put(updated)

    def lookup_worker(slot: int) -> None:
        probe_preview = preview.with_name(f'{preview.stem}-lookup-{slot}{preview.suffix}')
        try:
            while not stopped():
                try:
                    song = tasks.get_nowait()
                except Empty:
                    return
                if not wait_turn():
                    return
                try:
                    lookup(song, probe_preview)
                except Exception as error:
                    if not stopped():
                        finish(song, 'error', str(error) or type(error).__name__)
        finally:
            ready.put(None)

    def align_song(song: FolderSong) -> None:
        nonlocal model_ready
        if not wait_turn():
            return
        with report_lock:
            index = total - report.remaining + 1
        prefix = f'{index}/{total} · {song.audio.name}'
        target = song.lrc or song.audio.with_suffix('.lrc')
        try:
            if song.lrc is not None:
                original = replace_lrcs[target]
                if target.read_bytes() != original:
                    raise ValueError(tr('LRC изменился после подтверждения. Запустите синхронизацию ещё раз.'))
            elif target.is_file():
                finish(song, 'existing', lrc=target)
                return
            if song.audio in drafts:
                lines = parse_lyrics(drafts[song.audio])
            elif song.lrc is not None:
                lines = read_lrc(target).lines
            else:
                lines = parse_lyrics(read_lyrics(song.transcript))
            publish(replace(song, state='align'))
            status(tr('{0} · Чтение аудио…', prefix))
            audio = prepare_audio(song.audio, preview)
            if not model_ready:
                try:
                    aligner.load(options.model, status)
                except Exception as error:
                    finish(song, 'error', tr('Загрузка модели. {0}', error))
                    abort.set()
                    return
                model_ready = True
            marks, ends, weak = aligner.run(audio, lines, options.language, options.model,
                                            lambda message: status(f'{prefix} · {message}'))
            cues = countdown_starts([row[0] for row in marks], ends) if options.countdown else None
            if song.lrc is not None and target.read_bytes() != original:
                raise ValueError(tr('LRC изменился во время синхронизации. Запустите её ещё раз.'))
            save_lrc(target, render_lrc(lines, marks, options.enhanced, cues), replace_existing=song.lrc is not None)
        except FileExistsError:
            finish(song, 'existing', lrc=target)
        except Exception as error:
            finish(song, 'error', str(error) or type(error).__name__)
        else:
            checked = replace(song, weak_positions=getattr(weak, 'positions', frozenset()))
            finish(checked, 'saved', tr('Метки для проверки: {0}.', weak) if weak else '', target)

    for song in online:
        tasks.put(song)
    workers = []
    try:
        for slot in range(min(LOOKUP_WORKERS, len(online))):
            worker = Thread(target=lookup_worker, args=(slot,), daemon=True)
            worker.start()
            workers.append(worker)
        for song in local:
            if stopped():
                break
            align_song(song)
        waiting = len(workers)
        if waiting and not stopped():
            status(tr('Поиск текстов онлайн…'))
        while waiting and not stopped():
            try:
                song = ready.get(timeout=0.1)
            except Empty:
                continue
            if song is None:
                waiting -= 1
            elif not stopped():
                align_song(song)
                if waiting and not stopped():
                    status(tr('Поиск остальных текстов онлайн…'))
    finally:
        abort.set()
        for worker in workers:
            worker.join()
    report.cancelled = stop.is_set() and (report.remaining > 0 or not total)
    return report
