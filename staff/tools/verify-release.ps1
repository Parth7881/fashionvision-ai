[CmdletBinding()]
param(
    [Parameter(Mandatory)][string] $Manifest,
    [Parameter(Mandatory)][ValidatePattern('^[A-Fa-f0-9]{64}$')][string] $ApprovedManifestSha256,
    [Parameter(Mandatory)][ValidatePattern('^[A-Fa-f0-9]{40}$')][string] $ApprovedPublisher,
    [Parameter(Mandatory)][string] $App,
    [Parameter(Mandatory)][string] $Installer,
    [Parameter(Mandatory)][version] $ApprovedVersion
)
$ErrorActionPreference = 'Stop'
# Use an independent approval channel for all three approved values. This
# verifier never launches or installs a package.
$record = Get-Item -LiteralPath $Manifest
if ($record.PSIsContainer -or $record.Length -gt 16384 -or ($record.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
    throw 'Expected a small local release manifest'
}
$bytes = [IO.File]::ReadAllBytes($record.FullName)
$hasher = [Security.Cryptography.SHA256]::Create()
try { $digest = [BitConverter]::ToString($hasher.ComputeHash($bytes)).Replace('-', '') }
finally { $hasher.Dispose() }
if ($digest -ne $ApprovedManifestSha256) { throw 'Release manifest hash mismatch' }
$evidence = [Text.Encoding]::UTF8.GetString($bytes) | ConvertFrom-Json
if ($evidence.mode -cne 'signed' -or $evidence.identifier -cne 'ai.fashionvision.staff' -or
    $evidence.verifiedPublisher -ne $ApprovedPublisher -or $evidence.version -cne $ApprovedVersion.ToString()) {
    throw 'Unapproved release identity, signer or version'
}
if ([IO.Path]::GetFileName($Installer) -cne $evidence.installer -or
    (Get-FileHash -LiteralPath $App -Algorithm SHA256).Hash -ne $evidence.appSha256 -or
    (Get-FileHash -LiteralPath $Installer -Algorithm SHA256).Hash -ne $evidence.installerSha256) {
    throw 'Release files do not match the approved manifest'
}
foreach ($path in @($App, $Installer)) {
    & "$PSScriptRoot/verify-signature.ps1" -FilePath $path -ExpectedThumbprint $ApprovedPublisher
    $info = (Get-Item -LiteralPath $path).VersionInfo
    if ($info.ProductName -cne 'Fashion Vision Staff' -or
        $info.ProductVersion -cne $ApprovedVersion.ToString() -or
        $info.FileVersion -cne $ApprovedVersion.ToString()) {
        throw 'Unexpected signed Windows product or file version'
    }
}
Write-Output 'Release verification passed. Installation requires a separate controlled handoff.'
