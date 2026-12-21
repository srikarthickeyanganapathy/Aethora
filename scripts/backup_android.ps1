#requires -Version 7.5
param([switch]$Restore, [string]$Folder)
$ErrorActionPreference = 'Stop'
. "$PSScriptRoot/android_identity.ps1"
Add-Type -AssemblyName System.Windows.Forms
if (!$Folder) { $Folder = Join-Path $MomSigningRoot 'Recovery' }
$Folder = [IO.Path]::GetFullPath($Folder)
if (!$Restore) {
    if (Test-Path -LiteralPath $Folder) {throw 'Choose a new recovery directory.'}
    if ($Folder.StartsWith([IO.Path]::GetFullPath("$PSScriptRoot/../"),[StringComparison]::OrdinalIgnoreCase)) {
        throw 'Choose a directory outside the project.'
    }
}
$form = [Windows.Forms.Form]::new()
$form.Text = if ($Restore) {'Restore Aethora signing identities'} else {'Aethora signing backup'}
$form.ClientSize = [Drawing.Size]::new(510,290)
$form.StartPosition = 'CenterScreen'
$form.TopMost = $true
function Add-MomField($field,$x,$y,$width,$height,$text) {
    $field.SetBounds($x,$y,$width,$height)
    $field.Text=$text
    $form.Controls.Add($field)
}
Add-MomField ([Windows.Forms.Label]::new()) 18 15 470 55 "Use a unique recovery passphrase (at least 16 characters). Save it in a password manager. Never share it in chat. Folder: $Folder"
$a=[Windows.Forms.TextBox]::new()
$b=[Windows.Forms.TextBox]::new()
$a.UseSystemPasswordChar=$true
$b.UseSystemPasswordChar=$true
Add-MomField ([Windows.Forms.Label]::new()) 18 74 400 20 'Passphrase'
Add-MomField $a 18 94 470 30 ''
Add-MomField ([Windows.Forms.Label]::new()) 18 131 400 20 'Repeat passphrase'
Add-MomField $b 18 151 470 30 ''
$notice=[Windows.Forms.Label]::new()
Add-MomField $notice 18 192 470 30 ''
$ok=[Windows.Forms.Button]::new()
Add-MomField $ok 260 235 225 36 $(if ($Restore) {'Restore'} else {'Create encrypted backup'})
$ok.Add_Click({
    if ($a.Text.Trim().Length -lt 16 -or $a.Text -cne $b.Text) {
        $notice.Text='Use at least 16 characters and match both entries.'
    } else { $form.DialogResult='OK' }
})
$form.AcceptButton=$ok
try {
    if ($form.ShowDialog() -ne 'OK') { throw 'Cancelled. No signing files changed.' }
    $pass=ConvertTo-SecureString $a.Text -AsPlainText -Force
} finally { $a.Clear(); $b.Clear(); $form.Dispose() }
$certs=@{}
try {
    foreach ($track in $MomSigners.Keys) {
        if ($Restore) {
            $certs[$track]=Read-MomCertificate (Join-Path $Folder "$track.p12") $pass $track
        } else {
            $certs[$track]=Get-MomIdentity $track
        }
    }
    if (!$Restore) { New-MomPrivateFolder $Folder }
    foreach ($track in $MomSigners.Keys) {
        if ($Restore) {
            Install-MomIdentity $certs[$track] $track
        } else {
            Save-MomIdentity (Join-Path $Folder "$track.p12") $certs[$track] $pass $track
        }
        Write-Output "Verified $track"
    }
} finally {
    $pass.Dispose()
    foreach ($cert in $certs.Values) { $cert.Dispose() }
}
