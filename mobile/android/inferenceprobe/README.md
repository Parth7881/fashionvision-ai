# G3 · Local CPU inference and linked pose check

## Required outline input · Session 54

Generate the [outline fixture](../../../measurement/outline_fixture.py) alongside the existing pose and wall fixtures before building. Use a fresh PowerShell session at the project root with the verified Windows LiteRT 2.3.0 environment.

    $env:PYTHONPATH = (Resolve-Path .\tmp\fv214\site).Path
    & .\measurement\.venv\Scripts\python.exe -B -m measurement.outline_fixture --public-or-synthetic

The build and probe pin the bytes of tmp/fv501/outlines.bin. A different runtime may produce different bytes. Investigate mismatches before changing a pin. The five records carry width, height, RGB, 33 rows of x/y/visibility/presence and one 8-bit full-resolution probability plane. Only RGB enters inference. Labels and reference points are compared afterward. No external input selector is supported.

[OutlineReplay](app/src/main/java/ai/fashionvision/inferenceprobe/OutlineReplay.java) checks the public control and two synthetic front and side pairs at four quarter turns, then a blank frame. Require fv_outline_status=pass, fv_outline_views=20 and fv_outline_blank=empty in addition to the earlier checks. Per orientation require foreground IoU at least 98% at probability 0.5, mean absolute probability error at most 0.01, maximum point error at most 5 px and maximum confidence deviation at most 0.05. The report shows worst values over rotations per image. Timing includes rotation correction, both networks and projection. It excludes model setup, simulated sensor rotation, reference comparison the separate torso check and camera acquisition. See [device evidence](../../../PROJECT_MEMORY/work/2026-12-21-501-android-spans.md).

The [torso check](app/src/main/java/ai/fashionvision/inferenceprobe/Torso.java) is restricted to the pinned upright 800-square synthetic grid with known registration. It samples the same row for both views and checks the nearby RGB edges against the mask. The second pair adds a distinct waist minimum and shifts the upper maximum. Require row, width and depth in pixels of (280,152,104), (284,144,96) and (356,116,68), exact row and at most 0.4 px span error. Require fv_straight_waist=refused on the first pair. The ellipse and ideal convex bounds share pixel units. No centimetres, size or human capture. Java tests use the hashed Windows outputs while device inference receives RGB only.

## Additional debug input for the wall comparison

Before building, generate the [synthetic input](../../../measurement/wall_fixture.py) as well as the public pose fixture below. From the project root run

    & .\measurement\.venv\Scripts\python.exe -B -m measurement.wall_fixture --synthetic

The debug task pins the length and SHA-256 of `tmp/fv230/walls.bin`. The [replay](app/src/main/java/ai/fashionvision/inferenceprobe/WallReplay.java) evaluates 10 synthetic scenes, the public control and a black control at four rotations each. Require `fv_wall_status=pass`, 48 observations, 48 detector calls, 48 passes, zero threshold mismatches at 0.5 inclusive and maximum absolute score difference at most 0.05. Inspect individual scores too. Counter-rotation restores the same image, so these are only 12 distinct inputs. This comparison cannot reproduce sensor processing or establish measurement accuracy.

### Cropped RGBA checks

The debug build stages only [FrameRgb.java](../stationprobe/linkprobe/src/main/java/ai/fashionvision/inferenceprobe/FrameRgb.java) from Link Probe. It has no dependency on the camera activity. [CropReplay](app/src/main/java/ai/fashionvision/inferenceprobe/CropReplay.java) generates a larger RGBA plane with a nonzero origin, row padding, varying alpha and an asymmetric crop. It checks a separately corrected copy against the upright reference. Inference receives the cropped bytes in sensor order. Detector timing excludes test plane generation and pixel verification.

Require `fv_wall_crop_checks=48` in addition to all prior criteria. Compare per-case scores against the [direct RGB run](../../../PROJECT_MEMORY/work/2026-12-15-231-vivo-walls.md). The Gradle [JVM test](app/src/test/java/ai/fashionvision/inferenceprobe/CropReplayTest.java) also needs both pinned inputs. It checks all 48 tensors against upright RGB and rejects the intentionally unresponsive model. This does not test real sensor conversion, lighting, focus or CameraX metadata.

## Existing checks and setup

This is a temporary Android instrumentation APK for an arm64 development phone. It has no launcher, UI or camera input. Keep the build local. It uses two pinned, public model files extracted from the [measurement archive](../../../measurement/README.md) into the generated assets directory. Do not distribute the models or attach this APK to the store client. Model licensing and production runtime approval are open.

The [runner](app/src/main/java/ai/fashionvision/inferenceprobe/ProbeRunner.java) checks that the installed package requests zero permissions, verifies each asset digest, and invokes one standalone LiteRT Interpreter at a time. It checks shapes, byte counts, finite output and sensitivity to two constant inputs. On each network a further warmup precedes ten timed CPU passes. The timer covers the invocation and output writes. It excludes interpreter creation, model loading, preprocessing, camera acquisition and decoding. An output change does not establish correct human landmarks, an occupied plane or sizing accuracy.

