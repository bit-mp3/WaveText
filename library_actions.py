from collections import Counter, defaultdict
import ctypes
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
import os
import shutil
import stat
from tempfile import NamedTemporaryFile
import unicodedata

from av.error import FFmpegError

from i18n import ReportText, tr
from audio_engine import AUDIO_EXTENSIONS, check_audio, read_track_details
from batch import FolderSong, inspect_folder, walk_music_files
from lyrics import read_lrc


def search_words(value: str) -> list[str]:
    text = unicodedata.normalize('NFKC', value).casefold().replace('ё', 'е')
    return ''.join(char if char.isalnum() else ' ' for char in text).split()


@dataclass(frozen=True)
class SearchTrack:
    audio: Path
    folder: Path
    name: str


def _library_songs(folders, stop, scan_error=None):
    seen = set()
    # Give a track to its most specific saved folder when roots overlap.
    for folder in sorted(folders, key=lambda path: -len(path.parts)):
        if stop.is_set():
            return
        try:
            report, songs = inspect_folder(folder, stop, search_online=False)
        except OSError as error:
            if scan_error:
                scan_error(folder, str(error))
            continue
        if scan_error:
            for entry in report.entries:
                scan_error(entry.path, entry.note)
        for song in songs:
            if stop.is_set():
                return
            if song.audio not in seen:
                seen.add(song.audio)
                yield song, report.folder


def search_inventory(folders, stop):
    for song, folder in _library_songs(folders, stop):
        name, _ = read_track_details(song.audio, include_cover=False)
        yield SearchTrack(song.audio, folder, name)


@dataclass(frozen=True)
class AuditRow:
    label: str
    path: Path
    detail: str = ''
    folder: Path | None = None


@dataclass(frozen=True)
class AuditReport:
    summary: str
    rows: list[AuditRow]


def _sidecar_key(path: Path) -> tuple[Path, str]:
    return path.parent, unicodedata.normalize('NFC', path.stem.casefold())


@dataclass(frozen=True)
class MusicFiles:
    song: FolderSong
    files: tuple[Path, ...]
    shared: bool


def music_directory(folder: Path) -> tuple[list[Path], list[MusicFiles]]:
    directories, tracks = [], []
    sidecars = defaultdict(list)
    with os.scandir(folder) as listing:
        for entry in sorted(listing, key=lambda item: item.name.casefold()):
            if entry.is_symlink():
                continue
            path = Path(entry.path)
            if entry.is_dir(follow_symlinks=False):
                if os.name != 'nt' or not (entry.stat(follow_symlinks=False).st_file_attributes
                                           & stat.FILE_ATTRIBUTE_REPARSE_POINT):
                    directories.append(path)
            elif entry.is_file(follow_symlinks=False):
                suffix = path.suffix.casefold()
                if suffix in AUDIO_EXTENSIONS:
                    tracks.append(path)
                elif suffix in ('.lrc', '.txt'):
                    sidecars[_sidecar_key(path)].append(path)
    counts = Counter(map(_sidecar_key, tracks))
    result = []
    for path in tracks:
        key = _sidecar_key(path)
        related = sidecars[key]
        lrc = next((item for item in related if item.suffix.casefold() == '.lrc'), None)
        txt = next((item for item in related if item.suffix.casefold() == '.txt'), None)
        shared = bool(related) and (counts[key] > 1 or len(related) > len({item.suffix.casefold() for item in related}))
        result.append(MusicFiles(FolderSong(path, txt, lrc, 'existing' if lrc else 'missing'),
                                 (path, *related), shared))
    return directories, result


