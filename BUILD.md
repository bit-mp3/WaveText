# Building WaveText on Windows

For the portable ZIP, see [Releases](https://github.com/bit-mp3/WaveText/releases). The instructions below are for working on the source code. The release was built on Windows x64 with CPython 3.10, Tk 8.6 and CPU inference.

## Run from source

Install 64-bit Python 3.10 or 3.11 with Tcl/Tk and the Python launcher. Open PowerShell in the repository root. You can run `Start.cmd` to create a virtual environment and start the editor, or use these commands.

```powershell
py -3.10 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe stroki.py
```

The source application downloads each alignment model on first use and caches it in `.models`. The portable ZIP already contains both models. Choose the interface language in the upper right. Set the song language independently next to **Model**.

## Test

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

These tests run without remote lyrics services or speech model downloads. They use local fixtures and check LRC text, timing, file protection, queue behavior, translations and preference persistence.

## Test an interface translation

The language menu uses the codes in `i18n.py`. The English and Spanish columns in `messages.py` share Russian source keys. Keep formatting fields such as `{0}` intact, and keep static labels unique within each language so live switching can identify them.

Try all three languages in the editor, track queue and file manager. Switch languages with a paused queue, resume it, then reopen the app. Check the song language, model, selected tracks and draft before you restart. Check the interface language and restored folder afterwards.

## Build a portable release

Use the same virtual environment. Pick an empty output directory so that a previous build is preserved.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-build.txt
.\.venv\Scripts\python.exe scripts/prepare_models.py
.\.venv\Scripts\python.exe -m PyInstaller --workpath build/pyinstaller --distpath build/windows Stroki.spec
.\.venv\Scripts\python.exe scripts/package_windows.py build/windows/WaveText build/WaveText-1.0.0-vinyl-windows-x64.zip
```

The preparation script fetches the two revisions in [models.lock.json](models.lock.json) and checks each file against its SHA-256 digest. The packaging script checks the model files again, adds third-party notices, verifies the ZIP and writes a separate `.zip.sha256` file. It refuses to overwrite an existing ZIP.

Extract the archive into a new directory. Launch `WaveText.exe` next to `_internal`, open a folder of test tracks and try a local TXT with **Online lyrics** turned off. Verify that LRC files appear beside the recordings and existing LRC files stay intact.

## Verify a download

In the directory containing the ZIP and the matching checksum file, run the following PowerShell commands.

```powershell
$zip = "WaveText-1.0.0-vinyl-windows-x64.zip"
$expected = (Get-Content -LiteralPath "$zip.sha256" -First 1).Split(" ")[0]
(Get-FileHash -LiteralPath $zip -Algorithm SHA256).Hash -eq $expected
```

The last command prints `True` for a match.
