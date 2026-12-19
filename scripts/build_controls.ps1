$ErrorActionPreference = "Stop"
$fx = "$env:WINDIR\Microsoft.NET\Framework64\v4.0.30319"
New-Item -Type Directory -Force "$PSScriptRoot/../build" | Out-Null
& "$fx/csc.exe" /nologo /target:exe /reference:Microsoft.CSharp.dll "/out:$PSScriptRoot\..\build\TouchControls.exe" "/reference:$fx\WPF\UIAutomationClient.dll" "/reference:$fx\WPF\UIAutomationTypes.dll" "/reference:$fx\WPF\WindowsBase.dll" "$PSScriptRoot\TouchControls.cs"
if ($LASTEXITCODE) { throw "Windows accessibility helper build failed" }
