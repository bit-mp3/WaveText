# WaveText

**English** · [Русский](README.ru.md) · [Español](README.es.md)

Turn a song and its lyrics into a timed LRC file for your music player. Listen back, fix individual timestamps and copy the song and lyrics to your memory card together.

**[Download WaveText 2.0.0-preview.2 for Windows x64](https://github.com/bit-mp3/WaveText/releases/download/v2.0.0-preview.2/WaveText-2.0.0-preview.2-windows-x64.zip)** · [Release notes and SHA-256](https://github.com/bit-mp3/WaveText/releases/tag/v2.0.0-preview.2)

This is the C# and WPF preview. Extract the ZIP into a fresh folder and run `WaveText.exe` inside `WaveText`. Keep the other files and the `Engines` folder beside it. The download includes .NET 10, FFmpeg and two Whisper models for CPU use. No Python or separate .NET installation is required.

**Switch to English** using the gear icon (**Настройки**). Select **English** under **Язык интерфейса** and click **Применить**.

![WaveText library, active lyric and timestamp editor](docs/images/native-en.png)

## Your first song

1. Click **Audio** or press Ctrl+O. WaveText looks for `Shore.txt` beside `Shore.flac`. You can also paste the words in **Lyrics** or click **Find lyrics**.
2. Repeat each chorus in the order you hear it. In **Sync options**, select the song language and a model. Start with **Fast** (base) or try **Accurate** (small) for a second pass.
3. Click **Synchronize**. In **Timing**, click a line to hear that part of the track. Check the approximate timestamps marked in red. Double-click to edit a line.
4. Choose **By line** and click **Save LRC**. Put `Shore.flac` and `Shore.lrc` in the same folder on the player. Choose **By word** for Enhanced LRC if your player supports it.

## When the lyrics appear too early

Open **Settings** and try a **Player lyrics delay** of 150 ms. WaveText shifts the timestamps when saving or copying to a card. The editor timeline and audio stay unchanged. For files already on the player, choose **Apply to existing LRC files…**. Backups go to `%LOCALAPPDATA%\WaveText.Native\LRC backups`.

## Working with a library

- **All tracks** skips songs that already have LRC files. To redo specific tracks, select them, click **Create LRC** and confirm the replacement.
- Use **Files** to move songs with their TXT and LRC files. FLAC search checks your library and external catalogs. Download availability depends on the source.
- **Settings** offers English, Russian and Spanish. Speech recognition has 11 language choices and automatic detection.

## Upgrading from 1.0.0

On first launch WaveText imports available folders, drafts and settings from the previous profile. Changes are saved to `%LOCALAPPDATA%\WaveText.Native\session.json`. Both versions access the same music files. Try one song before replacing a whole collection, especially with repeated lyrics or quiet vocals.

Recognition runs locally. Online searches send your query or track details to external services. For offline use, turn off **Online lyrics** and supply the lyrics yourself.

[Build instructions](BUILD.md) · [Third-party components](THIRD_PARTY.md) · [Changelog](CHANGELOG.md)
