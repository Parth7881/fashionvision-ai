# Link Probe · Controlled trials

## Measurement Lab · offline chart comparison

### Fixed station transfer for research

An operator must first independently measure the reference and standing planes along the optical axis. A metric lab build without a station profile refuses live camera start and [removes CAMERA](src/offlineLab/AndroidManifest.xml) from the merged manifest. Check the APK permissions before installation. Synthetic fixtures remain available inside instrumentation. No station is approved. Do not install a simulated profile for field use.

The optional Gradle property `fvStation` is one comma-separated string of five positive integers. It requires both supervised and metric flags. In order, supply lens-to-reference distance in mm, lens-to-standing-plane distance in mm, maximum reference distance error in mm, maximum standing depth error in mm across both views and both sites, and the remaining scale error in parts per million. Include reference pitch, localisation and relative horizontal/vertical scale error in that last term. Do not use a wearer's height or girth. No values are defaults. The equipment profile is compiled into the lab package. Rebuild if the station changes. The app cannot detect an incorrect survey.

Use only level, fixed, rectified views with equal pixel scales, parallel planes, the verified 1000 mm three-mark reference and externally checked centre depths. The [station calculation](src/main/java/ai/fashionvision/inferenceprobe/StationScale.java) transfers the reference by a distance ratio. It rejects relative scale uncertainty over 1% or a scale contribution over 10 mm to either ellipse. The estimate excludes errors in pose, site, outline, and body shape. A forward lean or a different standing plane invalidates the survey. Never use a guessed value to clear the check. The white tape and gold strips alone are insufficient.

### Automatic recommendation

After consent, the surveyed Measurement Lab performs capture, site detection, measurement and size selection on the device. There is no transcription, CLI, network call or manual size input in the recommendation path. Keep the three pink scale marks visible. Green body marks are optional. Two stable FRONT samples and two stable SIDE samples produce four combinations. Each combination must pass the view and scale checks. For each product separately the whole range of estimates must fit one chart label, including a hypothetical 10 mm margin, the largest rounded-up station bound and 0.05 mm for display rounding. A dash means no supported choice. The camera stops after the completed pair. Pause and expiry clear the result. Visibility is unsuitable for a blinded study.

