# Part 2 · Session 33 · Android frame geometry

19 December 2026. Continued G3 after [session 32](2026-12-18-426-station-frames.md). Reviewed project instructions, active decisions, measurement setup, G3 register, milestones and tool guide. Codex GPT-6 direct implementation and verification. GPT-6 High recommended for the next native check. No gap transition, new provider, external model, private search input or new dependency.

## Findings and scope

The checkerboard analyzer compared rotation and crop metadata across frames but always passed the entire raw Y plane to OpenCV. It also rejected a 2560 × 1920 plane and could count the first stable view across a stream change. The latter two cases failed before implementation, 2 failures in 16 JVM tests. This does not invalidate or re-score the old display check. Its actual crop is unknown.

[AnalysisPlane](../../mobile/android/stationprobe/gridprobe/src/main/java/ai/fashionvision/gridprobe/AnalysisPlane.kt) now applies the buffer crop, padding, origin, pixel stride and clockwise rotation once. Frame dimensions are bounded to 2560 per axis and 4,915,200 input pixels. Keep the sensor crop as metadata. [GridActivity](../../mobile/android/stationprobe/gridprobe/src/main/java/ai/fashionvision/gridprobe/GridActivity.kt) feeds upright pixels and dimensions to every grid step, wipes the copy and closes the frame. [GridSeries](../../mobile/android/stationprobe/gridprobe/src/main/java/ai/fashionvision/gridprobe/GridSeries.kt) checks stability from the first hold. No new shutter, preview, personal capture, production permission or fit input.

## Source and design review

Consulted [CameraX transforms](https://developer.android.com/media/camera/camerax/transform-output), [resolution selection](https://developer.android.com/reference/androidx/camera/core/resolutionselector/ResolutionSelector) and [advertised stream configurations](https://developer.android.com/reference/android/hardware/camera2/params/StreamConfigurationMap). Inspected registered [Android camera preview](https://github.com/android/camera-samples/blob/main/core-camera/src/main/java/com/android/camera/core/camerax/CameraXPreview.kt) and [Camera2 controller](https://github.com/android/camera-samples/blob/main/core-camera/src/main/java/com/android/camera/core/camera2/BaseCamera2Controller.kt) from public source after the legacy CameraXBasic path failed. Reused camera characteristics for inventory without opening a device. Used [OpenCV 4.12 source](https://github.com/opencv/opencv/blob/4.12.0/modules/objdetect/src/aruco/aruco_detector.cpp) for subpixel corner refinement and checked Java signatures against the cached Android library. Compared [Agisoft checkerboard calibration](https://agisoft.freshdesk.com/support/solutions/articles/31000160059-lens-calibration-using-chessboard-pattern-in-metashape) with the existing focus lock. No adoption of aerial focus assumptions, second sensor crop or unconditional high resolution. Keep checkerboard negotiation unchanged pending evidence. A size advertised by one rear camera cannot establish the actual stream selected with concurrent preview.

## Verification

- [Native debug build](../../mobile/android/stationprobe/gridprobe/README.md#build-and-verify) compiled both APKs offline on JDK 21. In-process Kotlin compilation avoided a blocked daemon directory. 18/18 JVM tests passed. Lint had zero errors and three existing SDK 36 and ChromeOS ABI warnings. Both signatures verified and matched. Host CAMERA and its signature permission only. Test APK has no requested permissions. No INTERNET permission.
- [Synthetic replay](../../measurement/station_android_replay.py) sent NumPy counter-rotated images via a local pipe to the compiled Kotlin reader, then to Python OpenCV and the six-slot scorer. Four rotations, two strides, offset, asymmetric border and padding. 48/48 exact restorations. At 1440 pixels high all 24 met the diagnostic band. At 640 all 24 refused undersampled tags as expected. Six distinct simulated positions reused across conditions. Equivalent temporary harness took 1.34 s including JVM startup. No phone latency evidence. No paid calls.
- Flutter analysis passed and 128/128 Flutter tests passed. Local HTTP and disposable PostgreSQL 2/2 checks passed. The local SDK Git pipe and temporary database startup required reruns with sandbox approval. Full measurement suite with optional SDK checks 409/409 in 49.951 s. Poppler emitted font warnings but the print test passed. Ruff passed on the replay. Register verified 61 rows.
- [Camera-free instrumentation](../../mobile/android/stationprobe/gridprobe/src/androidTest/java/ai/fashionvision/gridprobe/StationCheck.kt) built for Android ARM64. The local replay does not execute that native binary. No authorized USB phone on the initial or follow-up check. No install, live camera, participant, sizing release or deployment. Local checks passed 100%. Physical accuracy unmeasured. Automatic sizing remains disabled.

## Next

Complete the camera-free inventory and synthetic instrumentation when the device is available. Record the returned sizes and test results separately. Then check actual analysis dimensions, crop, rotation, negotiated lens and frame timing with an approved empty scene. The [five open checks](2026-12-18-425-part2-open.md) remain. A second independent survey is separate from the [190 cm coverage](2026-12-18-428-wall-range.md). No grid retake for this step.

## TUMHARA KAAM

If available connect the unlocked Vivo over USB with File Transfer. No Start button, photo, wall changes or purchase needed.
