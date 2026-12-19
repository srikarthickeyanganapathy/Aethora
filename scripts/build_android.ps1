param([switch]$Release, [switch]$Unsigned, [ValidateSet("current","legacy")][string]$Track="current", [ValidatePattern("^[a-zA-Z0-9_.-]+$")][string]$Name = "MOM-TV-2.0.0")
$ErrorActionPreference = "Stop"
Set-Location "$PSScriptRoot\.."
New-Item -ItemType Directory -Force build,dist | Out-Null
if (Test-Path .venv/android/android-35/android.jar) {
    $env:JAVA_HOME = (Get-ChildItem .venv/android/jdk* -Directory | Select-Object -First 1).FullName
    $toolsDir = "$PWD\.venv\android\android-15"
    $jar = "$PWD\.venv\android\android-35\android.jar"
} else {
    $toolsDir = "$env:ANDROID_HOME\build-tools\35.0.0"
    $jar = "$env:ANDROID_HOME\platforms\android-35\android.jar"
}
$env:Path = "$env:JAVA_HOME\bin;$toolsDir;$env:Path"
if ($Unsigned -and $Release) {throw 'A release must be signed.'}
. "$PSScriptRoot/android_identity.ps1"
function Invoke-BuildStep {
    & $args[0] @($args | Select-Object -Skip 1)
    if ($LASTEXITCODE) { throw "Build failed: $args" }
}
$classesDir = Join-Path $PWD "build/classes-$([guid]::NewGuid())"
New-Item -Type Directory -Force $classesDir,dist | Out-Null
Invoke-BuildStep javac --release 8 -encoding UTF-8 -classpath $jar -d $classesDir android/Remote.java
$classes = (Get-ChildItem "$classesDir/local/momtv/remote/*.class").FullName
Invoke-BuildStep d8 --min-api 26 --lib $jar --output $classesDir @classes
$assets = Join-Path $PWD "build/assets-$([guid]::NewGuid())"
New-Item -Type Directory -Force $assets | Out-Null
Copy-Item web/index.html,web/voice.js,web/remote-input.js,web/live-screen.js,web/aethvyr-remote.js,web/icon.svg,web/brand-* -Destination $assets
Invoke-BuildStep aapt package -A $assets -f -M android/AndroidManifest.xml -S android/res -I $jar -F build/base.apk
Invoke-BuildStep jar uf build/base.apk -C $classesDir classes.dex
Invoke-BuildStep zipalign -f 4 build/base.apk build/aligned.apk
$package = @(aapt dump badging build/aligned.apk)[0]
if ($package -notmatch "^package: name='local[.]momtv[.]remote' versionCode='([0-9]+)'") {
    throw 'Package ID changed. Existing installations would not update.'
}
$versionCode = [int]$Matches[1]
if ($Release -and $versionCode -le 22) { throw 'Future releases require a versionCode higher than published 2.0.0 (22).' }
if ($Unsigned) {
    Copy-Item -LiteralPath build/aligned.apk -Destination "dist/$Name-unsigned.apk" -Force
    return
}
if ($Track -eq 'legacy') { $Name += '-legacy' }
$output = "dist/$Name.apk"
$key = Join-Path $MomSigningRoot "$Track.p12"
if (!(Test-Path -LiteralPath "$key.dpapi")) {
    throw "Missing protected $Track signing identity. Restore it or use -Unsigned. No replacement was generated."
}
$cert = Get-MomIdentity $Track
$cert.Dispose()
$secret = Get-Content -LiteralPath "$key.dpapi" | ConvertTo-SecureString
$signed = Join-Path $classesDir "signed.apk"
try {
    $env:MOMTV_SIGNING_ONCE = [Net.NetworkCredential]::new("",$secret).Password
    Invoke-BuildStep apksigner sign --ks $key --ks-pass env:MOMTV_SIGNING_ONCE --out $signed build/aligned.apk
} finally {
    $env:MOMTV_SIGNING_ONCE = $null
    $secret.Dispose()
}
$details = & apksigner verify --verbose --print-certs $signed
if ($LASTEXITCODE) { throw "APK verification failed" }
$signers = @($details -match '^Signer #[0-9]+ certificate SHA-256 digest:')
if ($signers.Count -ne 1 -or $signers[0] -ne "Signer #1 certificate SHA-256 digest: $($MomSigners[$Track])" -or
    !($details -match 'Verified using v2 .*true$') -or !($details -match 'Verified using v3 .*true$')) {
    throw 'APK failed signature continuity verification.'
}
$signers
Copy-Item -LiteralPath $signed -Destination $output -Force
Get-FileHash $output