The second stage uses [LinkedRunner](app/src/main/java/ai/fashionvision/inferenceprobe/LinkedRunner.java) with both interpreters open. It checks all five landmark outputs and returns the three needed for XY. [PosePipeline](app/src/main/java/ai/fashionvision/inferenceprobe/PosePipeline.java) runs detection, rotated crop, landmark refinement and coordinate mapping. [PoseCheck](app/src/main/java/ai/fashionvision/inferenceprobe/PoseCheck.java) scores four orientations of one public scene and rejects a black frame. There is no phone camera input.

## Required local fixture

Before Gradle, follow [Windows reference setup](../../../measurement/README.md#linked-pose-reference-check-on-windows) and [verification record](../../../PROJECT_MEMORY/work/2026-12-15-215-android-linked.md). From the repository root with that environment run

    & $py -m measurement.pose_fixture --public-or-synthetic

The [exporter](../../../measurement/pose_fixture.py) reads the pinned public image and computes its reference using MediaPipe Tasks, which can send metrics to Google. Never supply private data. The output is a fixed local file in `tmp/fv215/pose.bin`. It contains dimensions, RGB pixels and the 33 reference points. Gradle and the Java checker independently enforce the digest. If regeneration differs, stop and investigate. Keep the binary, model assets and APK local.

For the optional Windows JVM replay use JDK 21 on PATH and the same Python environment, from the repository root

    $src = 'mobile/android/inferenceprobe/app/src'
    $pkg = 'java/ai/fashionvision/inferenceprobe'
    javac --release 17 -encoding UTF-8 -d tmp/fv215/classes "$src/main/$pkg/PosePipeline.java" "$src/main/$pkg/PoseCheck.java" "$src/test/$pkg/PoseHost.java"
    if ($LASTEXITCODE -ne 0) { throw 'Java compilation failed' }
    & $py -m measurement.pose_host --public-or-synthetic

The [host bridge](../../../measurement/pose_host.py) sends Java inputs to the local Windows LiteRT runtime through pipes. Require a zero exit code, pass, five detector calls and four landmark calls. The Android Java LiteRT bindings run separately on a device.

## Local verification

Keep `ANDROID_USER_HOME` set to the project-local `tmp/android-user` directory from the host guide. Compare the debug signing report with the [installed probe certificate](../../../PROJECT_MEMORY/work/2026-12-15-217-vivo-linked-run.md) before an update. A different debug signer caused an incompatible update during the first linked trial.

Use the Android SDK and Gradle directories in the [host guide](../../README.md). Run Gradle with JDK 21 for this standalone project. JDK 17 failed during lint JavaDoc analysis. The project-local Windows JDK for the current run is in `tmp/fv211/jdk-21.0.13.1+2`. The project targets Java 17 bytecode. The commands below run inside `mobile/android/inferenceprobe` with the SDK tools on PATH.

    ..\gradlew.bat -p . --max-workers=2 --no-build-cache :app:assembleDebug :app:testDebugUnitTest :app:lintDebug
    ..\gradlew.bat -p . :app:dependencies --configuration debugRuntimeClasspath
    apkanalyzer.bat manifest print app\build\outputs\apk\debug\app-debug.apk

Inspect the signed APK for zero permissions and no activities, services, receivers or providers. Verify both model hashes, the ARM64 libraries and the app's own instrumentation target. Reject any unexpected permission. The build removes two foreground service permissions declared by the API artifact and excludes Play AI delivery and AndroidX lifecycle for this narrowly scoped Java path. Recheck those assumptions for every dependency change. A manifest inspection cannot establish all runtime behaviour.

## Device check

Use a connected, authorised test phone only. The package is separate from both the store app and Station Probe.

    adb -d install -r app\build\outputs\apk\debug\app-debug.apk
    adb -d shell am instrument -w ai.fashionvision.inferenceprobe.debug/ai.fashionvision.inferenceprobe.ProbeInstrumentation

To see the status fields and result code, use the raw output option from the [Vivo trial](../../../PROJECT_MEMORY/work/2026-12-15-213-vivo-inference.md).

    adb -d shell am instrument -w -r ai.fashionvision.inferenceprobe.debug/ai.fashionvision.inferenceprobe.ProbeInstrumentation

Require a successful instrumentation result code of -1, pass status, two models checked, zero requested permissions, finite and changed outputs for each network and all ten timing samples per network. A shell exit code alone is insufficient. Treat a class-loading error after dependency exclusions as a failed trial. Keep the camera and network disabled in the probe. No real photos or device identifiers belong in the report.

Also require `fv_link_status=pass`, the pinned fixture digest, 33 landmarks, all four mean/p95/max fields and `fv_link_black_no_positive=true`. Each mean must be at most 5 px and maximum at most 15 px on this fixed 1,000 px scene. Check the APK hash on device. A result from the earlier raw-only build cannot satisfy this check.