def audit_card(folder: Path, stop, progress) -> AuditReport:
    rows = []

    def scan_error(error):
        rows.append(AuditRow(tr('Нет доступа'), Path(error.filename or folder), str(error)))

    folder = folder.resolve(strict=True)
    audio, subtitles = [], []
    for path in walk_music_files(folder, stop, scan_error):
        suffix = path.suffix.casefold()
        if suffix in AUDIO_EXTENSIONS:
            audio.append(path)
        elif suffix == '.lrc':
            subtitles.append(path)
    audio_keys = {_sidecar_key(path) for path in audio}
    lrc_keys = {_sidecar_key(path) for path in subtitles}
    for index, path in enumerate(audio, 1):
        if stop.is_set():
            break
        progress(ReportText('Проверка аудио {0} из {1}. {2}', index, len(audio), path.name))
        if _sidecar_key(path) not in lrc_keys:
            rows.append(AuditRow(tr('Без LRC'), path))
        try:
            check_audio(path, stop)
        except (FFmpegError, OSError, ValueError) as error:
            rows.append(AuditRow(tr('Ошибка аудио'), path, str(error)))
    for index, path in enumerate(subtitles, 1):
        if stop.is_set():
            break
        progress(ReportText('Проверка LRC {0} из {1}. {2}', index, len(subtitles), path.name))
        if _sidecar_key(path) not in audio_keys:
            rows.append(AuditRow(tr('LRC без аудио'), path))
        try:
            read_lrc(path)
        except (OSError, UnicodeError, ValueError) as error:
            rows.append(AuditRow(tr('Ошибка LRC'), path, str(error)))
    summary = ReportText('Аудиофайлов: {0}. LRC: {1}. ', len(audio), len(subtitles))
    issues = ReportText('Замечаний: {0}.', len(rows)) if rows else ReportText('Замечаний нет.')
    summary = ReportText('{0}{1}', summary, issues)
    return AuditReport(summary, rows)


def _hash_audio(path: Path, size: int, stop):
    digest = sha256()
    with path.open('rb') as audio:
        before = os.fstat(audio.fileno())
        if before.st_size != size:
            raise ValueError(tr('Размер файла изменился, повторите поиск.'))
        while chunk := audio.read(1024 * 1024):
            if stop.is_set():
                return None
            digest.update(chunk)
        after = path.stat()
        if (not os.path.samestat(before, after) or before.st_size != after.st_size
                or before.st_mtime_ns != after.st_mtime_ns):
            raise ValueError(tr('Файл изменился, повторите поиск.'))
    return digest.digest()


def find_duplicates(folders, stop, progress) -> AuditReport:
    by_size = defaultdict(list)
    errors = []

    def scan_error(path, error):
        errors.append(AuditRow(tr('Не проверено'), path, str(error)))

    for song, folder in _library_songs(folders, stop, scan_error):
        try:
            size = song.audio.stat().st_size
        except OSError as error:
            scan_error(song.audio, error)
            continue
        by_size[size].append((song, folder))
    compared = [(size, song, folder) for size, entries in by_size.items() if len(entries) > 1
                for song, folder in entries]
    matches = defaultdict(list)
    for index, (size, song, folder) in enumerate(compared, 1):
        if stop.is_set():
            break
        progress(ReportText('Сравнение файлов {0} из {1}. {2}', index, len(compared), song.audio.name))
        try:
            checksum = _hash_audio(song.audio, size, stop)
        except (OSError, ValueError) as error:
            scan_error(song.audio, error)
            continue
        if checksum is not None:
            matches[checksum].append((song, folder))
    groups = [items for items in matches.values() if len(items) > 1]
    rows = [AuditRow(ReportText('Группа {0}', index), song.audio, ReportText('Есть LRC') if song.lrc else ReportText('Без LRC'), folder)
            for index, group in enumerate(groups, 1)
            for song, folder in sorted(group, key=lambda member: str(member[0].audio).casefold())]
    summary = ReportText('Групп точных дублей: {0}. Файлов в группах: {1}.', len(groups), len(rows))
    if errors:
        summary = ReportText('{0}{1}', summary, ReportText(' Не проверено: {0}.', len(errors)))
    return AuditReport(summary, rows + errors)


@dataclass(frozen=True)
class CopyTrack:
    audio: Path
    lrc: Path | None
    relative: Path


def plan_copy(folder: Path, songs: list[FolderSong]) -> list[CopyTrack]:
    tracks = []
    for song in songs:
        lrc = song.lrc if song.lrc and song.lrc.is_file() else song.audio.with_suffix('.lrc')
        tracks.append(CopyTrack(song.audio, lrc if lrc.is_file() else None, song.audio.relative_to(folder)))
    return tracks


class CopyConflict(Exception):
    pass


def _file_note(name, error):
    detail = error.args[0] if error.args and isinstance(error.args[0], ReportText) else str(error)
    return ReportText('{0}: {1}', name, detail)


