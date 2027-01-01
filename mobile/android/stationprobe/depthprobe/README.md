# Depth Probe · isolated Android diagnostics

## Section adapter · local research only

[ArCoreSections](src/main/java/ai/fashionvision/depthprobe/ArCoreSections.java) is a callable adapter for an already tracked ARCore rear session. Keep one instance per uninterrupted attempt. After tracking begins, pass site-verified CPU-image pixels, matching frame time and rectified silhouette spans to observe. Dispose on interruption, sensor change or shutdown. An unavailable sample must not advance an attempt. The existing diagnostic activity retains its original centre test. There is no automatic human scan or new camera permission.

[SectionSurface](src/main/java/ai/fashionvision/depthprobe/SectionSurface.java) consumes a raw depth and confidence pair, requires equal frame times and checks non-overlapping 5×5 support. The centre and at least 18 pixels must meet the experimental score threshold 192 with at most 8 mm spread. Reject mixed edges and partial sites. All thresholds are local engineering assumptions. They cannot guarantee range accuracy. [SingleLensStudy](src/main/java/ai/fashionvision/depthprobe/SingleLensStudy.java) takes two such views for a centred elliptical sensitivity study. No handset error bound, hidden surface, production ranking or calibration is inferred. See [session 71](../../../../PROJECT_MEMORY/work/2026-12-25-721-surface.md).

