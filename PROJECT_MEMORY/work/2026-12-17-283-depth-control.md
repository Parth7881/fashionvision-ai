# 283 · Raw and processed depth comparison · 17 December 2026

Part 2 active, seven delivery streams open. The owner wants the smallest credible number of sessions while keeping validation intact. This is the local portion of the [planning range](2026-12-17-282-session-plan.md). One controlled Vivo comparison is next. Allow roughly 4–7 further focused sessions if a usable scale path emerges and independent measurements are available. A sensor change, unsafe acceptance or retests can extend the estimate. Production accuracy and rollout remain unestimated.

## Primary evidence

Checked the G3 register, milestone reminders, tool guide and Impeccable mobile guidance. The public GitHub connector returned Google’s [RawDepthActivity](https://github.com/google-ar/arcore-android-sdk/blob/main/samples/raw_depth_java/app/src/main/java/com/google/ar/core/examples/java/rawdepth/RawDepthActivity.java) and [DepthData](https://github.com/google-ar/arcore-android-sdk/blob/main/samples/raw_depth_java/app/src/main/java/com/google/ar/core/examples/java/rawdepth/DepthData.java). Blob prefixes 6a2c42fa and c8a0b9d1. The sample uses RAW_DEPTH_ONLY and a GL path. Its equality check for new depth conflicts with Google's [raw guidance](https://developers.google.com/ar/develop/java/depth/raw-depth). Preserve the stricter advancing timestamp check and never accept replays. Avoid a second camera owner. [Frame](https://developers.google.com/ar/reference/java/com/google/ar/core/Frame) describes stale returns, little-endian buffers and missing data. [Motion guidance](https://developers.google.com/ar/develop/depth) explains why a stationary setup needs direct testing. [Bodygram](https://docs.bodygram.com/platform/pose-guidelines) informs framing only. No external input sent. No new repository needed. No Git metadata in this project root.

## Decision and limits

[Vivo v8](2026-12-17-280-preview-trial.md) produced no usable signal. Use [AUTOMATIC](https://developers.google.com/ar/reference/java/com/google/ar/core/Config.DepthMode) in the isolated debug package only. [Build 9 protocol](../../mobile/android/stationprobe/depthprobe/README.md#processed-depth-comparison) keeps v7 raw scoring intact, adds a bounded processed signal check to the same tracked session and keeps preview on. Side-by-side availability can separate a processed-only result from two unavailable streams. Both come from the same SDK. Aggregate counts cannot prove same-pixel time correspondence. No distance fallback, causal claim about preview cost, body sizing or accuracy. A preview-disabled arm would require a separate controlled run if overhead becomes a concern.

## Verification

New Android and Python tests failed initially with absent symbols. Four Android controls exercise bucket limits, strided high-byte data, rejected timestamps and processed-only positives. The Python checker independently rejects impossible counts, mixed formats and extra lines. Synthetic stdin replay yielded one processed hit, zero raw successes and sizing disabled. All 33 JVM tests passed. Android lint had zero errors and four existing warnings on target, compile SDK, ChromeOS ABI and data extraction. Flutter analysis clean, all 111 tests and the isolated database loopback passed. Measurement discovery ran 231 in 41.491 s, 229 passed, two optional MediaPipe integration tests skipped under the default telemetry boundary. Ruff passed for the changed Python files. Register checked 60 entries. No paid inference.

Verified signed debug APK at tmp/fv283/depthprobe-v9.apk, SHA-256 5463CB3A655E2D5B62A0689C9DF8377335F27BC58CABE28232B84298B69C3C6C, ARM64, CAMERA only. Kept the prior v8 artifact locally. USB unavailable at both checks. No installation, trial, personal capture or rollout yet. First compare with the same empty textured target and unchanged 15 s baseline. Check elapsed time, preview, independent timing windows and camera release. If both streams have no actionable data, evaluate a separately calibrated fixed-station method before more human work.

## TUMHARA KAAM

When available connect the unlocked Vivo by USB with File Transfer. No camera action until the build is verified on the phone. No human testing.
