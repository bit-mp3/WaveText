from dataclasses import dataclass
from pathlib import Path
import ctypes
import os
import re
import sys
import wave

from av import AudioResampler, open as open_media
from av.error import DecoderNotFoundError, DemuxerNotFoundError, FFmpegError, InvalidDataError

from i18n import tr
from lyrics import Line, recover_timings


RATE = 16000
COVER_SIZE = 48
WAVEFORM_SAMPLES = 1600
APP_FILES = Path(__file__).resolve().parent
IS_BUNDLED = getattr(sys, 'frozen', False)
MODEL_CACHE = (Path(os.environ.get('LOCALAPPDATA') or Path.home()) / 'Stroki' / 'models'
               if IS_BUNDLED else APP_FILES / '.models')
AUDIO_EXTENSIONS = tuple(('.flac .mp3 .wav .wave .m4a .m4b .alac .aac .ogg .oga .opus .wma '
                          '.aif .aiff .aifc .ape .wv .dsf .dff .tta .mpc .shn .caf .au '
                          '.ac3 .eac3 .mp2 .spx .mka .mkv .mp4 .webm').split())


@dataclass(frozen=True)
class Track:
    path: Path
    preview: Path
    duration: int
    peaks: tuple[float, ...]
    cover: bytes | None = None
    name: str = ''


def track_identity(path: Path, tags=None) -> tuple[str, str]:
    name = re.sub(r'^\d{1,3}[.)_-]\s+', '', path.stem).strip()
    parts = re.split(r'\s+[-\u2013\u2014]\s+', name, maxsplit=1)
    artist, title = parts if len(parts) == 2 else ('', name)
    return (tags or {}).get('artist') or artist, (tags or {}).get('title') or title


def track_label(path: Path, tags=None) -> str:
    artist, title = track_identity(path, tags)
    return f'{artist} - {title}' if artist else title


def audio_tags(source) -> dict[str, str]:
    tags = {key.casefold(): value.strip() for key, value in source.metadata.items()}
    if source.streams.audio:
        stream = source.streams.audio[0]
        tags.update({key.casefold(): value.strip() for key, value in stream.metadata.items()
                     if value.strip() and not tags.get(key.casefold())})
    return tags


def _embedded_cover(source) -> bytes | None:
    try:
        for stream in source.streams.video:
            if not stream.disposition & stream.disposition.attached_pic:
                continue
            if not (0 < stream.width <= 4096 and 0 < stream.height <= 4096):
                continue
            if max(stream.width, stream.height) > 8 * min(stream.width, stream.height):
                continue
            frame = next(source.decode(stream), None)
            if frame is None:
                continue
            scale = COVER_SIZE / min(frame.width, frame.height)
            width, height = round(frame.width * scale), round(frame.height * scale)
            pixels = frame.reformat(width=width, height=height, format='rgb24').to_ndarray()
            x, y = (width - COVER_SIZE) // 2, (height - COVER_SIZE) // 2
            return f'P6\n{COVER_SIZE} {COVER_SIZE}\n255\n'.encode() + pixels[y:y + COVER_SIZE, x:x + COVER_SIZE].tobytes()
    except (FFmpegError, OSError, ValueError):
        pass
    return None


def read_track_details(path: Path, *, include_cover=True) -> tuple[str, bytes | None]:
    try:
        with open_media(str(path), mode='r', metadata_errors='ignore') as source:
            return track_label(path, audio_tags(source)), _embedded_cover(source) if include_cover else None
    except (FFmpegError, OSError, ValueError):
        return track_label(path), None


def read_cover(path: Path) -> bytes | None:
    return read_track_details(path)[1]


def check_audio(path: Path, stop) -> None:
    with open_media(str(path), mode='r', metadata_errors='ignore') as source:
        if not source.streams.audio:
            raise ValueError(tr('В файле нет звуковой дорожки.'))
        has_frames = False
        for frame in source.decode(audio=0):
            if stop.is_set():
                return
            has_frames |= bool(frame.samples)
        if not has_frames:
            raise ValueError(tr('Не удалось декодировать звук.'))


