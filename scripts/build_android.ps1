$ErrorActionPreference = "Stop"
Set-Location "$PSScriptRoot\.."
$env:JAVA_HOME = (Get-ChildItem .venv/android/jdk* -Directory | Select-Object -First 1).FullName
$env:Path = "$env:JAVA_HOME\bin;$PWD\.venv\android\android-15;$env:Path"
$jar = "$PWD\.venv\android\android-35\android.jar"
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
Copy-Item web/index.html,web/voice.js,web/remote-input.js,web/live-screen.js,web/aethvyr-remote.js,web/icon.svg -Destination $assets
Invoke-BuildStep aapt package -A $assets -f -M android/AndroidManifest.xml -S android/res -I $jar -F build/base.apk
Invoke-BuildStep jar uf build/base.apk -C $classesDir classes.dex
Invoke-BuildStep zipalign -f 4 build/base.apk build/aligned.apk
$key = ".venv/android/remote.p12"
if (!(Test-Path $key)) {
    Invoke-BuildStep keytool -genkeypair -keystore $key -storepass changeit -alias remote -keyalg RSA -validity 10000 -dname CN=MOMTV-Local
}
Invoke-BuildStep apksigner sign --ks $key --ks-pass pass:changeit --out dist/MOM-TV-1.11.apk build/aligned.apk
Invoke-BuildStep apksigner verify --verbose dist/MOM-TV-1.11.apk
