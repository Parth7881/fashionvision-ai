# 262 · Depth report checks · 16 December 2026

Part 2, G3. Codex only, no Claude usage. Reviewed the existing repository register, prior v3 evidence and [Google's implementation](https://github.com/google-ar/arcore-android-sdk/blob/main/samples/raw_depth_java/app/src/main/java/com/google/ar/core/examples/java/rawdepth/RawDepthActivity.java). [Raw Depth](https://developers.google.com/ar/develop/java/depth/raw-depth) compares depth with camera time. The [Frame reference](https://developers.google.com/ar/reference/java/com/google/ar/core/Frame) also distinguishes advancing depth time from reprojected data. Keep both tests. [Bodygram](https://docs.bodygram.com/platform/pose-guidelines) illustrates a guided capture flow without a timing reference for this experiment. No provider, upload, customer input or new tool evaluation.

The [local checker](../../measurement/depth_counters.py) now rejects single-run contradictions and multiline input. A repeat needs an earlier update, waiting cannot resume after tracking and the first tracked frame cannot match prior history. The second window may inherit history. Report a lower median rank bin rather than estimating offsets inside a bin. Two marginal counts can refer to disjoint observations. Report possible overlap bounds, never infer alignment from them. See [field definitions](../../mobile/android/stationprobe/depthprobe/README.md#reading-the-debug-counters).

[Tests](../../measurement/test_depth_counters.py) failed first with four failures and two errors. Seven focused checks and 222 measurement tests passed. Ruff checks passed. Exhaustive checks of 87,380 subset combinations and 3,002 histograms agreed. A synthetic Java replay with 402 invented 21 ms delays landed in the 16 to under 33 ms bin. This does not reconstruct the v2 measurements. No changes to the APK, acceptance rule or production code. No paid inference.

## TUMHARA KAAM

No data entry. USB follow-up in [263](2026-12-16-263-vivo-ready.md).
