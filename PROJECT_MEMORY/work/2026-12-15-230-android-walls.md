# 230 · Camera-free Android wall replay · 15 December 2026

Part 2 of 8. Seven delivery streams open. Continue the [Windows comparison](2026-12-15-229-wall-recheck.md). The [Vivo stop](2026-12-15-226-wall-guard.md) remains unexplained. No original camera frame exists for that event. Use only generated wall bytes and the pinned public fixture.

## Criteria chosen before device results

* Use the five highest-scoring shadow scenes from the exploratory sweep, alongside the same five seeds without the shadow. Seed order 1255, 1123, 1026, 1446, 1252. Freeze normal illumination and geometric pattern. Include black and public controls. Repeat at 0, 90, 180 and 270 degrees. These are 48 evaluations of 12 inputs, with no population accuracy inference.
* Keep detector score threshold 0.5 inclusive. Require the same decisions as Windows and no absolute difference greater than 0.05 in maximum sigmoid score per input and orientation. This engineering check uses the earlier diagnostic tolerance. It is not a physical accuracy target. Require all existing permissions, hashes, raw and linked checks. Reject missing or invalid results. A match leaves sensor processing and live-scene variation open.
* Run this in the isolated inference probe. No shutter, no camera or network permission, no store APK change. Do not change sensitivity, enable sizing or request a participant.

## Sources

Checked the G3 register. The [MediaPipe source](https://github.com/google-ai-edge/mediapipe/blob/master/mediapipe/tasks/cc/vision/pose_detector/pose_detector_graph.cc) sets 2,254 boxes and sigmoid scores. [Pose Landmarker](https://ai.google.dev/edge/mediapipe/solutions/vision/pose_landmarker/python) separates initial detection and pose presence. Preserve both existing gates. Use only the first score for comparing wall inputs. [LiteRT Interpreter](https://ai.google.dev/edge/litert/api_docs/java/org/tensorflow/lite/Interpreter) requires sequential access and explicit resource release. [ML Kit](https://developers.google.com/ml-kit/vision/pose-detection) offers single-person pose detection. Changing models would confound the comparison. Use [instrumentation raw results](https://developer.android.com/studio/test/command-line) and verify the Android result code independently from the shell exit.

## Local implementation

Claude Code Opus 5 High authored the [exporter](../../measurement/wall_fixture.py), [Python tests](../../measurement/test_wall_fixture.py), [Java replay](../../mobile/android/inferenceprobe/app/src/main/java/ai/fashionvision/inferenceprobe/WallReplay.java), [JVM tests](../../mobile/android/inferenceprobe/app/src/test/java/ai/fashionvision/inferenceprobe/WallReplayTest.java) and debug integration. Only scoped project material and public references went into isolated calls. No owner photo or recorded frame. See [build and run instructions](../../mobile/android/inferenceprobe/README.md).

Codex checked missing implementation failures, replay order, input validation, control values and instrumentation results handling. The exporter returns early on an identical file, so exclusive creation is compatible with reruns. Rerunning produced 9,216,000 bytes, SHA-256 `75baa46754fbd45b5c96bb764d7e981ecb4019abf656e9082bb840684d6e3646`. Ruff passed for both Python files. The measurement suite with MediaPipe enabled passed 202 tests, including 12 new fixture tests.

The first build passed 61 JVM tests. Review caught a 200-character field limit that could hide individual scores. Requested a correction before installation. Claude also pointed out that constant estimates for each wall group might pass the tolerance. Check all scores including ordering, variation within pairs and both controls, even if the aggregate verdict passes. Preserve the original criteria.

## Final build

Claude split the fields by input. A regression test checks all 48 peak values and all failing angles even when every comparison fails. The offline rebuild with all tasks rerun passed 63 JVM tests with zero skips. Lint reported zero errors and five warnings about SDK versions, ABI and manifest settings. Keep this arm64 research build local. Gradle could not initialize optional analytics in the sandbox. No change to account settings.

Verified v2 signature, expected signing certificate, debug package, zero requested permissions, no launcher, backup disabled, two arm64 libraries and all four asset hashes. APK SHA-256 `5265F6F1B48A5665D12AB42F3D7A9506A8A1E8D922AA45892108E1DD9CE4C95D`. Four isolated Opus High calls reported about USD 1.98 total. No deployment. See [device results](2026-12-15-231-vivo-walls.md).

## TUMHARA KAAM

Connection completed in request 231. No personal media or live human trial. [Advance notice and consent](2026-12-15-216-vivo-linked.md) remain required before a live human test.
