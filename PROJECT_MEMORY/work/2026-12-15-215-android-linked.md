# 215 · Android linked pose verification · 15 December 2026

Part 2 of 8, seven delivery workstreams remain. Carry the [Windows reference check](2026-12-15-214-linked-pose.md) into the [standalone Android probe](../../mobile/android/inferenceprobe/README.md). Keep the [raw smoke test](2026-12-15-213-vivo-inference.md) and zero requested permissions. No new UI, camera, staff login, upload, sizing decision or product integration.

## Criteria before execution

* Freeze one locally generated, hash-bound RGB input and 33 XY targets from the pinned MediaPipe IMAGE reference. Use the approved public pose.jpg only. Compare the Java result in original source pixels for 0, 90, 180 and 270 degree corrections. The source long side is 1,000 px. Keep the earlier per-orientation limits of mean at most 5 px and maximum at most 15 px. Record actual error below those limits to expose drift.
* Demand no raw positive on black, reject ambiguous boxes and malformed outputs. Keep raw coordinates, RGB and tensor buffers out of reports. Validate the Android artifact separately from JVM tests. A successful JVM run gives no device or real-world accuracy guarantee.

## Research and review

Reviewed the G3 register, [tool choices](../TOOL_CHOICES.md) and [milestones](../MILESTONES.md). [Bodygram](https://docs.bodygram.com/platform/pose-guidelines) distinguishes front and right captures. Four rotations of one photo cannot test body depth. Its provider trial is still pending.

The upstream [MediaPipe detector](https://github.com/google-ai-edge/mediapipe/blob/master/mediapipe/tasks/cc/vision/pose_detector/pose_detector_graph.cc) uses weighted suppression, and the [landmark graph](https://github.com/google-ai-edge/mediapipe/blob/master/mediapipe/tasks/cc/vision/pose_landmarker/pose_landmarks_detector_graph.cc) refines coordinates with heatmaps. Keep both stages. The [LiteRT Java interpreter](https://ai.google.dev/edge/litert/api_docs/java/org/tensorflow/lite/Interpreter) supports multiple output buffers. Keep single-threaded CPU checks and explicit cleanup. Follow [Android instrumentation](https://developer.android.com/studio/test/command-line) raw results for a future device trial.

Claude's isolated review recommended independent targets and pure Java math. Keep those, plus fixed uncompressed RGB to avoid platform JPEG decoder differences. Prefer transient local JVM to LiteRT pipes over saved network outputs so changes to the Java crop also change the second inference. The review used a 256 px edge when discussing tolerance. The scored frame is 1,000 px, so retain the predeclared limits from 214.

## Local results

The [fixture exporter](../../measurement/pose_fixture.py) produced identical 2,001,536 byte files twice, 1000 × 667 RGB, SHA-256 `bc2a90ae7dc493198e50b074416cdbc7703ac0cfab0003ebfc74c427654b3f7f`. Rejected a first proposal containing XY alone. Corrected an import failure and disabled flag abbreviation. Shortened opt-in and extra path arguments exited 2. Both successful generations logged one failed metrics send each. This provides no guarantee of offline behaviour.

The [JVM replay](../../measurement/pose_host.py) passed twice using the real Windows LiteRT models, five detector calls and four landmark calls per run. See [aggregate results](215-host-results.json). All four orientations yielded 0.0115 px mean, 0.0219 px p95 and 0.0233 px maximum against MediaPipe. Black gave no positive. The eight positive calls ranged from 46.82 to 101.71 ms including local pipe transfers. Do not use these times as phone latency.

Inspected the pinned interpreter output shapes in the Windows debugger. The first adapter expected three landmark tensors. The model yields five with element counts 195, 1, 65536, 159744 and 117. [LinkedRunner](../../mobile/android/inferenceprobe/app/src/main/java/ai/fashionvision/inferenceprobe/LinkedRunner.java) now validates all five and passes only landmarks, presence and heatmap to the Java algorithm. [Regression tests](../../mobile/android/inferenceprobe/app/src/test/java/ai/fashionvision/inferenceprobe/LinkedRunnerTest.java) cover wrong counts, reordering and an altered fixture. Corrected the asset path to match the generated APK.

* Android offline debug build succeeded. 49/49 JVM unit tests passed including 23 new tests. Lint had 0 errors and 5 warnings on SDK targeting, compile SDK, ChromeOS ABI, data extraction rules and icon. Keep the existing API 36 ARM64 instrumentation scope for this trial. No lint suppressions added.
* Measurement tests passed 141 with two opt-in skips by default and 143/143 with MediaPipe enabled. The opt-in run logged two failed metrics sends. Ruff passed. No Flutter, store, backend or database changes.
* Debug APK SHA-256 `91782D8B4EF19BDE56B365DC34B51209152773EC2895D60E8BB7BC6746A6901A`. Verified v2 signature, self-targeted instrumentation, zero requested permissions, no activities, services, receivers or providers, ARM64 LiteRT libraries and the hashes of exactly two models plus pose.bin.
* Claude Code Opus 5 High handled independent critique, implementation, tests and fixes. Eleven isolated calls, CLI estimate USD 5.43716625 including rejected proposals. Codex researched, supplied the scoped G3 handoff, reviewed, applied and verified. No customer data or private archive sent.

## Device and deployment

Linked Vivo instrumentation pending. Use the [probe guide](../../mobile/android/inferenceprobe/README.md#device-check). No deployment. Manual height remains required. Automatic sizing stays disabled. The hidden-foot bias, depth evidence and independent physical checks remain open.

## TUMHARA KAAM

No personal photo or measurement needed. A separate USB device run follows local verification.
