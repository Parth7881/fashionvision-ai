[CmdletBinding()]
param(
    [Parameter(Mandatory)][string] $FilePath,
    [Parameter(Mandatory)][ValidatePattern('^[A-Fa-f0-9]{40}$')][string] $ExpectedThumbprint
)
$ErrorActionPreference = 'Stop'
$artifact = Get-Item -LiteralPath $FilePath
if ($artifact.PSIsContainer -or $artifact.Extension -ne '.exe' -or ($artifact.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
    throw 'Expected a local Windows executable'
}
$signature = Get-AuthenticodeSignature -LiteralPath $artifact.FullName
if ($signature.Status -ne 'Valid' -or $signature.SignatureType -ne 'Authenticode' -or
    $signature.SignerCertificate.Thumbprint -ne $ExpectedThumbprint -or
    $null -eq $signature.TimeStamperCertificate) {
    throw 'Windows signature, publisher or timestamp failed verification'
}
Write-Output 'Verified timestamped Authenticode signature and expected publisher.'