def _same_contents(source: Path, target: Path) -> bool:
    if source.samefile(target):
        return True
    if source.stat().st_size != target.stat().st_size:
        return False
    with source.open('rb') as left, target.open('rb') as right:
        while chunk := left.read(1024 * 1024):
            if chunk != right.read(1024 * 1024):
                return False
        return not right.read(1)


def _copy_track(track: CopyTrack, destination: Path) -> bool:
    audio = destination / track.relative
    lrc = audio.with_suffix('.lrc')
    files = [(track.audio, audio)]
    if track.lrc is not None:
        files.append((track.lrc, lrc))
    if any(not target.resolve().is_relative_to(destination) for target in (audio, lrc)):
        raise CopyConflict(ReportText('Папка назначения ведёт за пределы выбранной папки.'))
    if track.lrc is None and (lrc.exists() or lrc.is_symlink()):
        raise CopyConflict(ReportText('В папке назначения уже есть одноимённый LRC.'))
    pending = []
    for source, target in files:
        if target.exists() or target.is_symlink():
            if not target.is_file() or not _same_contents(source, target):
                raise CopyConflict(ReportText('Уже есть другой файл «{0}».', target.name))
        else:
            pending.append((source, target))
    if not pending:
        return False
    audio.parent.mkdir(parents=True, exist_ok=True)
    _publish_files(pending)
    return True


def _remove_published(published):
    for target, original in published:
        try:
            if os.path.samestat(target.stat(), original):
                target.unlink()
        except OSError:
            continue


def _publish_files(pending):
    staged = []
    published = []
    try:
        for source, target in pending:
            with NamedTemporaryFile(dir=target.parent, prefix='.stroki-copy-', suffix='.tmp', delete=False) as handle:
                temporary = Path(handle.name)
                staged.append((temporary, target))
                with source.open('rb') as original:
                    shutil.copyfileobj(original, handle, length=1024 * 1024)
        for temporary, target in staged:
            stat = temporary.stat()
            if os.name == 'nt':
                temporary.rename(target)
            else:
                os.link(temporary, target)
            published.append((target, stat))
    except OSError:
        _remove_published(published)
        raise
    finally:
        for temporary, _ in staged:
            try:
                temporary.unlink(missing_ok=True)
            except OSError:
                continue
    return published


@dataclass
class MusicChange:
    paths: dict[Path, Path | None]
    notes: list[str]


def _validate_music_files(items, folder):
    _, contents = music_directory(folder)
    current = {item.song.audio: item for item in contents}
    valid, notes = [], []
    for item in items:
        name = item.song.audio.name
        if item.shared:
            notes.append(ReportText('{0}: один TXT или LRC подходит нескольким песням.', name))
        elif current.get(item.song.audio) != item:
            notes.append(ReportText('{0}: файлы изменились. Обновите список.', name))
        else:
            valid.append(item)
    return valid, notes


def _move_music_files(files, destination):
    outputs = [(source, destination / source.name) for source in files]
    original_stats = [source.stat() for source in files]
    published = _publish_files(outputs)
    parked = []
    try:
        for source, original in zip(files, original_stats):
            latest = source.stat()
            if (not os.path.samestat(original, latest) or original.st_size != latest.st_size
                    or original.st_mtime_ns != latest.st_mtime_ns):
                raise OSError(ReportText('Исходный файл изменился во время копирования.'))
            with NamedTemporaryFile(dir=source.parent, prefix='.stroki-move-', suffix='.tmp', delete=False) as handle:
                temporary = Path(handle.name)
            try:
                source.replace(temporary)
            except OSError:
                temporary.unlink(missing_ok=True)
                raise
            parked.append((source, temporary))
    except OSError as error:
        recovery = []
        for source, temporary in reversed(parked):
            try:
                if os.name == 'nt':
                    temporary.rename(source)
                else:
                    os.link(temporary, source)
                    temporary.unlink()
            except OSError:
                recovery.append(str(temporary))
        if recovery:
            raise OSError(ReportText('{0} Копии сохранены в папке назначения. Временные файлы: {1}.', error, ", ".join(recovery))) from error
        _remove_published(published)
        raise
    remaining = []
    for _, temporary in parked:
        try:
            temporary.unlink()
        except OSError:
            remaining.append(str(temporary))
    return remaining


