# Grid Probe · delivered camera geometry

For a second relative check, open the [vertical target](target.html#vertical) full screen. Both dots share a column and span eight square pitches. Expected gap divided by board width is 8/9. Use all five views and keep these results separate from the diagonal guide. This check has no physical units.

Isolated ARM64 Android diagnostic. A [local checkerboard](target.html) on a flat laptop display supplies 64 corners. The phone evaluates five stable views without using supplied height, factory distortion values or a network. This is a relative grid test. It cannot measure distance, verify the physical scale, select a clothing size or authorize human trials.

## Build and verify

Version 5 reads the CameraX Y plane inside the half-open buffer crop, then rotates clockwise to upright. [AnalysisPlane](src/main/java/ai/fashionvision/gridprobe/AnalysisPlane.kt) supports up to 2560 px per side and 4,915,200 input pixels. This is a memory limit. There is no guaranteed stream size. The sensor crop participates in the stream identity only. Do not apply it again to image coordinates. The checkerboard still uses the default CameraX analysis selection. Changed resolution, crop or orientation cannot share the initial three-frame hold.

Use JDK 21 and the project Gradle cache. After compiling the debug module, run the [synthetic replay](../../../../measurement/station_android_replay.py) from the project root.

    & '.\measurement\.venv\Scripts\python.exe' -B -m measurement.station_android_replay

The replay uses the compiled Kotlin class through a [local Java pipe](tools/PlaneReplay.java) with cached Kotlin stdlib 2.4.20. It requires 24 exact reconstructed frames and six within-band comparisons per rotation at 1440 px, then 24 exact frames and 24 small-marker refusals at 640 px. It has no camera or file input. The cases reuse six simulated positions at two densities.

Apply the [Android environment setup](../../../README.md#android-host--local-development). From mobile/android/stationprobe, use one authorized test phone. The first build fetches OpenCV Android 4.12.0 from Maven Central. Use offline mode after caching.

```powershell
..\gradlew.bat -p . --max-workers=2 :gridprobe:testDebugUnitTest :gridprobe:assembleDebug :gridprobe:assembleDebugAndroidTest :gridprobe:lintDebug
$hostApk = 'gridprobe/build/outputs/apk/debug/gridprobe-debug.apk'
$testApk = 'gridprobe/build/outputs/apk/androidTest/debug/gridprobe-debug-androidTest.apk'
foreach ($apk in @($hostApk,$testApk)) {
    & "$env:ANDROID_HOME/build-tools/36.0.0/apksigner.bat" verify --print-certs $apk
    & "$env:ANDROID_HOME/build-tools/36.0.0/aapt.exe" dump permissions $apk
}
adb -d install --user 0 -r $hostApk
adb -d install --user 0 -r $testApk
adb -d shell am instrument --user 0 -w ai.fashionvision.gridprobe.debug.test/ai.fashionvision.gridprobe.GridCheck
```

Verify both APK signatures match. The debug app requests CAMERA, the instrumentation requests no permissions. Neither requests INTERNET. The [camera-free test](src/androidTest/java/ai/fashionvision/gridprobe/GridCheck.kt) checks a generated checkerboard, blank input, ideal and distorted poses and a displaced row. Expect 64 corners, 5 flat, 5 distorted, 5 corrected, both refusal flags true and instrumentation result code −1. Do not run instrumentation during a live check.

### Inactive stream selection and synthetic sampling

[StreamCheck](src/androidTest/java/ai/fashionvision/gridprobe/StreamCheck.kt) pairs Preview and ImageAnalysis under a synthetic lifecycle held at CREATED. Each pair is unbound and its owner destroyed. It attaches no analyzer or display surface. Check the default and the exact 4:3 sizes with widths 1440, 1920, 2304 and 2560. The deliberately unsupported 1439 × 1079 request should be rejected on the test Vivo. Inspect each output separately. Unknown, unavailable and mismatched configurations provide no selection evidence. This does not alter the live activity's resolution.

[StationSampling](src/androidTest/java/ai/fashionvision/gridprobe/StationSampling.kt) tests five sizes independently of availability on the phone. Each receives six clear and six blurred synthetic grayscale frames. Each success requires all seven unique markers, valid edge lengths and both centre coordinates within half a pixel of the drawn centre. The 640 px negative control must refuse every frame. Timing includes detection and geometry checks only. Review the per-size counts even if instrumentation completed. See [observations and limits](../../../../PROJECT_MEMORY/work/2026-12-19-430-vivo-streams.md).

## Seven markers on a screen or rigid station

Version 0.10-grid shows the number of recognized IDs for partial boards and identifies missing groups. A small, distorted or duplicate required square refuses the frame with a separate instruction. Full sets count frames with all seven usable tags. Aligned counts the subset passing geometry. Neither authorizes coordinates without the final motion and stream checks. If the markers shift, leave the phone on a stable support after tapping. A movement warning reflects image displacement, which can have several causes.

For the current printer-free setup use the [browser board](markers.svg) full screen or [screen PDF](../../../../output/pdf/station-screen.pdf) fitted to a single page. Keep the rear lens level with the board centre. Allow white space around every square. A separate print-based station is optional and its measurements are not interchangeable with screen readings.

Version 0.9-grid has a separate 8-second marker action. For a relative check, open [markers.svg](markers.svg) full screen at normal browser zoom. Keep only the board in view, with all seven squares visible, no people, reflections or private details. Support the phone upright parallel to the screen. Tap **Check 7 markers**. Leave the phone steady until the camera stops. The other two actions have separate purposes. Left-column rotation guidance assumes an upright board facing the rear camera. Unequal gaps can indicate perspective or physical misplacement. Check both before moving the phone.

For a wall check, print only the [seven cards](../../../../output/pdf/station-cards.pdf) at actual size. Use the [layout guide](../../../../output/pdf/station-guide.pdf) on screen. The earlier intact small A4 target is a separate test. Rebuild the new files with `python -m measurement.make_station_cards` in the measurement environment at the project root. For camera-free tests, pipe the full text from GridCheck to `python -m measurement.station_device_review` from the root. This command scores the generated coordinates for both rotations against synthetic survey data. Never pass a live observation to that command.

[StationDetector](src/main/java/ai/fashionvision/gridprobe/StationDetector.kt) receives raw Y rows with padding removed, then rotates once. It shares detection with the device sampling tests. The marker action uses the full 1920 × 1440 stream and its metadata checks. Analyzed fps includes processing delays. Extra Camera2 results inside the first and last sample timestamps are unpaired callbacks. These counts cannot establish the exact number of dropped sensor images.

[StationWindow](src/main/java/ai/fashionvision/gridprobe/StationWindow.kt) checks vertical scale spacing, alignment and target shape. The final interval needs five or more consecutive aligned frames spanning at least 250 ms with gaps at most 300 ms. Every pair must remain within 1% of the smaller outer reference span per centre. A refusal produces no coordinates. Stable output uses the last accepted frame only. The displayed ratio averages the two vertical target spans divided by the outer left span. For the SVG, pass the seven-point JSON object decoded as a dict to [screen_ratio.compare](../../../../measurement/screen_ratio.py). Both sides must agree with 800/1200 to within 1% for this relative diagnostic. A mean can conceal opposite errors.

Screen ratios have no physical units. Use only separately prepared and surveyed rigid station observations for the [six-slot protocol](../../../../measurement/README.md#station-protocol). Each successful upright pixel object fits one observations key. Preserve nulls for failures. The phone cannot verify placement, correction, surveyed distances or reference independence. Keep the screen and physical runs separate. No body or size output.

## Optional stream check on an empty scene

Version 6 adds **Start stream check · 8 s** for [the Vivo comparison](../../../../PROJECT_MEMORY/work/2026-12-19-430-vivo-streams.md). No checkerboard or physical measurement needed. Keep the phone upright and aim the rear camera at an empty stationary wall with no people, reflections or private details. Only the operator should start this check. Grant camera permission if prompted, then tap the same button again when ready. Stop or leave the foreground to discard the run. The timer includes startup. The existing checkerboard action is separate.

[GridActivity](src/main/java/ai/fashionvision/gridprobe/GridActivity.kt) requests exact 1920 × 1440 analysis with Preview. The stream analyzer reads metadata only, closes each ImageProxy and skips the final 200 ms to allow matching results to arrive. The camera and preview still process image data while active. No frame or report export. [StreamAudit](src/main/java/ai/fashionvision/gridprobe/StreamAudit.kt) pairs sensor timestamps from both callbacks in memory. The summary shows the first frame geometry, match count, estimated analyzed frames per second, maximum gap and first matched correction mode. FPS reflects delivered analysis timestamps with latest-frame backpressure. It cannot establish detector throughput or the sensor's full frame rate.

An uninterrupted diagnostic requires at least five seconds between first and last sensor timestamps, no gaps or terminal stalls over one second, a full 1920 × 1440 buffer with consistent rotation of 90° or 270°, and an exact metadata match for every counted frame. It checks reported camera identity, focal length, zoom, sensor crop and correction mode for changes. An unreported mode remains unknown. A logical ID cannot exclude hidden camera switches. The test does not require or certify autofocus, calibration, accurate scale, or sizing. These timing and orientation checks are for this diagnostic only.

The camera-free instrumentation must also report `panel_states=9`. It renders detached views in three configurations, without launching the activity. See [session 35](../../../../PROJECT_MEMORY/work/2026-12-19-432-stream-check.md).

## Optional checkerboard trial

First check the camera-free instrumentation above. Version 5 additionally requires `station_rotations=4` with result code −1. The [station check](src/androidTest/java/ai/fashionvision/gridprobe/StationCheck.kt) verifies seven marker identities and centre coordinates at each rotation on a generated image. It lists standard rear YUV sizes within the reader limit across public rear cameras. Missing, unavailable or empty inventory does not prove absence of supported hardware. Advertised sizes alone cannot establish actual CameraX delivery with Preview, frame rate or field of view. A live board retake is not required for this inventory.

1. Open target.html locally and select Full screen. Use a flat display and even light. The square grid and its entire white border must be visible. Avoid glare, people, reflections and personal information. No wall markers or photos are required.
2. Open Grid Probe and keep the phone upright. Choose **Start checkerboard**. Grant access only when ready and tap the same button again. Stop or leave the foreground to cancel. A 90 second timeout and frame watchdog stop the session.
3. Aim at the centre and hold steady through the focus prompt. Wait for 1/5 before moving. When a view counts, move to the side indicated and aim back at the centre. Move above and below for the last two views. Keep a similar distance. Each new view must differ geometrically. A pose can be counted once even if the pattern is detected in a different order.
4. Read the final text. **Within** is the number of held-out views inside the experiment band. **Outside** counts scored failures. **Refused** counts views lacking a valid model. **Lens fit** counts scored views requiring an extra radial model. Max is the largest measured error as a percentage of the full seven-pitch grid span. If nothing is scored, no numeric maximum is reported. A 5/5 collection count alone says nothing about the score. Press Esc on the laptop to leave full screen.

## Boundaries

Version 4 shows raw errors in prompt order. A star marks an unrounded error above 1% of the seven-pitch span. The labels name the prompts, since the camera checks tilt separation without enforcing a direction. Each raw score uses its own four anchors and no extra lens fit. One outlier can lead to four refused lens checks because it participates in their training sets. Never infer four additional optical faults from those refusals.

The camera-free test also expects `isolated=5` for a 0.4-pitch displacement injected at each of the five prompts and `vertical` near 8/9 on a generated board. Ratio output still requires five passing views without extra correction and five positive finite gaps.

### Optional display scale check

The guide shows a run code such as `98-ABC123`. The first number is the canvas pixel pitch of one square. The suffix distinguishes restarts. Record the code at each reading. Entering camera view hides the label and returning restores it. Changing dimensions, pinch zoom or leaving full screen invalidates the code. Re-entering creates a new one. The code is a manual pairing check only. It cannot establish the phone's identity, certify that an image belongs to this run, or detect every display change.

Use [review_run](../../../../measurement/display_check.py) for new physical comparisons. Use `compare` only to explore hypothetical tolerances. Screen metadata is diagnostic only.

Open the [ruler guide](target.html#guide) locally and click Full screen. Use a landscape display. D marks the actual dot centres, including their vertical offsets. W marks the width of the top nine squares. Put the ruler's zero graduation on the first cross and follow the dashed line to the second cross. Keep the ruler close without pressing on the screen. Use millimetres for both readings. The two guides omit the interior pattern to prevent accidental collection. Do not resize, zoom, change displays or combine readings across runs. If the viewport changes or full screen closes, start a new pair.

For a separately agreed camera check, remove the ruler first. C restores the clean marked pattern, with the same canvas and pitch. It cannot start the phone camera. Click the pattern or press D to return. No ruler reading is entered in this page. A single instrument can cross-check proportions, but cannot independently verify its own absolute scale.

Run `node test_target.cjs` in this directory with Chrome and Playwright Core available to Node (tested with 1.56.1 via a temporary NODE_PATH). The test uses isolated offline contexts. Optional GRID_TEST_OUTPUT writes only local target renders to an existing test directory. Keep this dependency and the renders outside the app.

Use [the marked target](target.html#scale) full screen on a flat display. Keep its size and zoom unchanged. Measure the complete nine-square top row with a tape, excluding white margin. Separately read the centre-to-centre diagonal of the two dots with a ruler. Avoid pressure on the screen. Record both readings before and after, withholding the ruler values from prediction. Remove tools before the five-angle trial. The plain target still supports the geometry test alone.

Version 0.3 rectifies the board from four corners, searches the white perimeter cells for two compact marks, and reports their separation divided by nine pitches. This assumes square pixels and coplanarity. Require all five grid scores within band and no extra lens correction, since dot positions use the delivered image. Only the accepted frame per angle supplies the ratio. Mark-like artefacts can fool this diagnostic. No target authentication or persistent calibration.

Use [display_check](../../../../measurement/display_check.py) to freeze five predictions using only the tape width and ratios before revealing the ruler measurements. Compare each interval with ±1% using a stated whole-reading allowance and rounding. If tool accuracy is unknown, any allowance is a sensitivity assumption only. A shared display is a short-range check. Floor-relative scale, independent real objects and human trials remain separate.

- Version 0.2 discards the first stable grid and requests centre autofocus once. It uses the timestamp-matched Camera2 FOCUSED_LOCKED state with a stationary lens before starting a fresh series. A missing match cannot advance the count. If no lock is confirmed within eight seconds of the request, the next matched frame fails. Lost lock or a moving lens during collection ends the trial. Unsupported autofocus can therefore prevent a score. Stop and lifecycle cleanup cancel metering. A timeout shows the highest count and the latest reset reason or current hint, and clears the views. Counts describe collection only.

- [GridActivity](src/main/java/ai/fashionvision/gridprobe/GridActivity.kt) keeps a single CameraX binding with latest-frame backpressure. Compare sensor timestamps against a bounded metadata queue. Keep one camera identifier, crop, zoom, focal length, correction mode when available, frame dimensions and rotation. Focus movement prevents collection. A change beyond 0.5 dioptres from the first accepted view clears the set. Missing correction mode remains unknown. A logical ID alone cannot exclude hidden lens switching.
- [GridSeries](src/main/java/ai/fashionvision/gridprobe/GridSeries.kt) requires three stable detections per pose within 1.2% of the shorter upright crop side. Each edge must span at least 32% of that side. Tilt separation uses log ratios of opposite sides, with a 0.045 minimum difference. These are diagnostic collection settings. They have no sizing authority.
- [GridMath](src/main/java/ai/fashionvision/gridprobe/GridMath.kt) applies the [offline comparison](../../../../measurement/README.md#unknown-stream-correction) on the actual buffer size. For each test view, try the four remaining grids without extra lens correction. Otherwise validate each of those four against a fit on the other three, then refit on all four. No switching after the test. Four anchors define the plane, with 24 extra edge checks, 36 internal vertical positions and six vertical spans. Diagnostic band ±1% of seven pitches.
- A camera frame is closed even on error. Only transient luma, metadata and corner arrays are used. No file export, photo capture, model import or persistent calibration. The app blocks screenshots. Stop, timeout or backgrounding invalidates callbacks and detaches the preview. In-flight native work can finish before its memory is reclaimed. Outcomes stay on screen until restart or a new test.
- A display can introduce pixel aliasing, glare and uneven focus. A real fit test still needs independent scale, endpoints, depth, consent and separate evidence. No changes to the Flutter fitting app.
