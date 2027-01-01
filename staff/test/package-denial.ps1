[CmdletBinding()]
param()
$ErrorActionPreference = 'Stop'
$dir = Join-Path $PSScriptRoot '../tools'
$expected = 'B' * 40
function Assert-PackageRejected([scriptblock] $Check, [string] $Reason) {
    try { & $Check }
    catch {
        if ($_.Exception.Message -like "*$Reason*") { return }
        throw
    }
    throw "Release gate accepted invalid evidence ($Reason)"
}
$fixture = Join-Path $PSScriptRoot ('negative-' + [guid]::NewGuid().ToString('N') + '.json')
try {
    '{"mode":"rehearse","identifier":"ai.fashionvision.staff.rehearsal","verifiedPublisher":null,"version":"0.1.0"}' | Set-Content -Encoding ascii -LiteralPath $fixture
    $inputArgs = @{Manifest=$fixture;ApprovedManifestSha256=('0'*64);ApprovedPublisher=$expected;App='unused';Installer='unused';ApprovedVersion='0.1.0'}
    Assert-PackageRejected { & "$dir/verify-release.ps1" @inputArgs } 'hash mismatch'
    $inputArgs.ApprovedManifestSha256 = (Get-FileHash -LiteralPath $fixture).Hash
    Assert-PackageRejected { & "$dir/verify-release.ps1" @inputArgs } 'Unapproved release'
    Assert-PackageRejected { & "$dir/verify-signature.ps1" -FilePath $fixture -ExpectedThumbprint $expected } 'local Windows executable'
    Write-Output 'PASS: changed manifest, rehearsal identity and invalid executable rejected'
} finally {
    if (Test-Path -LiteralPath $fixture) {Remove-Item -LiteralPath $fixture}
}