The [backend compiler](../../../../backend/lab_chart.py) bundles IM33 and IM26 examples in the supervised metric build. To replace them, pass a quoted Gradle argument `'-PfvPublicChart=path/to/reviewed-public.json'` relative to the project root. Use the complete [field schema](../../../../backend/README.md#offline-camera-and-wear-comparison) with public product information and synthetic variant IDs and availability only. One shirt and/or one trouser style per build. Both supplied units must agree. Use exact body intervals representable to 0.1 mm, unique non-overlapping sizes and short plain display fields. Partial charts and private store exports are unsuitable. Never bundle participant or store data. The result makes no live stock or fit claim. Other builds have no chart. Rebuild after a chart change.

For desktop testing use JDK 17, the Android SDK and local LiteRT environment. Compile with the stationprobe Gradle project and `-PfvSupervisedTrial=true -PfvMetricLab=true :linkprobe:testDebugUnitTest` without any station or custom chart. From the workspace root run `& .\measurement\.venv\Scripts\python.exe -B -m measurement.fit_replay` with the LiteRT package on PYTHONPATH. The [host test](src/test/java/ai/fashionvision/inferenceprobe/FitReplay.java) uses the compiled Android path with two verified networks and [generated inputs](../../../../measurement/fit_replay.py). It needs no camera or phone. Expected sizes in the fixture tests apply to the default public charts. Test replacement charts against independent expectations.

Camera-free instrumentation in the metric build uses `metric-frames` for a generated marked torso and `auto-frames` for a different generated waist shape without site marks. Both use a generated three-point scale, the bundled pose and mask models, full contour extraction and pairing. A missing reference must give no measurement. `sections` is a separate synthetic mask control. `privacy` checks cancellation and clearing. `privacy-timer` holds only the test window awake and observes real expiry of the synthetic result. No image, outcome, user-provided size or target girth is an input to a chart lookup.

## Outline Check · separate trial package

The camera-free `privacy-timer` instrumentation suite supports both supervised Outline Check and Measurement Lab. For a lab timer check build without a station profile and verify the absence of CAMERA in both APKs. It enters the real stop path with dummy result text, holds the test window awake, and observes the automatic Idle transition. It measures foreground uptime from stop entry to the message change. A pause or manual clear cannot satisfy the test. The 60–61 s test window allows one second for scheduling and assertion latency. This is a diagnostic tolerance, not an extension of the configured 60 s delay or a guarantee about sleep, process death or storage.

Session 64 · A completed trial result now clears after 60 seconds in the foreground, on pause, before new consent or when cleared. A dismissed consent prompt cannot authorize a later run. The instrumentation suite `privacy` exercises the idle activity, consent dismissal, pause/resume, clear and the expiry callback with fake text. The `sections` suite processes known synthetic masks and colour references through the measurement geometry and pairing code. Both run without camera input. These suites do not establish real capture accuracy or real-time OS deletion.

For FRONT, spread the arms slightly away from the body with a visible gap on each side of the shirt. For SIDE, turn in place with elbows at shoulder height and hands up. Keep arms and feet inside the preview. The older raised-arm requirement for both poses now applies only to the separate metric experiment. Wall status is independent of the progress counter.

The main cue shows FRONT 0/2 before an acceptable sample and FRONT 1/2 while waiting for the second stable sample. The app locks the front view and advances directly to SIDE 0/2. Turn 90 degrees in place and hold through SIDE 1/2. The second stable side sample completes the pair, ends analysis and requests camera closure automatically. The separate camera timing label confirms whether CameraX reported CLOSED. No second tap is required. The result is visible until cleared, interrupted or replaced. Cancel and clear discards the run. Use the live hint under the counter for framing. Timeout is a missing pair, never a size.

The current `-PfvSupervisedTrial=true` debug variant is named **Outline Check** and ends in `.trial`. This voluntary check is for one fully clothed adult. Use a private uncluttered space, no mirrors or bystanders. Support the phone upright around 100 cm above the floor. Start around 220–250 cm away and adjust until the whole person fits. Read the notice and choose whether to start. If prompted for permission, return and confirm again. No start on resume. Stop, Home or the 60-second limit ends capture. Stop or leave to clear.

**Rear camera · Wall + body** uses a helper outside the frame to call out the turn. Place the three existing reflective wall strips on the left third and the participant to their right. [WallStrips](src/main/java/ai/fashionvision/inferenceprobe/WallStrips.java) searches the left 46% for a unique aligned colour triple. Two observations within 2.5 s agreeing within 3 px are enough to show Wall 3/3 for that run. This is a visibility check. It cannot prove continuous visibility, read the tape or calibrate a body on another plane. Wall status and the pose outcome are independent. **Front camera · Body only** supports self-framing without a helper. No marked reference is used for the pixel widths in either mode.

Face the selected lens. Keep elbows near shoulder height, hands raised and the torso clear. Hold the FRONT pose until SIDE appears, then turn 90 degrees in place. Keep head, feet and arms visible. Each view requires two stable observations. Side has a 25-second deadline after front. The check uses the median foreground width over five rows one third of the way from shoulders to hips. Values represent visible clothing and silhouette in image pixels. No anatomical site, calibrated length, girth, fit or store output. A pair can be wrong if posture, clothing, occlusion, distance or person changes. No biometric identity checks.

For the no-camera trial smoke test, build the app and instrumentation together with the flag above. Verify both signatures, package IDs, assets and permissions. With camera permission still denied on a fresh trial install, use `adb -d shell am instrument --user 0 -w -e suite outline ai.fashionvision.linkprobe.debug.trial.test/ai.fashionvision.inferenceprobe.BoardCheck`. Check the explicit pass message and result code −1. This runs a bundled reference through the networks, an empty frame through the trial path and generated pose masks through pairing. It cannot score a live person. Remove the dedicated test runner after the check. Default and trial variants share output paths. Confirm package identity before each install.

On an update where the owner has already granted camera access, use the same instrumentation with `-e suite outline-update` and compare package-scoped CAMERA app operations before and after. The runner never opens the camera. Require an unchanged last-access event and a successful synthetic wall-only check without a body result. Never grant permission for automation.

## Default package

Session 65 · Wall requests the same 1280×960 analysis resolution as the metric experiment, with CameraX fallback. With the rear camera on a private empty wall, tap Wall once. Keep the phone still on a support for eight seconds. An ordinary timeout shows the count of matched sensor timestamps over sampled frames, plus changed or unavailable zoom, focus distance, focal length, crop, distortion correction, physical lens ID and stream geometry. Repeated timestamps, an unmatched sample, overflow or fewer than three matches mean incomplete. An explicit stop or interruption discards the summary. No image, per-frame metadata or lens ID is stored on disk. 

Only a change observed in this run is evidence of drift. Missing physical camera ID is possible with a single camera. Equal reported values cannot prove unreported corrections, stabilization, pixel scale, an unchanged future session or body depth. This is an empty-scene diagnostic. The outline and metric apps do not inherit its observations.

This separate ARM64 debug APK uses CameraX and local CPU inference. It has no login, shutter, image export, customer flow or sizing authority. The default package permits empty wall, object and synthetic board checks. Keep people and private items out of view. No participant capture is approved by a build. [Decision and evidence](../../../../PROJECT_MEMORY/work/2026-12-21-513-combined-code.md).

## Next real checks

In v5 the result appears at the top. Use **Object** for three pink and four green squares. Read the distance under **Object length (mm)** or the reason under **Object · no reading**. Camera timing in ms is separate. Record the line before leaving the app or locking the phone. The result clears on pause. The screen fixture represents a virtual scale. Use its ratio only, never the displayed number as a real laptop measurement.

1. Use the default package. On an empty wall choose Wall and let timeout run, then compare with Home while the preview is active. Reopen without pressing Start. Check for an empty preview and cleared results. Pause is the activity event, not a proof of why the OS paused it. Timing runs from stop request to observed CameraX CLOSED after OPEN, not the sensor shutdown instant. A missing event or activity recreation cannot establish closure. The wall deadline is 8 seconds from self-test start. No stop timing should be inferred from a permission indicator alone.
2. Object v4 uses [three magenta and four lime marks](../../../../PROJECT_MEMORY/s60-object-00.jpg). Place the magenta centres vertically on the left third, each gap 500 mm. On the right mark the two ends of a rigid object with lime squares at least 650 mm apart. Place one more lime centre exactly 280 mm inward from each outer centre along the same vertical line. Use a separate ruler. Use 20–30 mm squares. Keep all centres in the same plane, the phone vertical and level, rear lens normal to the plane. The outer centres define the measured length. Interior gaps reject inconsistent scale, but common placement errors can still pass. [Results and limitation](../../../../PROJECT_MEMORY/work/2026-12-21-518-depth-guard.md). This does not replace the [independent survey](../../../../measurement/README.md#independent-rigid-target-audit).
3. Do not install the separate supervised build for these checks. Reproducing it requires adding `-PfvSupervisedTrial=true` to the Gradle invocation below. It adds the package suffix `.trial` and a separate live mode with per-run consent. Both builds share a Gradle output path. Verify the actual package before use. Rebuild without the flag to return to default.

## Separate metric experiment · no store access

The offline Gradle flags `-PfvSupervisedTrial=true -PfvMetricLab=true` together build a separate debug-only `.metriclab` package for the existing supervised metric experiment. Neither flag is enabled by default. The lab cannot be selected from Outline Check, the object probe or an Intent. Build for local verification only until the independent station, camera settings, body plane and consent checks are complete. Do not use wall markers as the three reference points. A lab run cannot verify those physical conditions. A disagreement between the two views discards the pair and requests FRONT again within the original deadline. No measurement on timeout or disagreement.

Only after privacy, setup, consent and participant review. One fully clothed consenting adult, contrasting background, no bystanders or mirrors. Use the same three reference marks at torso depth, never a distant wall behind the participant. Keep arms clear of the torso, hands and feet in view, first facing then sideways. Keep optics and position fixed. Two consecutive stable samples in each view, 25 seconds to complete side after front, 60 seconds total. Optional two lime site marks identify the underarm and waistline locations on both views. Keep these levels consistent through the turn. A band or garment that changes the contour invalidates comparison. Automatic level search is exploratory. Changing mode or reference between views invalidates the pair.

The apparent dimensions and hypothetical ellipse are in mm. Clothing, perspective, motion, lens distortion and unknown section shape can cause systematic errors. The app cannot verify actual anatomical sites. No automatic store input. Stop or leave clears displayed and pending results. Camera frames and returned masks are discarded in memory. This is not a guarantee of erasure from OS, driver or inference-runtime internals.

## Build

Use the [Android host guide](../../../README.md#android-host--local-development), the same local Android user home and the [JDK 21 and fixture setup](../../inferenceprobe/README.md). Keep the public RGB fixture and raw model archive local. The build reads five Java sources from the sibling inference probe, checks the archive, both models and the fixture against fixed hashes and packages only the generated assets. It does not require the sibling APK.

Run from the stationprobe directory with a populated local dependency cache.

    ..\gradlew.bat -p . --offline --max-workers=2 --no-build-cache :linkprobe:testDebugUnitTest :linkprobe:assembleDebug :linkprobe:lintDebug

Verify the v2 signature, package, ARM64 library set, three asset digests and merged manifest of `linkprobe/build/outputs/apk/debug/linkprobe-debug.apk`. The app-specific AndroidX signature permission is expected. CAMERA is expected only in camera-capable builds. Only ProbeActivity is exported. Do not ship this APK. The [work record](../../../../PROJECT_MEMORY/work/2026-12-15-218-camera-link.md) covers the current checks and limits.

## Synthetic display only

For generated object checks, build and verify both debug packages, then run `adb -d shell am instrument --user 0 -w -e suite object ai.fashionvision.linkprobe.debug.test/ai.fashionvision.inferenceprobe.BoardCheck`. Only the test package carries the images. Each image is used twice, so this checks stable repeated inputs, not real motion. Compare the numbered outputs to [the host cases](../../../../measurement/object_fixture.py). Result code −1 means the runner completed. The final correlated-error fixture is expected to expose an unsupported false acceptance. Omitting the suite option retains the original display checks.

Build `:linkprobe:assembleDebugAndroidTest` separately. The Windows measurement environment draws two [synthetic fixtures](../../../../measurement/torso_fixture.py) for the test APK. Verify the signed APKs before installing on the authorized test phone. Run the bundled test without opening a camera.

    adb -d shell am instrument -w ai.fashionvision.linkprobe.debug.test/ai.fashionvision.inferenceprobe.BoardCheck

The test checks missing outer corners, side first, cancellation and two consecutive profiles per view, then compares against raster truth. The main APK contains neither expected dimensions nor fixture PNGs. [DisplayBoard](src/main/java/ai/fashionvision/inferenceprobe/DisplayBoard.java) uses four marker centres to correct perspective and checks three more on the 800 px plane. Colour and marker checks reduce accidental processing of other scenes. They cannot establish privacy or authenticate the display. Only the rectified square reaches the pose model. The fourth output supplies mask logits in board mode only.

For the owner-operated check, use the [laptop board](../../../../measurement/torso_board.html) full screen. Do not record. Keep the phone supported, portrait, rear lens parallel to the screen. Tap Board test. On permission grant, tap again. Show the front until held, then press Space on the laptop to show the side after the countdown. Stop ends the check. Home clears the result. Skip leaves the camera off. Use the separate manual fitting flow in the store app. No readings transfer. The 40 s deadline includes model startup. A board pair expires 20 s after the accepted front. Two consecutive observations of each view must be within 2 s, with shoulder and hip rows and shared widths agreeing within 4 px over at least seven rows. These are stability guards for this display only. Output is an apparent upper section in pixels. There is no physical scale, validated anatomical level or shirt size.

## Empty wall only

1. Open Link Probe. Confirm the rear camera points at an empty wall. No photo or screenshot is required.
2. Tap Wall. If prompted, choose camera access while using the app, then tap Wall again. The [session](src/main/java/ai/fashionvision/inferenceprobe/EmptySession.java) verifies a public image through the same [RGB packer](src/main/java/ai/fashionvision/inferenceprobe/FrameRgb.java), the two networks and the reference check before opening the camera.
3. Confirm Running, live preview and an increasing checks count. The [analyzer](src/main/java/ai/fashionvision/inferenceprobe/ProbeActivity.java) accepts at most two live checks a second. It drops alpha, handles padded and cropped rows, closes the proxy before inference and passes clockwise orientation to the pipeline. A positive, invalid result or error must stop the run. Live landmark inference is blocked.
4. Stop must remove the preview. Start again and leave the app. Returning should require another explicit tap. A session also ends after 60 seconds or stalled frames. Do not reuse readings from an earlier session.

The known image validates synthetic RGBA conversion. A blank wall alone cannot establish real camera colour fidelity, anatomical accuracy, scale, fit or depth.

## Analyzer stops

The [Home trial](../../../../PROJECT_MEMORY/work/2026-12-15-224-link-home.md) passed on the earlier APK. Its generic error cannot be diagnosed retrospectively. On a build with [fixed stop codes](src/main/java/ai/fashionvision/inferenceprobe/StopReason.java), leave the camera stopped and report only the code if the check ends unexpectedly. No screenshot or camera image is needed.

| Code | Meaning |
| --- | --- |
| FV-G3-00 | Unclassified analyzer failure |
| FV-G3-01 | Check session already closed |
| FV-G3-02 | Frame format, geometry or conversion failed |
| FV-G3-03 | Detector pipeline failed |
| FV-G3-04 | Possible detection triggered the live landmark guard |
| FV-G3-05 | Unexpected nonempty detection result |
| FV-G3-06 | Camera frame release failed |

A detection code cannot prove someone was present. Keep the threshold and guard intact. These codes cover the live analyzer. Self-test, permission, time limit and leaving the foreground have their own messages.
