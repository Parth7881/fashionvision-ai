param([ValidateSet('windows','android')][string]$Platform,[Parameter(Mandatory)][ValidatePattern('^[a-f0-9]{32}$')][string]$Id,
      [switch]$SignedStaff)
$ErrorActionPreference = 'Stop'
if ($SignedStaff -and $Platform -ne 'windows') { throw 'Only staff packaging signs in this process' }
if ($SignedStaff -and ($env:FV_WINDOWS_CERT -cnotmatch '^[A-F0-9]{40}$' -or -not $env:FV_WINDOWS_TIMESTAMP)) {
    throw 'Missing approved Windows signer or timestamp service'
}
Set-Location (Split-Path $PSScriptRoot)
$out = Join-Path $PWD "tmp/release-$Id/$Platform"
New-Item -ItemType Directory -Path $out | Out-Null
if ($Platform -eq 'windows') {
$native = Join-Path $PWD 'tmp/staff741'
$env:RUSTUP_HOME = Join-Path $native 'rustup'
$env:CARGO_HOME = Join-Path $native 'cargo'
$env:Path = "$native\mingw64\bin;$env:CARGO_HOME\bin;$env:Path"
$env:CARGO_TARGET_DIR = Join-Path $native ('candidate-' + [guid]::NewGuid().ToString('N'))
$env:CARGO_TARGET_X86_64_PC_WINDOWS_GNU_LINKER = 'gcc.exe'
$env:CARGO_BUILD_JOBS = '3'
$env:CARGO_NET_OFFLINE = 'true'
$env:CARGO_PROFILE_RELEASE_OPT_LEVEL = '1'
$env:CARGO_PROFILE_RELEASE_DEBUG = '0'
$env:CARGO_PROFILE_RELEASE_CODEGEN_UNITS = '32'
$env:CARGO_PROFILE_RELEASE_STRIP = 'symbols'
$env:CARGO_PROFILE_RELEASE_LTO = 'false'
if ($SignedStaff -or $env:FV_NSIS_ARCHIVE) {
    if (-not $env:FV_NSIS_ARCHIVE) { throw 'Set FV_NSIS_ARCHIVE to the approved Tauri NSIS archive' }
    python -B release/nsis_cache.py $env:FV_NSIS_ARCHIVE (Join-Path $env:CARGO_TARGET_DIR '.tauri')
    if ($LASTEXITCODE) { throw 'NSIS archive validation failed' }
}
Set-Location staff
$mode = if ($SignedStaff) { 'signed' } else { 'rehearse' }
node tools/package.mjs $mode

if ($LASTEXITCODE) { throw 'Desktop build failed' }
$dir=Join-Path $env:CARGO_TARGET_DIR 'release'
$info=Get-Content "$dir/staff-$mode.json" -Raw | ConvertFrom-Json
if ($info.mode -cne $mode -or $info.installer -cnotmatch '^Fashion Vision Staff( Rehearsal)?_[0-9.]+_x64-setup\.exe$') { throw 'Unexpected Windows build output' }
Copy-Item -LiteralPath "$dir/staff-$mode.json","$dir/fashionvision-staff.exe","$dir/bundle/nsis/$($info.installer)" -Destination $out
} else {
. "$PSScriptRoot/android-env.ps1"
Set-Location mobile
flutter build appbundle --release --no-pub --target lib/pilot.dart
 if($LASTEXITCODE){exit 1}
python -B tool/check_android.py --release-bundle build/app/outputs/bundle/release/app-release.aab
if($LASTEXITCODE){throw "Bundle failed"}
Copy-Item -LiteralPath build/app/outputs/bundle/release/app-release.aab -Destination $out
}
