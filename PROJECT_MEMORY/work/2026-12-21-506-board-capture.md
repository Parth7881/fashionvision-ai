# Part 2 · Session 56 · Live front and side board integration

21 December 2026 · Request 506 · One session. [Session 55](2026-12-21-504-scale-privacy.md) checked already registered pairs. This session adds native board registration and two-view acquisition to the debug camera path. [Board](../SESSION_BOARD.html) and [landscape preview](../s56-board-1366.png).

## Research and scope

Consulted [milestones](../MILESTONES.md), [tool choices](../TOOL_CHOICES.md), [repository register](../REPOSITORIES.md), [measurement](../../measurement/README.md), [mobile](../../mobile/README.md), [visual guide](../../tools/design/IMPECCABLE.md) and [prior optical failures](2026-12-21-494-vivo-board.md). Same G3 workstream. Public [Android camera sample](https://raw.githubusercontent.com/android/camera-samples/main/CameraXBasic/app/src/main/java/com/android/example/cameraxbasic/fragments/CameraFragment.kt) and [CameraX analysis](https://developer.android.com/media/camera/camerax/analyze) informed use of an activity-bound preview, RGBA plane, latest frame backpressure, a serialized worker and closed proxies. [OpenCV implementation](https://raw.githubusercontent.com/opencv/opencv/4.12.0/modules/imgproc/src/imgwarp.cpp) and [transforms](https://docs.opencv.org/4.x/da/d54/group__imgproc__transform.html) informed rectification of a planar screen before measuring. [Mobile Tailor](https://3dlook.ai/mobile-tailor/) provided workflow context only. No new repository, external analysis of private data or paid inference. Register checked offline. Codex direct implementation. GPT-6 High recommended for independent calibration work.

## What changed

- [Link Probe](../../mobile/android/stationprobe/linkprobe/README.md) has separate Wall and Board test actions. No preview at launch, permission grant requires a fresh tap. Skip and Stop clear the run. The board timer includes model initialization. A stale callback cannot publish into a replacement run. Switching away removes the result. Guarded empty-wall mode remains detector-only.
- [DisplayBoard](../../mobile/android/stationprobe/linkprobe/src/main/java/ai/fashionvision/inferenceprobe/DisplayBoard.java) rectifies four ArUco corners into the 800 px plane and cross-checks three separate tags and borders within two pixels. Screen colour cues identify raised arms and view order. Only registered figures proceed to pose and segmentation. Known widths, body measurements, shirt size and real-room references are excluded. This screen check cannot authenticate the scene or protect against every unintended input. Keep people and personal items out of view.
- [Pair selection](../../mobile/android/stationprobe/linkprobe/src/main/java/ai/fashionvision/inferenceprobe/BoardPair.java) requires two compatible frames per view and consumes a single pending front. The 4 px stability limit, 2 s gap and 20 s side deadline are engineering guards for this board. The alternative of accepting the first two frames could combine a transition or stale pair. [Tests](../../mobile/android/stationprobe/linkprobe/src/test/java/ai/fashionvision/inferenceprobe/BoardPairTest.java) challenge side first, dropped or unstable readings, stale or reversed time, cancellation and reuse. Camera results stay in board pixels only. The fallback directs the operator to the existing manual flow. No automatic navigation, database write or transfer of readings.

## Local evidence

- 512/512 measurement tests in 79.435 s with the model switches. 41/41 Link Probe JVM tests. Flutter analysis clean, 144/144 Flutter tests and 2/2 isolated manual loopback tests, including refusal of two-view waist as manual input. 699/699 automated checks. No store app change. Android offline debug build and test build passed. Lint reported 0 errors, 10 warnings covering API levels, packaging, backup, ABI, icon and text localization.
- The first Gradle invocation split a command-line option. A generated asset source also needed the Android variant API. Fixed both. Two pinned PNGs generated from the drawing code are in the test APK only. The diagnostic APK keeps the pinned pose fixture and two models, with ARM64 OpenCV and LiteRT. The camera and signature self-permission are unchanged. No network, storage or microphone permission. Backup disabled.

## Vivo evidence

The previous installed package matched the [earlier signed build](2026-12-15-224-link-home.md). Verified signatures and device hashes. Initial test-only instrumentation failed at front analysis. The wall runner requested three network outputs, omitting the required segmentation logits. Board mode now asks for four outputs without changing the wall guard. The repeat [on-device test](../../mobile/android/stationprobe/linkprobe/src/androidTest/java/ai/fashionvision/inferenceprobe/BoardCheck.java) passed with no live camera access. Missing corners, side first and cancelled input yielded no result. Four generated frames took 1372 ms together. Front 152 px, side 104 px and row 280 exactly matched the synthetic design. Instrumentation result code −1. Link Probe SHA-256 1528955925F29F48BB3A42052DDECA703DECA185EC1ACBD347EAAA00BDAC0560. Test SHA-256 EEEDEDA7D6415803CA04CA7DC510311CB4544407B05077393172DF7EA7DCF312.

## Live display trial · 21 December

[Mode clarification](2026-12-21-507-board-choice.md) and [camera off](2026-12-21-508-camera-off.md) belong to the same session. Opened the app idle and the board locally. The owner controlled Start. Observed app-specific Android camera access windows of 42 ms, 15.413 s and 32.769 s. The first two have no confirmed numeric outcome. The [last reported reading](2026-12-21-509-live-readout.md) is the only scored pair. No assumption that every Start succeeded. No camera media collected. App-scoped diagnostics did not retrieve a numeric UI result. The values were transcribed by the owner after camera off. Both test packages remain on the phone.

| Display quantity | Raster reference | Live Vivo | Signed difference | Absolute relative error |
| --- | ---: | ---: | ---: | ---: |
| Front width | 152 px | 151.6 px | −0.4 px | 0.2632% |
| Side depth | 104 px | 103.2 px | −0.8 px | 0.7692% |
| Shared row | 280 px | 280 px | 0 px | 0% |

Both apparent spans are inside the owner's 1% screen tolerance on this pair. The reference is the controlled drawing geometry, independent of the live estimate. Each measurement is rounded on screen to 0.1 px. One known development board does not estimate general accuracy or capture reliability. No physical correction was fitted. Do not repeat this check to improve the numbers. The earlier desktop replay and today's native path differ in processing and captures.

## Limits and handoff

Part 1 has 3 sessions. Part 2 has 56. Total 59. 57 is next for the first decision review, one session away. Additional time for trials depends on evidence. Physical 0/6 verified. No independent long survey or full-sized targets supplied. The screen cannot establish true human scale, depth or girth. All [five evidence areas](2026-12-18-425-part2-open.md) still have requirements, including participant privacy and consent, anatomical validation, independent held-out references, verified supplier chart and actual fit outcomes. No body or store trial, production target or release. Landscape board tested across ten landscape widths, both portrait widths allow vertical scroll. All 57 entries opened.

## TUMHARA KAAM

Disconnect USB if desired. No retake, photo, purchase or new measurements now. Codex owns the next review. An independent verified long reference and physical rig will be needed to run the six real slots.
