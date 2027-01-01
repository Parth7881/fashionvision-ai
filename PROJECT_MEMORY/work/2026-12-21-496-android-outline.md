# Part 2 · Session 53 · Android outline comparison

21 December 2026 · Request 496. Continued [Session 52](2026-12-21-495-direct-mask.md) on the existing Vivo V60e using an isolated debug update. No camera, store app, personal recording, sizing input or production changes.

## Selection and checks

Reviewed G3 in the [register](../REPOSITORIES.md), [tool guide](../TOOL_CHOICES.md) and [milestones](../MILESTONES.md). Reused local Android tooling, LiteRT 2.3.0 and the existing Inference Probe. No new repo or paid service. The [Google pose graph](https://github.com/google-ai-edge/mediapipe/blob/master/mediapipe/tasks/cc/vision/pose_landmarker/pose_landmarks_detector_graph.cc) informed the sigmoid and projection order. [OpenCV affine implementation](https://github.com/opencv/opencv/blob/4.x/modules/imgproc/src/imgwarp.cpp) informed the transform direction. Java uses continuous bilinear weights while the Windows reference uses OpenCV. Compare with tolerances. [Interpreter guidance](https://developers.google.com/edge/api/tflite/java/org/tensorflow/lite/Interpreter) supports sequential use and explicit close. [Mobile Tailor](https://3dlook.ai/mobile-tailor/) offers a two-view comparison. Its results provide no evidence of accuracy for this implementation.

Chose bundled input and the existing direct runtime over adding another SDK or capturing a person. The [exporter](../../measurement/outline_fixture.py) generated the same SHA-256 twice. The [build](../../mobile/android/inferenceprobe/app/build.gradle.kts) and runtime require the pinned fixture. Only RGB is inferred. [Pipeline](../../mobile/android/inferenceprobe/app/src/main/java/ai/fashionvision/inferenceprobe/PosePipeline.java) projects probabilities, points and confidence to the source frame. [Tests](../../mobile/android/inferenceprobe/app/src/test/java/ai/fashionvision/inferenceprobe/PosePipelineTest.java) include weak, malformed or missing output, a shifted mask, quarter turns of a non-square array, singular transform, half-pixel interpolation and border padding. The [comparison](../../mobile/android/inferenceprobe/app/src/main/java/ai/fashionvision/inferenceprobe/OutlineReplay.java) checks all views before reporting. Gates before the run were IoU ≥98%, probability MAE ≤1%, maximum point displacement ≤5 px, confidence delta ≤0.05. See [reproduction](../../mobile/android/inferenceprobe/README.md).

## Local verification

755/755 tests passed. Measurement 501 with both opt-in runtimes, Android Inference Probe 71, shared Link Probe 37, Flutter 144 and isolated loopback 2. Flutter analysis and Python Ruff passed. Initial sandbox Flutter SDK access failed and the authorized local rerun passed. Android lint had zero errors and five warnings covering SDK level (2), ChromeOS ABI, backup rules and icon. ARM64 debug only. No release approval. The final APK digest stayed unchanged after comment cleanup. The reference suite includes the Tasks SDK with possible usage metrics. The Android probe requests zero permissions.

## Device trial

Prior package matched the previous local APK and signer. Updated only ai.fashionvision.inferenceprobe.debug over ADB, left the updated test package installed. Before and after installation verified the new APK SHA-256 BDFBCFE56A73EC612B1B8C11EA6F5BA94C5B1B93F9CE4CB39760AE6B78E5C5AA. Audited assets, signing, own instrumentation target, no permissions and no activities, services, providers or receivers. Runtime permissions 0, instrumentation code -1. Linked pose and 48 wall observations passed. Outline 12/12 orientations across three images, blank after positives returned empty. Confidence deltas rounded to 0.000.

| Frame | Worst IoU | Worst MAE | Max XY error |
| --- | ---: | ---: | ---: |
| Public | 99.863% | 0.008% | 0.011 px |
| Synthetic front | 99.873% | 0.015% | 0.046 px |
| Synthetic side | 99.875% | 0.009% | 0.553 px |

Median 374.149 ms and maximum 416.103 ms across 12 CPU debug observations including preprocessing and projection. No live capture latency claim. No paid inference call. This measures agreement between implementations sharing weights. Three inputs and rotations cannot establish physical accuracy. Existing board discrepancies unchanged. No participant trial, production deployment or store data change.

## TUMHARA KAAM

No photo, measurement, repeat recording or USB work. USB debugging may be switched off. Codex owns the next check on matching torso levels and extracting front/side spans with refusal for bad views. Verify latency before using a live sequence. Keep scale, depth, actual body circumference and fit separate. [Five pilot areas](2026-12-18-425-part2-open.md) and seven of eight workstreams remain open. Codex direct implementation and review. GPT-6 High recommended for geometry verification.
