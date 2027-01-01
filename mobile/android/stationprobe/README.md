# Station Probe · CameraX diagnostics

For the separate display-only calibration experiment see [Grid Probe](gridprobe/README.md). It runs in its own package. The grid score cannot authorize a fitting.

For the standalone ARCore experiment see [Depth Probe](depthprobe/README.md). Run only one camera probe at a time.

The original `:app` remains the light and motion diagnostic. For the independent camera-to-detector check, use [Link Probe](linkprobe/README.md). The apps have different package IDs and different test procedures.

This is a separate debug project with the package `ai.fashionvision.stationprobe.debug`. Use the existing Flutter Android Gradle wrapper with its own project directory. It does not enroll a device, launch Flutter, or authorize a shutter. The normal fitting app and walkthrough keep their own manifests.

## Camera-free rear lens inventory

The optional [LensCheck](app/src/androidTest/java/ai/fashionvision/stationprobe/LensCheck.java) runs as instrumentation against the standalone Station Probe debug app. It reads Camera2 characteristic availability on the target process. No activity opens, no permission is requested or changed, and the check never opens a camera. It returns counts only, without device identifiers or lens coefficients. Keep other tests stopped because starting instrumentation can restart the target process.

After the environment setup below, use one authorized test phone and the matching debug certificate. From the stationprobe directory run the following when the phone is available.

```powershell
..\gradlew.bat -p . --offline --max-workers=2 :app:testDebugUnitTest :app:assembleDebug :app:assembleDebugAndroidTest :app:lintDebug
adb install -r app/build/outputs/apk/debug/app-debug.apk
adb install -r app/build/outputs/apk/androidTest/debug/app-debug-androidTest.apk
adb shell am instrument -w ai.fashionvision.stationprobe.debug.test/ai.fashionvision.stationprobe.LensCheck
```

[Classification](app/src/checks/java/ai/fashionvision/stationprobe/LensEvidence.java) uses rear cameras exposed via the public ID list. A candidate has finite five-value intrinsics and distortion arrays, positive focal lengths, plausible principal point, pre-correction dimensions and advertised correction modes. RESTRICTED means missing data with no camera permission. INCOMPLETE means missing data with permission. INVALID indicates malformed values. LEGACY indicates API below 28. Metadata access failure is inconclusive. A candidate still requires matching the actual camera, active sensor region, lens model, crop, orientation, zoom and per-frame correction state. Never copy the array directly into OpenCV or correct an already corrected stream.

The detailed check also reports missing intrinsics, distortion, area and modes by camera. A numeric pair has passed basic array, finite and geometry checks even when modes are missing. Nonzero distortion or skew counts concern those pairs only. These observations do not reveal whether correction has already happened. The member counts cover unique public physical IDs reported by rear logical cameras. They can overlap the public rear list and must never be added to it. Unavailable members stay separate.

Frame flags describe advertised result keys only. The depth count covers the Camera2 depth-output capability. It says nothing about ARCore's independent depth support. See the [Vivo results](../../../PROJECT_MEMORY/work/2026-12-18-311-vivo-optics.md) and [counter tests](app/src/test/java/ai/fashionvision/stationprobe/LensEvidenceTest.java).

## Reproduce

On this Windows workspace first set the session-local JDK 17, SDK 36, PATH and cache paths from the [mobile build notes](../../README.md#android-host--local-development). Start from the repository root.

```powershell
Push-Location mobile/android/stationprobe
..\gradlew.bat -p . --max-workers=2 :app:processDebugMainManifest :app:dependencies --configuration debugRuntimeClasspath
..\gradlew.bat -p . --max-workers=2 :app:testDebugUnitTest :app:assembleDebug :app:lintDebug
$apk = 'app/build/outputs/apk/debug/app-debug.apk'
& "$env:ANDROID_HOME/build-tools/36.0.0/apksigner.bat" verify --verbose $apk
& "$env:ANDROID_HOME/build-tools/36.0.0/aapt.exe" dump permissions $apk
Pop-Location
```

Build dependency downloads require network access on the laptop. Check the final APK for CAMERA, no INTERNET, no microphone and no media or storage permission. AndroidX can declare an application-specific signature permission. Inspect the merged manifest and runtime dependencies before installation. Never use this APK as a store build.

## Empty-scene trial

1. Point the rear camera at a stationary, empty, non-reflective area with some visible detail. Keep people, personal objects, screens and documents outside the view. No board is required.
2. Open Station Probe. Check that it waits for Start. Decline permission once and check that the preview remains closed. If camera access is later granted, deliberately start a new trial.
3. Check that the frame count advances and the displayed frame rate becomes positive. Watch the light and change readings across a steady period. Change the lighting, then settle the scene again. These numbers describe sparse image samples. A blank wall can look steady and a moving object can be missed.
4. Stop and verify the preview closes. Start again and check that old readings are gone. Try Home, reopen, rotate and close the app. No session should resume by itself. Test a covered lens and a competing camera separately. A dark frame and a missing frame are different outcomes.
5. Record only the device model, Android version, build, observed states and numeric readings. No screenshots or recordings. Stop on any unexpected capture, persistent preview or stale result.

This experiment cannot tell whether a scene is empty, whether a camera is level or where a person stands. It cannot measure anyone. Keep [human reference work](../../../measurement/HEIGHT_TRIAL.md) on hold.
