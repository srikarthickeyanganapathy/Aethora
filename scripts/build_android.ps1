param([switch]$Release, [ValidatePattern("^[a-zA-Z0-9_.-]+$")][string]$Name = "MOM-TV-2.0.0")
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
if ($Release -and (!$env:MOMTV_ANDROID_KEYSTORE -or !$env:MOMTV_ANDROID_STORE_PASS -or !$env:MOMTV_ANDROID_CERT_SHA256)) {
    throw "Release signing requires a dedicated keystore, password and expected signing certificate fingerprint."
}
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
$key = $env:MOMTV_ANDROID_KEYSTORE
$output = "dist/$Name.apk"
try {
    if (!$key) {
        # Development only. DPAPI binds the random password to this Windows user.
        $key = Join-Path $PWD ".venv/android/development.p12"
        New-Item -ItemType Directory -Force (Split-Path $key) | Out-Null
        if (!(Test-Path $key)) {
            $bytes = New-Object byte[] 32
            [Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
            $env:MOMTV_ANDROID_STORE_PASS = [Convert]::ToBase64String($bytes)
            ConvertTo-SecureString $env:MOMTV_ANDROID_STORE_PASS -AsPlainText -Force |
                ConvertFrom-SecureString | Set-Content "$key.dpapi"
            Invoke-BuildStep keytool -genkeypair -keystore $key '-storepass:env' MOMTV_ANDROID_STORE_PASS -alias development -keyalg RSA -validity 3650 -dname CN=MOMTV-Development
        } else {
            $secret = Get-Content "$key.dpapi" | ConvertTo-SecureString
            $env:MOMTV_ANDROID_STORE_PASS = [Net.NetworkCredential]::new("",$secret).Password
        }
    }
    if (!$env:MOMTV_ANDROID_STORE_PASS) { throw "Missing Android signing password." }
    $signed = Join-Path $classesDir "signed.apk"
    Invoke-BuildStep apksigner sign --ks $key --ks-pass env:MOMTV_ANDROID_STORE_PASS --out $signed build/aligned.apk
    $details = & apksigner verify --verbose --print-certs $signed
    if ($LASTEXITCODE) { throw "APK verification failed" }
    if ($Release -and ($env:MOMTV_ANDROID_CERT_SHA256 -notmatch '^[0-9a-f]{64}$' -or
        !($details -match "^Signer #1 certificate SHA-256 digest: $env:MOMTV_ANDROID_CERT_SHA256$"))) {
        throw "Unexpected signing identity"
    }
    $details | Select-String 'Verified using v[23] |certificate SHA-256 digest'
    Copy-Item -LiteralPath $signed -Destination $output -Force
    Get-FileHash $output
} finally {
    $env:MOMTV_ANDROID_STORE_PASS = $null
}
