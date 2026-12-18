param([ValidatePattern("^[a-zA-Z0-9_.-]+$")][string]$Name = "MOM-TV-1.6")
$ErrorActionPreference = "Stop"
Set-Location "$PSScriptRoot\.."
$player = .venv\Scripts\python scripts/prepare_players.py
if ($LASTEXITCODE) { throw "Preparing Aethvyr failed" }
.venv\Scripts\python -m PyInstaller --onefile --noconfirm --name $Name --specpath build --collect-all av --collect-all windows_capture --add-data "$PWD/web;web" --add-data "$player;players/2.10.6" "$PWD/windows_host.py"
if ($LASTEXITCODE) { throw "PyInstaller failed" }
& ".\dist\$Name.exe" --check
if ($LASTEXITCODE) { throw "Host smoke test failed" }
