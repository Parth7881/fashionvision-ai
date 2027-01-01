# 266 · Depth diagnostics by time window · 17 December 2026

Workstream 2 active, seven delivery streams still open. Codex only. No Claude calls or paid inference. The [v4 APK](2026-12-16-265-comparison.md) matched its recorded SHA-256 and passed signature verification. No USB device was accessible through ADB and Windows had zero matching present Vivo or Android ADB entries. No install, camera session, human trial or deployment.

## Evidence and decision

Checked the G3 register, milestones and tool guide. Public GitHub access to [Google's RawDepthActivity](https://github.com/google-ar/arcore-android-sdk/blob/main/samples/raw_depth_java/app/src/main/java/com/google/ar/core/examples/java/rawdepth/RawDepthActivity.java) confirmed tracking gates sampling. [Tracking failure reasons](https://developers.google.com/ar/reference/java/com/google/ar/core/TrackingFailureReason) and [Raw Depth confidence](https://developers.google.com/ar/develop/java/depth/raw-depth) describe different limits. [Bodygram's pose guidance](https://docs.bodygram.com/platform/pose-guidelines) is a capture reference without an independent timing or accuracy reference. No external upload, new repository or product integration.

Zero fresh centres alone left the last two v3 runs indistinguishable. Using the final pause reason alone could also mislabel a recovered run. The [local checker](../../measurement/depth_counters.py) now labels the strongest available observation independently for each window. [Definitions](../../measurement/README.md) preserve missing evidence and exclude diagnostic pixels from sizing. No APK or threshold changes.

## Verification

New tests first reported seven missing-field errors. All 11 [focused tests](../../measurement/test_depth_counters.py) and 226 measurement tests passed with optional MediaPipe fixtures enabled in the full run. Ruff lint and format passed. Windows blocked output pipes in the sandbox and the scoped local checks ran after review. Repository register verified 60 entries.

- Replayed [264](2026-12-16-264-still.md). Expected 433 minus 20 equals 413 tracked frames. The 35 inspected pairs had no valid patch pixels. The later 299 frames had zero pairs. All three results matched.
- [265](2026-12-16-265-comparison.md) supplied the all-waiting regression case. No tracked frames or inferred depth rejection. A separate synthetic v4 Java replay had delayed centres only in both windows. Automatic sizing stayed off.

Next use the verified v4 build on Vivo against a well-lit, static, irregularly detailed target. Verify idle state first and wait for the owner's Start. Independent distance accuracy remains open.

## TUMHARA KAAM

Reconnect the unlocked Vivo in File Transfer mode when available. Keep the camera off until the guided trial. No photos or human testing required.
