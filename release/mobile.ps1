$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot)
. "$PSScriptRoot/android-env.ps1"
Set-Location mobile
 flutter analyze --no-pub
 if($LASTEXITCODE){exit 1}
 flutter test --no-pub --reporter expanded --concurrency=3 
 if($LASTEXITCODE){exit 1}
flutter test --no-pub --dart-define=FV_STORE_DEPTH=true test/store_camera_test.dart --reporter expanded
 if($LASTEXITCODE){exit 1}
foreach ($flags in @('FV_STORE_DEPTH=true','FV_STATION_SURVEY=2100,2000,2,2,1000','FV_STORE_CAMERA=true')) {
    flutter test --no-pub "--dart-define=$flags" test/store_release_test.dart --reporter expanded
    if ($LASTEXITCODE) { exit $LASTEXITCODE }
}
flutter test --no-pub --dart-define=FV_STORE_DEPTH=true '--dart-define=FV_STATION_SURVEY=2100,2000,2,2,1000' test/store_release_test.dart test/store_camera_test.dart --reporter expanded
if ($LASTEXITCODE) { exit $LASTEXITCODE }
Set-Location ..
python -B mobile/tool/test_loopback.py
exit $LASTEXITCODE
