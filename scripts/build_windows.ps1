param([switch]$Release, [ValidatePattern("^[a-zA-Z0-9_.-]+$")][string]$Name = "Aethora-3.0.0")
$ErrorActionPreference = "Stop"
Set-Location "$PSScriptRoot\.."
if ($Release) {
    if ($env:MOMTV_WINDOWS_CERT -notmatch '^[0-9a-f]{40}$') { throw "Supply a trusted code signing certificate thumbprint" }
    $cert = Get-Item "Cert:\CurrentUser\My\$env:MOMTV_WINDOWS_CERT" -CodeSigningCert
    if (!$cert.HasPrivateKey) { throw "Code signing key unavailable" }
}
function Protect-MomTvBinary($file) {
    $result = Set-AuthenticodeSignature -FilePath $file -Certificate $cert -HashAlgorithm SHA256 -TimestampServer 'http://timestamp.digicert.com'
    if ($result.Status -ne 'Valid' -or (Get-AuthenticodeSignature $file).Status -ne 'Valid') { throw "Signing failed" }
}
& "$PSScriptRoot/build_controls.ps1"
if ($Release) { Protect-MomTvBinary ".\build\TouchControls.exe" }
$player = .venv\Scripts\python scripts/prepare_players.py
if ($LASTEXITCODE) { throw "Preparing Aethvyr failed" }
.venv\Scripts\python scripts/windows_metadata.py "$player"
if ($LASTEXITCODE) { throw "License or version validation failed" }
.venv\Scripts\python -m PyInstaller --version-file "$PWD/build/windows-version.txt" --add-data "$PWD/build/NOTICE.txt;." --icon "$PWD/web/aethora.ico" --windowed --onefile --add-data "$PWD/core/site_player.js;core" --hidden-import pystray._win32 --add-binary "$PWD/build/TouchControls.exe;." --noconfirm --name $Name --specpath build --collect-all av --collect-all windows_capture --add-data "$PWD/web;web" --add-data "$player;players/3.0.0" "$PWD/windows_host.py"
if ($LASTEXITCODE) { throw "PyInstaller failed" }
foreach ($binary in @("build/TouchControls.exe", "dist/$Name.exe")) {
    $info = (Get-Item -LiteralPath $binary).VersionInfo
    if ($info.ProductName -cne 'Aethora' -or $info.ProductVersion -cne '3.0.0') {
        throw "Unexpected Windows product metadata in $binary"
    }
}
if ($Release) { Protect-MomTvBinary ".\dist\$Name.exe" }
$check = Start-Process -FilePath ".\dist\$Name.exe" -ArgumentList "--check" -WindowStyle Hidden -Wait -PassThru
if ($check.ExitCode) { throw "Host smoke test failed" }

Get-FileHash ".\dist\$Name.exe"
