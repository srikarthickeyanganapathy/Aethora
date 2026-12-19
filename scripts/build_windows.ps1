param([ValidatePattern("^[a-zA-Z0-9_.-]+$")][string]$Name = "MOM-TV-1.11")
$ErrorActionPreference = "Stop"
Set-Location "$PSScriptRoot\.."
& "$PSScriptRoot/build_controls.ps1"
.venv\Scripts\python scripts/prepare_voice.py
if ($LASTEXITCODE) { throw "Voice model verification failed" }
$player = .venv\Scripts\python scripts/prepare_players.py
if ($LASTEXITCODE) { throw "Preparing Aethvyr failed" }
.venv\Scripts\python -m PyInstaller --windowed --onefile --add-data "$PWD/build/voice/indic;voice/indic" --collect-binaries ctranslate2 --collect-binaries onnxruntime --add-data "$PWD/docs/voice-licenses;voice-licenses" --add-data "$PWD/build/voice/small;voice/small" --add-data "$PWD/build/voice/intent;voice/intent" --hidden-import pystray._win32 --add-binary "$PWD/build/TouchControls.exe;." --noconfirm --name $Name --specpath build --collect-all av --collect-all windows_capture --add-data "$PWD/web;web" --add-data "$player;players/2.10.6" "$PWD/windows_host.py"
if ($LASTEXITCODE) { throw "PyInstaller failed" }
$check = Start-Process -FilePath ".\dist\$Name.exe" -ArgumentList "--check" -WindowStyle Hidden -Wait -PassThru
if ($check.ExitCode) { throw "Host smoke test failed" }
