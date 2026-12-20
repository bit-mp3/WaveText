# Build WaveText for Windows x64

The desktop project is [WaveText.Native](WaveText.Native/). The Python files, `Start.cmd` and PyInstaller scripts at the repository root belong to [1.0.0](https://github.com/bit-mp3/WaveText/tree/v1.0.0). They do not build or launch the C# edition.

## Build the app

Install the .NET 10 SDK for Windows x64. From the repository root in PowerShell, run

```powershell
dotnet publish WaveText.Native/WaveText.csproj -c Release -r win-x64 --self-contained true -p:NativeChecks=false -p:DebugType=None -p:DebugSymbols=false -p:RestoreSources=https://api.nuget.org/v3/index.json -o dist/WaveText
```

This command uses NuGet for the official runtime packs. The published desktop application includes the Windows Desktop runtime. The 2.0.0-preview.2 archive was built with SDK 10.0.405 and runtime 10.0.16. Exclude `WaveText.pdb` from the ZIP.

For a smaller developer build with .NET Desktop Runtime 10 installed, use `dotnet publish WaveText.Native/WaveText.csproj -c Release -o dist/WaveText`.

## Supply the local engines

The simplest option is to verify the [Windows ZIP](https://github.com/bit-mp3/WaveText/releases/tag/v2.0.0-preview.2) with its SHA-256 file, then copy its entire `WaveText/Engines` directory to `dist/WaveText/Engines`. The app uses paths relative to its executable. Keep the third-party notices when packaging.

To assemble the same components individually, use these inputs.

| Folder inside `Engines` | Inputs |
| --- | --- |
| `ffmpeg` | Run [Build Windows audio tools](.github/workflows/audio-tools.yml) manually in GitHub Actions. Extract the `audio-tools` artifact here. It contains `bin/ffmpeg.exe`, `bin/ffprobe.exe`, both source archives, notices and the build recipe. |
| `whisper` | Extract `Release/whisper-cli.exe`, `whisper.dll` and all `ggml*.dll` from [whisper-bin-x64.zip, b5907](https://github.com/ggml-org/whisper.cpp/releases/tag/b5907) into this directory. |
| `whisper` | Use the Visual Studio 2022 x64 redistributable runtime. The archive uses the app-local VC143 CRT files `msvcp140.dll`, `vcruntime140.dll`, `vcruntime140_1.dll` and OpenMP `vcomp140.dll`. |
| `whisper-model` | Use the multilingual [base](https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-base.bin) and [small](https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-small.bin) GGML models. |

Verify each file with `Get-FileHash -Algorithm SHA256` before use.

| File | SHA-256 |
| --- | --- |
| whisper-bin-x64.zip | `ecca07b277d943e9b9f4712856a144b857271a6b333104e511e1988e80db582b` |
| ggml-base.bin | `60ed5bc3dd14eea856493d334349b405782ddcaf0028d4b5df4088345fba2efe` |
| ggml-small.bin | `1be3a9b2063867b937e64e2ec7483364a79917e157fa98c5d94b5c1fffea987b` |

## Test separately

Publish to a different directory with `-p:NativeChecks=true`. Pass `--check`, the absolute path to a fresh `native-*` fixture folder and the absolute path to `Engines`. Use disposable copies only. The checks create and retime files in the fixture. The last line of `check.log` must read `PASS`.

The fixture needs a `Music` subfolder with three or more tracks and a multi-line LRC for the first track, playing its second line at 3.1 seconds. To exercise both models and queue export, supply `speech.wav` in the fixture root, a copy as `Music/Voice.wav` and the matching `Music/Voice.txt` using the phrase from [Checks.cs](WaveText.Native/Checks.cs). For a localized screenshot, write `en`, `es` or `ru` to `docs-images` in a separate fixture. Use a matching demo library with localized filenames and lyrics in `Music`, `Música` or `Музыка` respectively. Leave out `real-check` to avoid reading the previous library.

For distribution, publish again with checks disabled. Package the complete application folder, [notices](THIRD_PARTY.md) and licenses. Include no test profile, sample music, private paths or development tools.
