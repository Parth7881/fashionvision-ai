# Dot-source in a dedicated Windows release shell. Process environment only.
$env:FLUTTER_ROOT = (Resolve-Path (Join-Path (Split-Path $PSScriptRoot) 'tmp/flutter')).Path
$env:PUB_CACHE = Join-Path $env:FLUTTER_ROOT '.pub-cache'
$env:Path = "$env:FLUTTER_ROOT\bin;$env:Path"
$env:FLUTTER_SUPPRESS_ANALYTICS = 'true'
$env:DART_SUPPRESS_ANALYTICS = 'true'
$env:JAVA_HOME = (Resolve-Path (Join-Path (Split-Path $PSScriptRoot) 'tmp/jdk145/jdk-17.0.21.1+2')).Path
$env:GRADLE_USER_HOME = Join-Path (Split-Path $PSScriptRoot) 'tmp\gradle145'
$env:ANDROID_HOME = Join-Path (Split-Path $PSScriptRoot) 'tmp\android-sdk'
$env:ANDROID_SDK_ROOT = $env:ANDROID_HOME
$env:ANDROID_USER_HOME = Join-Path (Split-Path $PSScriptRoot) 'tmp\android-user'
$env:Path = "$env:JAVA_HOME\bin;$env:ANDROID_HOME\platform-tools;$env:ANDROID_HOME\cmdline-tools\latest\bin;$env:Path"
