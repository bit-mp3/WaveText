# WaveText

**English** · [Русский](README.ru.md) · [Español](README.es.md)

Create timed lyrics for your music player. Give WaveText a recording and its lyrics, check the timing while you listen, then save an LRC file beside the song. You can also process a whole music folder and skip tracks that already have lyrics.

**[Download WaveText 1.0.0 for Windows x64](https://github.com/bit-mp3/WaveText/releases/download/v1.0.0/WaveText-1.0.0-vinyl-windows-x64.zip)** · [Release notes and SHA-256](https://github.com/bit-mp3/WaveText/releases/tag/v1.0.0)

Choose **English**, **Русский** or **Español** for the interface. WaveText can align lyrics in **16 languages**. The Windows ZIP includes both speech models and runs on a CPU without a separate Python installation.

![WaveText editor showing a track, line timestamps and the playback waveform](docs/images/editor.png)

## Switch the interface language

Use the menu at the top right, next to **Appearance**. Choose **English**, **Русский** or **Español**. Changes take effect immediately and persist across restarts. On a new profile, WaveText follows the Windows display language and falls back to English. Existing profiles keep their saved language.

You can switch while a queue is running. Your track selection, drafts and song language stay the same. Saved search errors and open reports also update when you switch. Native Windows dialogs and system errors may follow the Windows display language.

## From a song to an LRC file

1. Extract the complete ZIP. Open the `WaveText` folder and run `WaveText.exe`. Keep the `_internal` folder beside it. When upgrading, extract the new version into a fresh folder. WaveText reads your existing profile automatically.
2. Click **Open audio**. For example, put `Night.flac` and `Night.txt` in the same folder. You can also paste lyrics, select another file with **Open TXT** or use **Find online**. Include repeated verses and choruses in the order you hear them.
3. Set **Language** to the language of the vocals. Start with **Fast** (base) or try **Accurate** (small) for a second pass. Click **Sync track**.
4. Play the song and click a line, word or point on the waveform to seek. Check red timestamps by ear. Edit a timestamp directly or click **Use playhead** to copy the current playback time.
5. Choose **By line** (standard LRC) or **By word** (Enhanced LRC), then **Save LRC**. Keep `Night.lrc` alongside `Night.flac` on your player.

For a first test, use line timing. Support for per-word timestamps varies by player and firmware. You can also enable a three-second countdown before vocals resume after a gap of at least ten seconds.

### Follow the lyrics

The player stays at the top in **Editor**, **Tracks** and **Files**. The current line appears above the waveform. Long lines wrap to fit the window. With word timing, the current word is underlined and shown in your accent color. Without timestamps, the player leaves more space for the library.

Open **Appearance** in the top bar to choose an accent color. The vinyl logo and the window icon change with it.

### Check timing and compare lyrics

During playback, **Timing** follows the current line. Expand a red line to find words with uncertain or identical timestamps. Double-click a word while paused to start playback there. Adjusting the time of a line moves all its words together.

If you already have lyrics, **Compare** shows versions from different sources side by side. Pick one version in each list to highlight differences. Click **Use lyrics on the right** to bring that version into the editor. WaveText uses the words from online LRC or TTML results and calculates timing from your recording.

## A whole library in one pass

![Tracks tab with six recordings selected for LRC creation](docs/images/tracks.png)

Open **Tracks** and choose **Open folder**. Subfolders are included. Click a row or press Space to toggle it. Narrowing the search clears checks on tracks that are no longer visible. Double-click the title or press Enter to edit one song.

| Control | What it does |
| --- | --- |
| **Select all** or Ctrl+A | Selects all visible tracks. Narrow the list first with search. |
| **No LRC** / **With LRC** | Selects tracks based on whether they have a timed lyrics file. |
| **Waiting** / **No lyrics** / **Errors** | Selects waiting tracks, tracks without lyrics or failures for a retry. |
| **Create LRC** | Runs the selection with one set of model settings. Existing LRC files are skipped by default. |
| **Pause** / **Resume** | Pauses new work after active tasks finish or resumes the queue. |
| **To card** | Reviews the selected recordings and their lyrics before copying them to a memory card. |

You can switch tabs or change the selection while the queue runs. The running job keeps its original list. **Stop after track** lets the current track finish and keeps completed files. To retry failures, click **Errors**, check the model and click **Create LRC**. To replace existing LRC files, select **Replace existing LRC** and confirm the replacement. Replacement only happens after a successful sync. A corrected draft takes priority over lyrics from an existing LRC.

[Queue preview](docs/images/queue.png) · [Accent colors](docs/images/colors.png)

## Folders and saved work

In **Editor**, open a music folder and choose **Process folder** to include its subfolders. A TXT next to the audio with the same base name takes priority. WaveText also accepts a TXT in another subfolder when the match is unique. If Chrome downloads contain a `YMD` folder, the folder picker can start there.

Two background searches can run while WaveText processes local lyrics. Each result is written to TXT as it arrives. Songs are timed one at a time and each LRC is saved beside its recording. You can listen to another song while the queue runs.

| In the editor | What to look for |
| --- | --- |
| **All statuses** | Filter by status. **LRC exists** means the file was already there. **LRC saved** means WaveText wrote it. Select a track to see why it was skipped or failed. |
| **Search** | Search all saved folders by artist or title. Double-click a result to open the song in its folder. |
| **Duplicates** | Group identical audio files by content. Check each location and its LRC status before deciding which copy to keep. |

To keep an album as a separate entry, open its subfolder with **Open folder**. WaveText restores the last folder, track, playback position, status filter and drafts with their timing. If a drive is disconnected, its entry stays in the list. Select it again after reconnecting.

![Duplicate files grouped by content with LRC availability](docs/images/duplicates.png)

## Manage files and copy music to a card

- In **Files**, double-click a folder to browse it or a song to edit it. Use **New folder** and **Move…** to organize tracks with matching TXT and LRC files. **Recycle…** asks for confirmation before sending them to the Windows Recycle Bin.
- In **Editor**, Ctrl+A selects visible tracks. In **Files**, it selects the songs in the current folder. With no selection, the copy action uses that entire list. Review the list and choose **With LRC only** to leave out unpaired tracks.
- WaveText remembers the destination and skips conflicting files. **Issues** lists the reasons. **Check card** scans subfolders without writing to the card and reports missing pairs, audio decoding errors and unreadable LRC files.

## Formats and languages

- Audio includes FLAC, MP3, WAV, M4A, Ogg, Opus, AIFF and WMA. Decoding depends on the codecs in the bundled FFmpeg libraries.
- Lyrics can come from TXT, existing LRC, pasted text or an optional online search. WaveText aligns supplied lyrics to the recording. Instrumentals, background vocals and different versions of a song can affect the result.
- The **Language** menu next to **Model** supports Russian, English, Spanish, French, German, Italian, Portuguese, Ukrainian, Polish, Japanese, Korean, Chinese, Turkish, Dutch, Hindi and Arabic. This setting only affects alignment.

## Offline use and privacy

Turn off **Online lyrics** to process local files offline. This option is on by default for missing lyrics. Online lookup can send the artist, title, album and duration to LRCLIB, Lyrics.ovh, Better Lyrics, LyricsHub and Pesni.net. Service availability and coverage vary. Audio processing takes place on your computer.

WaveText stores folder history, preferences and drafts in `%LOCALAPPDATA%\Stroki\library.json`. It can read Chrome's local download directory setting to choose a starting folder for the file picker.

## Project

To run from source on Windows, use `Start.cmd` with 64-bit Python 3.10 or 3.11 and Tcl/Tk. The first run installs dependencies and models download on first use.

[Build from source](BUILD.md) · [Release history](CHANGELOG.md) · [Third-party components](THIRD_PARTY.md) · [Report an issue](https://github.com/bit-mp3/WaveText/issues/new)

When reporting a problem, include the Windows version, audio format and steps to reproduce it. Please remove private paths and avoid attaching music, full lyrics or personal settings.
