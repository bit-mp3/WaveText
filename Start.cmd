@echo off
setlocal
cd /d "%~dp0"
if errorlevel 1 goto failed
if exist ".venv\Scripts\python.exe" goto dependencies
where py >nul 2>nul
if errorlevel 1 goto python_path
py -3.10 -m venv .venv
if not errorlevel 1 goto dependencies
py -3.11 -m venv .venv
if not errorlevel 1 goto dependencies

:python_path
python -m venv .venv
if errorlevel 1 goto failed

:dependencies
".venv\Scripts\python.exe" -c "from importlib.metadata import version; assert version('stable-ts') == '2.19.1' and version('faster-whisper') == '1.2.1' and version('torch') == '2.7.1+cpu' and version('torchaudio') == '2.7.1+cpu'" >nul 2>nul
if not errorlevel 1 goto launch
echo Installing local dependencies. This may take several minutes.
".venv\Scripts\python.exe" -m pip --disable-pip-version-check install --no-cache-dir -r requirements.txt
if errorlevel 1 goto failed

:launch
start "" ".venv\Scripts\pythonw.exe" "%~dp0stroki.py"
exit /b

:failed
echo Could not start WaveText. Use 64-bit Python 3.10 or 3.11 with Tcl/Tk, and check your internet connection and free disk space.
pause
exit /b 1