def move_music(items, folder, destination, progress):
    folder, destination = folder.resolve(strict=True), destination.resolve(strict=True)
    if folder == destination:
        return MusicChange({}, [tr('Выберите другую папку назначения.')])
    valid, notes = _validate_music_files(items, folder)
    changes = {}
    with os.scandir(destination) as listing:
        occupied = {_sidecar_key(Path(entry.path))[1] for entry in listing
                    if Path(entry.name).suffix.casefold() in (*AUDIO_EXTENSIONS, '.lrc', '.txt')}
    for index, item in enumerate(valid, 1):
        source = item.song.audio
        key = _sidecar_key(source)[1]
        progress(index, len(valid), source)
        if key in occupied:
            notes.append(ReportText('{0}: в папке назначения есть файл с таким именем.', source.name))
            continue
        try:
            remaining = _move_music_files(item.files, destination)
        except OSError as error:
            notes.append(_file_note(source.name, error))
        else:
            changes[source] = destination / source.name
            occupied.add(key)
            if remaining:
                notes.append(ReportText('{0}: остались временные копии {1}.', source.name, ", ".join(remaining)))
    return MusicChange(changes, notes)


def _windows_recycle(files, hwnd):
    if os.name != 'nt':
        raise OSError(ReportText('Корзина Windows недоступна на этой системе.'))

    class ShellOperation(ctypes.Structure):
        _fields_ = [('hwnd', ctypes.c_void_p), ('function', ctypes.c_uint), ('source', ctypes.c_wchar_p),
                    ('destination', ctypes.c_wchar_p), ('flags', ctypes.c_ushort), ('aborted', ctypes.c_int),
                    ('mapping', ctypes.c_void_p), ('title', ctypes.c_wchar_p)]

    source = ctypes.create_unicode_buffer('\0'.join(map(str, files)) + '\0\0')
    operation = ShellOperation(hwnd, 3, ctypes.cast(source, ctypes.c_wchar_p), None,
                               0x0040 | 0x4000, 0, None, None)
    invoke = ctypes.windll.shell32.SHFileOperationW
    invoke.argtypes = [ctypes.POINTER(ShellOperation)]
    invoke.restype = ctypes.c_int
    ole = ctypes.windll.ole32
    status = ole.OleInitialize(None)
    if status < 0:
        raise OSError(ReportText('Не удалось открыть корзину Windows.'))
    try:
        result = invoke(ctypes.byref(operation))
    finally:
        ole.OleUninitialize()
    return result, bool(operation.aborted)


def recycle_music(items, folder, hwnd):
    valid, notes = _validate_music_files(items, folder.resolve(strict=True))
    if not valid:
        return MusicChange({}, notes)
    files = list(dict.fromkeys(path for item in valid for path in item.files))
    result, aborted = _windows_recycle(files, hwnd)
    changes = {item.song.audio: None for item in valid if not item.song.audio.exists()}
    if result or aborted or len(changes) != len(valid):
        notes.append(ReportText('Windows пропустила часть файлов или операция была отменена.'))
    for item in valid:
        deleted = [path for path in item.files if not path.exists()]
        if deleted and len(deleted) != len(item.files):
            notes.append(ReportText('{0}: удалена только часть связанных файлов.', item.song.audio.name))
    return MusicChange(changes, notes)


def copy_tracks(tracks: list[CopyTrack], destination: Path, progress) -> tuple[Counter, list[str]]:
    destination = destination.resolve(strict=True)
    counts = Counter()
    notes = []
    # Files of different audio formats still need distinct LRC basenames.
    slots = Counter(str(track.relative.with_suffix('.lrc')).casefold() for track in tracks)
    for index, track in enumerate(tracks, 1):
        progress(index, len(tracks), track)
        try:
            if slots[str(track.relative.with_suffix('.lrc')).casefold()] != 1:
                raise CopyConflict(ReportText('У нескольких выбранных треков совпадает имя LRC.'))
            if _copy_track(track, destination):
                counts['copied'] += 1
            else:
                counts['unchanged'] += 1
        except CopyConflict as error:
            counts['conflict'] += 1
            notes.append(_file_note(track.relative.name, error))
        except OSError as error:
            counts['error'] += 1
            notes.append(_file_note(track.relative.name, error))
    return counts, notes
