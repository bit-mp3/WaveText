# WaveText 2.0.0-preview.2 third-party components

These components retain their respective licenses. The Windows ZIP includes license texts in `licenses` and `Engines/ffmpeg`.

## Desktop runtime

- [Microsoft .NET and Windows Desktop](https://github.com/dotnet/wpf) 10.0.16. See the .NET runtime and Windows Desktop license files and third-party notices under `licenses`.
- [Visual C++ runtime](https://learn.microsoft.com/en-us/cpp/windows/redistributing-visual-cpp-files) for x64. Microsoft VC143 CRT and OpenMP redistributable files accompany the speech engine under `Engines/whisper`.

## Local audio and speech processing

- WaveText runs FFmpeg and ffprobe as separate programs. The archive includes a local-file build of [FFmpeg 9.1](https://github.com/FFmpeg/FFmpeg/tree/74e4393595cf2b5857f0da925c4e0dd74ea306e5) with [zlib 1.4](https://github.com/madler/zlib/tree/99623ef7097352da7993ba614161fd6a311e046e). See `Engines/ffmpeg/COPYING.LGPLv2.1`, `zlib-LICENSE.txt`, the corresponding source archives and `audio-tools.yml` in the same folder. Replacement binaries go in `Engines/ffmpeg/bin`.
- [whisper.cpp and ggml](https://github.com/ggml-org/whisper.cpp/tree/b5907) provide CPU speech recognition. See `licenses/whisper.cpp.txt`.
- [OpenAI Whisper](https://github.com/openai/whisper) provides the multilingual base and small models in [GGML format](https://huggingface.co/ggerganov/whisper.cpp). See `licenses/whisper-models.txt`.

## Optional online services

Lyrics searches use LRCLIB, Lyrics.ovh, Better Lyrics, LyricsHub and Pesni.net. FLAC search can query Internet Archive and Deezer. An explicit button opens Monochrome in a browser. These services operate independently. The application sends search terms or track metadata for online lookups. Local speech recognition does not upload the recording.

The Windows package contains no music library, user accounts or song lyrics database.
