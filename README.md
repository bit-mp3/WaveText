# WaveText

**English** · [Русский](README.ru.md) · [Español](README.es.md)

Create timed lyrics for your music player. Give WaveText a recording and its lyrics, check the timing while you listen, then save an LRC file beside the song. You can also process a whole music folder and skip tracks that already have lyrics.

**[Download WaveText 1.1.0 for Windows x64](https://github.com/bit-mp3/WaveText/releases/download/v1.1.0/WaveText-1.1.0-windows-x64.zip)** · [Release notes and SHA-256](https://github.com/bit-mp3/WaveText/releases/tag/v1.1.0)

Choose **English**, **Russian** or **Spanish** for the interface. WaveText can align lyrics in **16 languages**. The Windows ZIP includes both speech models and runs on a CPU without a separate Python installation.

![WaveText editor showing a track, line timestamps and the playback waveform](docs/images/editor.png)

## Switch the interface language

Use the menu at the top right, next to **Appearance**. Choose **English**, **Russian** or **Español**. Changes take effect immediately and persist across restarts. On a new profile, WaveText follows the Windows display language and falls back to English. Profiles from 1.0.0 start in Russian.

You can switch while a queue is running. Your track selection, drafts and song language stay the same. Native Windows dialogs and system errors may follow the Windows display language.

## From a song to an LRC file

1. Extract the complete ZIP. Open the `WaveText` folder and run `WaveText.exe`. Keep the `_internal` folder beside it.
2. Click **Open audio**. For example, put `Night.flac` and `Night.txt` in the same folder. You can also paste lyrics or use **Find online**. Include repeated verses and choruses in the order you hear them.
3. Set **Language** to the language of the vocals. Start with **Fast** (base) or try **Accurate** (small) for a second pass. Click **Sync track**.
4. Play the song and click a line, word or point on the waveform to seek. Check red timestamps by ear. Edit a timestamp directly or click **Use playhead** to copy the current playback time.
5. Choose **By line** (standard LRC) or **By word** (Enhanced LRC), then **Save LRC**. Keep `Night.lrc` alongside `Night.flac` on your player.

For a first test, use line timing. Support for per-word timestamps varies by player and firmware. You can also enable a three-second countdown before vocals resume after a gap of at least ten seconds.

## A whole library in one pass

![Tracks tab with six recordings selected for LRC creation](docs/images/tracks.png)

Open **Tracks** and choose **Open folder**. Subfolders are included. Click any row or press Space to toggle it. Double-click the title or press Enter to edit one song.

| Control | What it does |
| --- | --- |
| **Select all** or Ctrl+A | Selects all visible tracks. Narrow the list first with search. |
| **No LRC** / **With LRC** | Selects tracks based on whether they have a timed lyrics file. |
| **Waiting** / **No lyrics** / **Errors** | Selects waiting tracks, tracks without lyrics or failures for a retry. |
| **Create LRC** | Runs the selection with one set of model settings. Existing LRC files are skipped by default. |
| **Pause** / **Resume** | Pauses new work after active tasks finish or resumes the queue. |
| **To card** | Reviews the selected recordings and their lyrics before copying them to a memory card. |

You can switch tabs or change the selection while the queue runs. The running job keeps its original list. To replace existing LRC files, select **Replace existing LRC** and confirm the replacement. **Files** lets you move tracks with their matching TXT and LRC files or send them to the Windows Recycle Bin.

[Queue preview](docs/images/queue.png) · [Window icons and accent colors](docs/images/colors.png)

## Formats and languages

- Audio includes FLAC, MP3, WAV, M4A, Ogg, Opus, AIFF and WMA. Decoding depends on the codecs in the bundled FFmpeg libraries.
- Lyrics can come from TXT, existing LRC, pasted text or an optional online search. WaveText aligns supplied lyrics to the recording. Instrumentals, background vocals and different versions of a song can affect the result.
- The **Language** menu next to **Model** supports Russian, English, Spanish, French, German, Italian, Portuguese, Ukrainian, Polish, Japanese, Korean, Chinese, Turkish, Dutch, Hindi and Arabic. This setting only affects alignment.

## Offline use and privacy

Turn off **Online lyrics** to process local files offline. This option is on by default for missing lyrics. Online lookup can send the artist, title, album and duration to LRCLIB, Lyrics.ovh, Better Lyrics, LyricsHub and Pesni.net. Service availability and coverage vary. Audio processing takes place on your computer.

WaveText stores folder history, preferences and drafts in `%LOCALAPPDATA%\Stroki\library.json`. It can read Chrome's local download directory setting to choose a starting folder for the file picker.

## Project

[Build from source](BUILD.md) · [Release history](CHANGELOG.md) · [Third-party components](THIRD_PARTY.md) · [Report an issue](https://github.com/bit-mp3/WaveText/issues/new)

When reporting a problem, include the Windows version, audio format and steps to reproduce it. Please remove private paths and avoid attaching music, full lyrics or personal settings.