This ARM64 debug application is separate from the Flutter client and other camera probes. Use the [local Android environment](../../../README.md#android-host--local-development), then run from mobile/android/stationprobe.

```powershell
..\gradlew.bat -p . --max-workers=2 :depthprobe:testDebugUnitTest :depthprobe:assembleDebug :depthprobe:lintDebug
$apk = 'depthprobe/build/outputs/apk/debug/depthprobe-debug.apk'
& "$env:ANDROID_HOME/build-tools/36.0.0/apksigner.bat" verify --verbose $apk
& "$env:ANDROID_HOME/build-tools/36.0.0/aapt.exe" dump permissions $apk
```

Expect only CAMERA. No release variant. [DepthActivity](src/main/java/ai/fashionvision/depthprobe/DepthActivity.java) calls Google Play Services for AR. Review the [Google disclosure](https://developers.google.com/ar/develop/privacy-requirements). The APK requests no internet access. AR services are a separate process governed by Google. The app writes no photos, depth maps or session files.

1. Close other camera apps. Tap Check support. If prompted, allow camera while using the app and tap Check support again. A compatibility check in progress can be retried. Support means a rear session accepted the selected mode and hardware buffer configuration without resuming. Builds through 8 use RAW_DEPTH_ONLY. Build 9 requires AUTOMATIC for the comparison.
2. For an approved non-human trial only, point the rear camera at a stationary textured object in an empty scene. Exclude people, private material and reflections. Keep the phone fixed. Tap Start once. After 15 seconds read the totals. Stop, interruption or Home clears readings and requires another explicit check. Check support again for a new test. Never mix a movement-assisted run with this baseline.
3. Report the terminal status, frame counts and any range in mm. No screenshots or media needed. A blank result stays unknown. A distance without independently measured axial ground truth cannot score accuracy.

[DepthRun](src/main/java/ai/fashionvision/depthprobe/DepthRun.java) counts distinct positive camera times. Waiting covers pre-tracking frames. Missing indicates no raw depth image. Repeated means a depth timestamp failed to advance. Late means a new depth timestamp preceded this frame. Invalid covers exact-time updates with missing or mismatched confidence or an unusable centre. Aligned (fresh in the report) requires an exact pair with positive centre depth and confidence. Its integer mean and range can still be inaccurate. Loss of tracking stops the trial. See the [frame tests](src/test/java/ai/fashionvision/depthprobe/DepthRunTest.java), [timing tests](src/test/java/ai/fashionvision/depthprobe/DepthTimingTest.java) and [offline comparison](../../../../measurement/raw_depth_review.py).

## Live framing

Build 8 keeps the v7 depth format. Start displays the rear camera in colour during the existing 15 s window. Aim the white ring at a detailed area. The ring marks the nominal middle of the camera texture. It cannot certify physical alignment, tracking or distance. A moving frame can be delayed. After the test, confirm the image disappears. In a separate lifecycle check, Stop and Home must each clear the preview and require a fresh Check support before restarting. No customer images or screenshots are needed.

[LivePreview](src/main/java/ai/fashionvision/depthprobe/LivePreview.java) borrows a CPU image from the current ARCore frame after depth processing. The [converter](src/main/java/ai/fashionvision/depthprobe/PreviewPixels.java) uses the current view transform and the three YUV plane strides. It produces a display-only approximation of colour with at most 384 pixels on the longer side. A single pending update is allowed per run, at least 80 ms between attempts. A stale image expires after 700 ms. Frame buffers are transient. Stop, backgrounding and completion invalidate the display. No visible frame or file path enters the report. The isolated `FV_PREVIEW shown` count reflects UI frame submissions, not an optical alignment test. Read this count separately from the v7 report.

## Reading the debug counters

For v3 and later, after the test finishes, leave the result in the foreground. Build 5 keeps the v4 format for completed runs. When a test fails with a generic exception, read the short code shown below the status before trying again. Only a complete counter line goes to the [counter checker](../../../../measurement/depth_counters.py) from the project root with the Android environment set.

```powershell
adb.exe -d shell 'dumpsys activity ai.fashionvision.depthprobe.debug | grep "FV_DEPTH "' | & '.\measurement\.venv\Scripts\python.exe' -B -m measurement.depth_counters
```

The summary contains totals, a first-five-second snapshot and the last tracking pause reason. The checker validates both snapshots and the remainder independently. These are processing windows. Movement is unverified. Leaving the activity clears the report. Avoid collecting an unfiltered dump.

- The six lag bins cover positive differences in milliseconds, with exclusive upper bounds of 1, 16, 33, 67, 100 and infinity. They describe timestamp offsets. They do not measure inference latency.
- Prior counts delayed updates with an exact match among the previous 120 tracked camera times in this run. This is evidence about timing only. No previous camera image is stored or reused.
- For each window, `median_rank_lag_ms` gives the bin containing the lower middle delayed update after sorting offsets. The upper limit is exclusive and a null upper limit means unbounded. `prior_with_centre_bounds` gives the smallest and largest possible number of delayed updates with both a prior match and a usable centre. Separate totals cannot identify the individual matches. Both fields are null when there are no delayed updates.
- Exact and delayed each report paired updates, valid centres, neighbour-only updates, valid pixel count, upper-half confidence pixel count, missing confidence and unpaired images, in that order. [DepthPatch](src/main/java/ai/fashionvision/depthprobe/DepthPatch.java) reads a 5 × 5 native window only for full, same-sized planes with matching timestamps. Each positive depth with confidence 1–255 counts as valid. The 128–255 subset describes the top half of the byte scale. Neither range establishes accuracy. Valid fraction uses 25 pixels per paired update and is null without a pair.
- When there is no aligned reading, Late centre counts usable centres on delayed pairs. Nearby only counts windows with an unusable centre and at least one positive neighbour for either timing group. Neither contributes to distance. No timestamps, measured distances or images appear in the diagnostic line.

In v4, v6 and v7 reports, `exactReasons` and `delayedReasons` each contain eight counts. The first five partition unpaired updates by the first failed check, in order.

1. One or both images have a partial crop.
2. Different image dimensions or insufficient room for the window.
3. Confidence timestamp is zero or negative.
4. Confidence timestamp precedes the depth timestamp.
5. Confidence timestamp follows the depth timestamp.

The final three partition paired updates without a usable centre into both zero, depth alone zero, and confidence alone zero. Missing confidence images stay in the original separate count. No time tolerance or substitute pixel is used. Repeated updates are excluded from both partitions. A window with only waiting frames never reached the sampling stage.

The checker rejects v2, idle, inconsistent or multiple reports. Retain the original v2 and v3 summaries as historical evidence. Rejection causes absent in v3 cannot be reconstructed.

## Distributed coverage

Build 7 samples a 3 × 3 grid on the native depth plane. The [reader](src/main/java/ai/fashionvision/depthprobe/DepthGrid.java) centres each 5 × 5 patch at the integer floor of one sixth, one half or five sixths of the corresponding dimension. The original centre patch is reused. The eight outer patches need at least 15 pixels on each axis to avoid overlap. The original centre checks still work on smaller accepted pairs. Unequal timestamps between depth and confidence, incompatible geometry, ahead updates and replays contribute no grid coverage.

For both `exactGrid` and `delayedGrid` the ten integers count, in order, grid scans, scans with any centre-patch signal, outer-only scans, scans with both centre-patch and outer signal, outer patches with signal, valid outer pixels, depth-only outer pixels, confidence-only outer pixels, wider searches and searches finding signal outside the grid. Signal requires positive depth and confidence at the same pixel. Outer pixel coverage divides by 200 times the scan count. An unscanned group has null coverage.

If all nine patches lack signal, the probe can search the entire pair for the first valid pixel. It searches only planes of at most 76,800 pixels and at most once per elapsed second bucket across both groups. A search that finds nothing covers that pair only. The first eligible group can consume the whole budget. No spatial map, coordinates or off-centre distances are retained. The existing centre acceptance rule is unchanged. See [synthetic checks](src/test/java/ai/fashionvision/depthprobe/DepthGridTest.java).

## Processed depth comparison

Build 9 keeps the colour preview, explicit Start, 15 s window and strict raw v7 counters. [AUTOMATIC](https://developers.google.com/ar/reference/java/com/google/ar/core/Config.DepthMode) lets the same ARCore session expose both raw and processed depth. This is a comparison of two outputs of one estimator. Neither is an independent physical reference. Comparing to build 8 also changes processing load. Do not attribute differences to preview overhead alone.

On the first distinct tracked frame per 200 ms bucket, after closing raw images, [the control](src/main/java/ai/fashionvision/depthprobe/FullDepthControl.java) checks one processed centre pixel. The displayed fraction counts positive centre values on advancing exact or delayed timestamps over all attempts. A processed hit may come from interpolation. It never contributes to raw distance, accuracy, height or sizing. The processed and raw totals have different denominators.

Only on completion, read the FV_DEPTH and FV_CONTROL lines in that order from a single activity dump. Pipe those two lines to the project measurement Python using `-B -m measurement.depth_counters --comparison`. FV_CONTROL auto gives separate first and last windows covering 0–5 s and 5–15 s with at most 25 and 50 attempts. Each lists attempts, unavailable, invalid, ahead, repeated or regressed, delayed, exact, delayed positive and exact positive. A previously rejected ahead timestamp cannot become a hit when replayed. No coordinates, absolute timestamps or processed distances leave the reader. Treat an interrupted or unsupported run as missing evidence.

## Clock and stream diagnostics

Build 10 adds one separate FV_HEALTH line on completion. [DepthHealth](src/main/java/ai/fashionvision/depthprobe/DepthHealth.java) counts advancing raw depth timestamps greater than the AR frame timestamp. The five lead bins in ms are [0, 0.1), [0.1, 1), [1, 16), [16, 33) and [33, infinity). The separate android counts compare these depth timestamps with getAndroidCameraTimestamp in the order unavailable, equal, earlier and later. Each histogram must sum to raw ahead. [Frame](https://developers.google.com/ar/reference/java/com/google/ar/core/Frame) leaves the AR timestamp time base undefined. Never correct a timestamp by subtracting a fitted offset or accept a near match.

Each raw, confidence and full group reports inspected planes and planes containing any nonzero pixel. Scan at most one plane per channel per elapsed second, at most 640 × 480 pixels per plane. Raw and confidence require both images available and uncropped. Full uses the processed control cadence. Replays and rejected images can contribute only to this independent transport check. Pixels in different channels may be unrelated. Counts cannot establish a usable pair, a distance or even that the centre contains a signal. None of these diagnostic checks change raw or processed eligibility.

## Tape comparison in build 11

Builds 11 and 12 require AUTOMATIC. Check support reveals three choices. Build 11 defaulted to No tape. From build 12 every check clears the previous choice and disables Start. Explicitly select No tape for availability only, or select 150 or 200 cm after independently setting the corresponding distance. Verify the label on Start. Start locks the choice. Stop, Home and interrupted attempts discard the report. A completed target run shows processed counts separately from raw alignment. A run with zero usable slots has unknown distance error. The [protocol](../../../../measurement/README.md#known-distance-check) describes reference geometry, setup, exclusions and how to verify the completed report.

The extra FV_TARGET line carries the chosen target in mm, attempted slots and the count of positive centres older than 100 ms. Exact and delayed groups each give used count, count within ±20 mm inclusive, signed error sum, absolute error sum and maximum absolute error in mm. No per-frame measurements leave [the accumulator](src/main/java/ai/fashionvision/depthprobe/TargetCheck.java). Errors are relative to the chosen physical target. In a one-observation group the sum can disclose its value. Restrict this diagnostic to non-personal targets.

## Interrupted attempts

For generic failures, builds 5 and later expose only `FV_DEPTH aborted STAGE-CATEGORY` while the app stays in the foreground. [ProbeAttempt](src/main/java/ai/fashionvision/depthprobe/ProbeAttempt.java) uses fixed labels. It never prints the exception message or sensor data. The stage identifies where the error surfaced. It cannot identify the root cause by itself. A failed run contributes no completed report. Stop, backgrounding or a new check clears the code. Tracking interruption and unsupported configuration retain their separate screen messages.

Build 6 uses the v6 counter format. A nonpositive depth timestamp still stops the test. An advancing depth timestamp ahead of the camera timestamp now increments `ahead` and the test continues. That sample never contributes to coverage, lag or distance. Subsequent depth timestamps must exceed the largest already seen, including rejected ahead samples. A replay cannot score when the camera catches up. A very large forward jump can conservatively suppress usable updates for the remainder of this run. A new run resets the history.

No height, body, stock or fit decision is permitted. No automatic capture in another app.
