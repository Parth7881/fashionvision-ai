# 213 · Vivo synthetic inference trial · 15 December 2026

**Part 2 of 8 remains active. Seven workstreams remain.** Both bundled networks passed the on-device execution check. Human measurement, production integration and rollout remain open.

## Scope and verification

* Vivo V2513, Android 16, arm64-v8a. Used the [existing debug probe](../../mobile/android/inferenceprobe/README.md) from [211](2026-12-15-211-height-runtime.md). Local and installed APK SHA-256 matched `33C098850C89C4A80663FC2AA178DB0C735A6212493CF7D3891E5DD03EE1AF63`. Verified signature v2, manifest and instrumentation target. Debug package ai.fashionvision.inferenceprobe.debug was installed separately and remains on the phone. No changes to the camera probe, store app, backend or customer data.
* The [runner](../../mobile/android/inferenceprobe/app/src/main/java/ai/fashionvision/inferenceprobe/ProbeRunner.java) selects one CPU thread, one raw LiteRT interpreter at a time. It verifies asset hashes and tests constant float inputs of 0.0 and 0.5. Each network must yield finite outputs and at least one change exceeding 0.000001. This tests basic numerical response. No camera, user image or login used.
* First, a console run showed both summaries. Repeated three times with [Android raw result flags](https://developer.android.com/studio/test/command-line) to check success explicitly. All three returned instrumentation code -1, pass, zero requested permissions, two models checked, both finite and changed flags true for each model, ten timed calls per model. Detector had 150,528 inputs and 29,302 output elements across two tensors. Landmark network had 196,608 inputs and 225,593 output elements across five tensors.

## Live device timings

Each row is a separate instrumentation run. Values are milliseconds per call after the two input checks and one additional warmup. The initial console run is shown separately and excluded from the verification averages.

| Run | Detector min / median / max | Detector mean | Landmark min / median / max | Landmark mean |
| --- | --- | --- | --- | --- |
| Initial | 21.641 / 22.014 / 23.706 | 22.323 | 21.145 / 21.707 / 26.878 | 22.679 |
| 1 | 20.898 / 21.098 / 21.441 | 21.115 | 19.300 / 19.744 / 19.873 | 19.710 |
| 2 | 21.215 / 21.528 / 21.760 | 21.495 | 19.726 / 20.091 / 20.263 | 20.041 |
| 3 | 20.758 / 21.098 / 25.472 | 21.499 | 19.766 / 19.864 / 20.355 | 19.941 |

Mean of the three equal-sized verification runs was approximately **21.37 ms for detector** and **19.90 ms for landmarks**, 30 timed calls each. [LiteRT measurement guidance](https://ai.google.dev/edge/litert/models/measurement) distinguishes initialization, warmup and steady execution. The probe times invocations and output writes. These timings exclude model loading, camera processing, cropping, decoding and display. No combined FPS, sustained thermal performance, measurement accuracy or network traffic result is established.

## Next step and limits

The [MediaPipe pose graph](https://github.com/google-ai-edge/mediapipe/blob/master/mediapipe/tasks/cc/vision/pose_landmarker/pose_landmarker_graph.cc) distinguishes detection and landmark processing. The two raw networks here received independent constants. Next verify the connection from detection through crop and decoded landmarks on approved public and synthetic fixtures, including an empty scene, rotation and mapping back to source coordinates. Compare to a pinned reference before any personal input. [Bodygram pose guidance](https://docs.bodygram.com/platform/pose-guidelines) informs later front and side checks. No provider evaluation started. Keep manual height required, automatic sizing off and the [hidden foot issue](2026-12-15-206-vivo-camera.md#why-the-two-simulated-outliers-matter) open.

One focused session is the working estimate for the next reference check. Further time depends on agreement with reference outputs and independent physical evidence. No deployment, new source changes, paid model calls or Claude charges for this trial. Claude Code Opus High is the designated author for follow-up code, Codex High for review and verification.

## TUMHARA KAAM

Disconnect USB. No more phone actions, personal photos or measurements needed for this check.
