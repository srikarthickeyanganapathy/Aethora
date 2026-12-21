@echo off
setlocal EnableExtensions DisableDelayedExpansion
cd /d "%~dp0" || exit /b 1

if not defined MOMTV_AETHVYR_PATH (
    if exist "%~dp0..\playerstreamextension\dist\chrome\manifest.json" (
        set "MOMTV_AETHVYR_PATH=%~dp0..\playerstreamextension\dist\chrome"
    )
)

if not exist ".venv\Scripts\python.exe" (
    python -m venv .venv
    if errorlevel 1 goto :failed
)

set "MOMTV_PYTHON=.venv\Scripts\python.exe"
"%MOMTV_PYTHON%" -c "import qrcode, websockets, windows_capture, aiortc; assert int(websockets.__version__.split('.')[0]) >= 14" >nul 2>&1
if errorlevel 1 (
    "%MOMTV_PYTHON%" -m pip install -r requirements-live.txt
    if errorlevel 1 goto :failed
)

"%MOMTV_PYTHON%" windows_host.py %*
if errorlevel 1 goto :failed
exit /b 0

:failed
echo Aethora could not start. Review the error above.
if not defined CI pause
exit /b 1
