# WaveText

**English** · [Русский](README.ru.md) · [Español](README.es.md)

Create timed lyrics for your music player. Give WaveText a recording and its lyrics, check the timing while you listen, then save an LRC file beside the song. You can also process a whole music folder and skip tracks that already have lyrics.

**[Download WaveText 1.0.0 for Windows x64](https://github.com/bit-mp3/WaveText/releases/download/v1.0.0/WaveText-1.0.0-windows-x64.zip)** · [Release notes and SHA-256](https://github.com/bit-mp3/WaveText/releases/tag/v1.0.0)

The interface is in **Russian**. WaveText aligns songs in **16 languages**. The Windows ZIP includes both speech models and runs on a CPU without a separate Python installation.

![WaveText editor showing a track, line timestamps and the playback waveform](docs/images/editor.png)

## From a song to an LRC file

1. Extract the complete ZIP. Open the `WaveText` folder and run `WaveText.exe`. Keep the `_internal` folder beside it.
2. Click **Открыть аудио** (Open audio). For example, put `Night.flac` and `Night.txt` in the same folder. You can also paste lyrics or use **Найти онлайн** (Find online). Include repeated verses and choruses in the order you hear them.
3. Choose the **song language** under **Язык**. Start with **Быстрая** (fast, base) or try **Точнее** (small) for a second pass. Click **Синхронизировать трек** (Sync track).
4. Play the song and click a line, word or point on the waveform to seek. Check red timestamps by ear. Edit a timestamp directly or use **С позиции** to take the current playback time.
5. Choose **По строкам** (standard LRC) or **По словам** (Enhanced LRC), then **Сохранить LRC** (Save LRC). Keep `Night.lrc` alongside `Night.flac` on your player.

For a first test, use line timing. Support for per-word timestamps varies by player and firmware. You can also enable a three-second countdown before vocals resume after a gap of at least ten seconds.

## A whole library in one pass

![Tracks tab with six recordings selected for LRC creation](docs/images/tracks.png)

Open **Треки** (Tracks) and choose **Открыть папку** (Open folder). Subfolders are included. Click any row or press Space to toggle it. Double-click the title or press Enter to edit one song.

| Control | What it does |
| --- | --- |
| **Выделить все** or Ctrl+A | Selects all visible tracks. Narrow the list first with search. |
| **Без LRC** | Selects tracks missing a timed lyrics file. |
| **В ожидании** / **Без текста** / **Ошибки** | Selects waiting tracks, tracks without lyrics or failures for a retry. |
| **Создать LRC** | Runs the selection with one set of model settings. Existing LRC files are skipped by default. |
| **Пауза** / **Продолжить** | Pauses new work after active tasks finish or resumes the queue. |
| **На карту** | Reviews the selected recordings and their lyrics before copying them to a memory card. |

You can switch tabs or change the selection while the queue runs. The running job keeps its original list. To replace existing LRC files, select **Обновить готовые LRC** and confirm the replacement. **Файлы** (Files) lets you move tracks with their matching TXT and LRC files or send them to the Windows Recycle Bin.

[Queue preview](docs/images/queue.png) · [Window icons and accent colors](docs/images/colors.png)

## Formats and languages

- Audio includes FLAC, MP3, WAV, M4A, Ogg, Opus, AIFF and WMA. Decoding depends on the codecs in the bundled FFmpeg libraries.
- Lyrics can come from TXT, existing LRC, pasted text or an optional online search. WaveText aligns supplied lyrics to the recording. Instrumentals, background vocals and different versions of a song can affect the result.
- The language picker supports Russian, English, Spanish, French, German, Italian, Portuguese, Ukrainian, Polish, Japanese, Korean, Chinese, Turkish, Dutch, Hindi and Arabic. It changes the language used for alignment. Menus stay in Russian.

## Offline use and privacy

Turn off **Текст из сети** (Online lyrics) to process local files offline. This option is on by default for missing lyrics. Online lookup can send the artist, title, album and duration to LRCLIB, Lyrics.ovh, Better Lyrics, LyricsHub and Pesni.net. Service availability and coverage vary. Audio processing takes place on your computer.

WaveText stores folder history, preferences and drafts in `%LOCALAPPDATA%\Stroki\library.json`. It can read Chrome's local download directory setting to choose a starting folder for the file picker.

## Project

[Build from source](BUILD.md) · [Release history](CHANGELOG.md) · [Third-party components](THIRD_PARTY.md) · [Report an issue](https://github.com/bit-mp3/WaveText/issues/new)

When reporting a problem, include the Windows version, audio format and steps to reproduce it. Please remove private paths and avoid attaching music, full lyrics or personal settings.