def prepare_audio(path: Path, preview: Path) -> Track:
    import numpy as np

    chunks = []
    try:
        with open_media(str(path), mode='r', metadata_errors='ignore') as source:
            if not source.streams.audio:
                raise ValueError(tr('В файле нет доступной звуковой дорожки.'))
            name = track_label(path, audio_tags(source))
            resampler = AudioResampler(format='s16', layout='mono', rate=RATE)
            frames = source.decode(audio=0)
            while True:
                try:
                    frame = next(frames)
                except InvalidDataError:
                    continue
                except StopIteration:
                    break
                frame.pts = None
                chunks.extend(result.to_ndarray().ravel() for result in resampler.resample(frame))
            chunks.extend(result.to_ndarray().ravel() for result in resampler.resample(None))
    except DecoderNotFoundError as error:
        raise ValueError(tr('Для звуковой дорожки этого файла требуется другой кодек.')) from error
    except (DemuxerNotFoundError, InvalidDataError) as error:
        raise ValueError(tr('Не удалось прочитать аудиофайл. Проверьте его воспроизведение в другом плеере.')) from error
    size = sum(chunk.size for chunk in chunks)
    if size < RATE // 4:
        raise ValueError(tr('В файле слишком мало звука для синхронизации.'))
    samples = np.concatenate(chunks)
    with wave.open(str(preview), 'wb') as audio:
        audio.setparams((1, 2, RATE, 0, 'NONE', 'not compressed'))
        audio.writeframes(samples.astype('<i2', copy=False).tobytes())
    peaks = []
    for chunk in np.array_split(samples, WAVEFORM_SAMPLES):
        level = chunk.astype(np.float32) / 32768
        peak = np.abs(level).max()
        rms = np.sqrt(np.mean(level ** 2))
        peaks.append(float(0.35 * peak + 0.65 * rms))
    return Track(path, preview, round(size * 1000 / RATE), tuple(peaks), name=name)


class Aligner:
    def __init__(self):
        self.size = None
        self.model = None

    def load(self, size: str, status):
        if self.size == size:
            return

        packaged = APP_FILES / 'models' / size
        snapshot = packaged if IS_BUNDLED and (packaged / 'model.bin').is_file() else self._download_model(size, status)

        import stable_whisper

        self.model = stable_whisper.load_faster_whisper(
            str(snapshot), device='cpu', compute_type='int8', cpu_threads=min(8, os.cpu_count() or 2),
        )
        self.size = size

    @staticmethod
    def _download_model(size: str, status) -> Path:
        from faster_whisper.utils import download_model
        from huggingface_hub.errors import LocalEntryNotFoundError

        try:
            snapshot = Path(download_model(size, cache_dir=str(MODEL_CACHE), local_files_only=True))
        except LocalEntryNotFoundError:
            snapshot = None
        required = ('model.bin', 'config.json', 'tokenizer.json')
        if (snapshot is None or any(not (snapshot / name).is_file() for name in required)
                or not any(snapshot.glob('vocabulary.*'))):
            status(tr('Загрузка модели Whisper. При первом запуске нужен интернет.'))
            snapshot = Path(download_model(size, cache_dir=str(MODEL_CACHE)))
        return snapshot

    def run(self, track: Track, lines: list[Line], language: str, size: str, status):
        import numpy as np

        self.load(size, status)
        with wave.open(str(track.preview), 'rb') as audio:
            samples = np.frombuffer(audio.readframes(audio.getnframes()), dtype='<i2').astype('float32') / 32768
        text = '\n'.join(line.text for line in lines)
        status(tr('Синхронизация текста с записью…'))

        def progress(seek, total):
            if total > 0:
                status(tr('Синхронизация текста с записью… {0}%', min(99, int(seek * 100 / total))))

        result = self.model.align(samples, text, language=language, verbose=None,
                                  regroup=False, progress_callback=progress)
        aligned = ((word.word, word.start, word.end) for word in result.all_words()) if result else ()
        return recover_timings(lines, aligned, track.duration)


class Playback:
    def __init__(self):
        self.dll = ctypes.windll.winmm
        self.loaded = False

    def _send(self, command: str) -> str:
        buffer = ctypes.create_unicode_buffer(256)
        result = self.dll.mciSendStringW(command, buffer, len(buffer), 0)
        if result:
            self.dll.mciGetErrorStringW(result, buffer, len(buffer))
            raise OSError(buffer.value)
        return buffer.value

    def open(self, path: Path) -> None:
        self.close()
        self._send(f'open "{path}" type waveaudio alias strokiaudio')
        self.loaded = True
        self._send('set strokiaudio time format milliseconds')

    def close(self) -> None:
        if self.loaded:
            self._send('close strokiaudio')
            self.loaded = False

    def play(self, position: int) -> None:
        self._send(f'play strokiaudio from {position}')

    def stop(self) -> None:
        self._send('stop strokiaudio')

    def position(self) -> int:
        return int(self._send('status strokiaudio position'))
