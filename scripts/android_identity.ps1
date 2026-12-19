# Public certificates from the published APKs. Never auto-generate replacements.
$MomSigners = @{
    current = 'cd1af9d7d0bf3dbd6946347c0ec1d6a856ec0c21a75a4e60a74a4d808f58faff'
    legacy = '0339bd481b0cf0552c0ddf476eb1e05b4e4b459a05a88f4a21e8bdb722e9d74f'
}
$MomSigningRoot = Join-Path $env:LOCALAPPDATA 'MOM-TV-Signing'

function New-MomPrivateFolder([string]$Path) {
    if (!(Test-Path -LiteralPath $Path)) {
        New-Item -ItemType Directory -Path $Path -ErrorAction Stop | Out-Null
    }
    $item = Get-Item -LiteralPath $Path
    if (!$item.PSIsContainer -or ($item.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
        throw 'Expected an ordinary signing directory.'
    }
    $sid = [Security.Principal.WindowsIdentity]::GetCurrent().User
    $acl = Get-Acl -LiteralPath $Path
    if ($acl.GetOwner([Security.Principal.SecurityIdentifier]) -ne $sid) { throw "Unexpected folder owner." }
    $acl.SetAccessRuleProtection($true,$false)
    foreach ($rule in @($acl.Access)) { $acl.RemoveAccessRuleSpecific($rule) }
    $acl.AddAccessRule([Security.AccessControl.FileSystemAccessRule]::new(
        $sid,'FullControl','ContainerInherit,ObjectInherit','None','Allow'))
    [IO.FileSystemAclExtensions]::SetAccessControl([IO.DirectoryInfo]$item, $acl)
}

function Read-MomCertificate([string]$Path, [securestring]$Secret, [string]$Track) {
    $flags = [Security.Cryptography.X509Certificates.X509KeyStorageFlags]'EphemeralKeySet,Exportable'
    $cert = [Security.Cryptography.X509Certificates.X509Certificate2]::new($Path,$Secret,$flags)
    if (!$cert.HasPrivateKey -or !$MomSigners.ContainsKey($Track) -or
        $cert.GetCertHashString('SHA256') -ne $MomSigners[$Track]) {
        $cert.Dispose()
        throw "The $Track APK signing identity does not match. Nothing was replaced."
    }
    return $cert
}

function Save-MomIdentity([string]$Path, $Certificate, [securestring]$Password, [string]$Track) {
    $pbe = [Security.Cryptography.PbeParameters]::new(
        [Security.Cryptography.PbeEncryptionAlgorithm]::Aes256Cbc,
        [Security.Cryptography.HashAlgorithmName]::SHA256,600000)
    $bytes = $Certificate.ExportPkcs12($pbe,[Net.NetworkCredential]::new("",$Password).Password)
    $stream = [IO.File]::Open($Path,'CreateNew','Write','None')
    try { $stream.Write($bytes,0,$bytes.Length) } finally { $stream.Dispose() }
    $test = Read-MomCertificate $Path $Password $Track
    $test.Dispose()
}

function Install-MomIdentity($Certificate, [string]$Track) {
    New-MomPrivateFolder $MomSigningRoot
    $dest = Join-Path $MomSigningRoot "$Track.p12"
    if ((Test-Path -LiteralPath $dest) -or (Test-Path -LiteralPath "$dest.dpapi")) {
        throw "Existing $Track signing files found. Refusing to overwrite."
    }
    $bytes = [byte[]]::new(32)
    [Security.Cryptography.RandomNumberGenerator]::Fill($bytes)
    $secret = ConvertTo-SecureString ([Convert]::ToBase64String($bytes)) -AsPlainText -Force
    try {
        $secret | ConvertFrom-SecureString | Set-Content -LiteralPath "$dest.dpapi" -NoNewline
        Save-MomIdentity $dest $Certificate $secret $Track
    } finally { $secret.Dispose() }
}

function Get-MomIdentity([string]$Track) {
    $path = Join-Path $MomSigningRoot "$Track.p12"
    $secret = Get-Content -LiteralPath "$path.dpapi" | ConvertTo-SecureString
    try { Read-MomCertificate $path $secret $Track } finally { $secret.Dispose() }
}
