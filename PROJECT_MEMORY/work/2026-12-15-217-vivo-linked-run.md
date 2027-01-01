# 217 · Linked pose check on Vivo · 15 December 2026

Part 2 of 8. Seven delivery workstreams remain. After [USB recovery](2026-12-15-216-vivo-linked.md) the Vivo V2513, Android 16, arm64-v8a reached device state. Used the [predeclared reference checks](2026-12-15-215-android-linked.md), [probe guide](../../mobile/android/inferenceprobe/README.md) and [raw instrumentation criteria](https://developer.android.com/studio/test/command-line).

## Installation and local checks

Verified the installed [prior APK](2026-12-15-213-vivo-inference.md) by SHA-256. Android rejected the first replacement with INSTALL_FAILED_UPDATE_INCOMPATIBLE. The 215 build had used the default user debug signer because ANDROID_USER_HOME was omitted. Confirmed the project-local debug signer matched the installed certificate. Restored the existing [host setting](../../mobile/README.md) for this build and rebuilt offline from the same sources. No uninstall, data clear or signing key change. Installed the separate debug probe with replace for user 0. It remains installed.

* Installed and local APK SHA-256 both `2EAB308C8C57654011C956BF34D9E42EBF68BAF29EDA7625BC89B96A7F7F795B`. Certificate SHA-256 `6bd665a7a6346d16b65e89f82a3070429558c6ef23e31d7ac244b8b347c80f97`. Verified signature v2, same self-target, no permissions or exported app screens, same two model digests and fixture digest as 215.
* Build, unit test and lint tasks succeeded with Gradle reusing unchanged results. Verified 49 JVM tests with no skips or failures. Five previously documented warnings remain. No implementation changes, additional Claude calls or production deployment.

## Live device results

Three independent instrumentation invocations returned code -1, both pass fields, zero requested permissions, two models checked and ten raw timed passes per model. Both raw models returned finite outputs that changed with the input. Each run verified the same public RGB fixture digest, 33 landmarks in all four orientations and zero raw positives on the black control.

All 12 positive comparisons had mean 0.0094 px, p95 0.0259 px and max 0.0285 px at reported precision against the Windows MediaPipe reference. Limits were mean 5 px and max 15 px for the 1,000 px long edge. Each rotation is the same scene. This result does not establish human measurement accuracy.

| Run | First 0° ms | 90° ms | 180° ms | 270° ms | Blank ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1 | 342.60 | 121.23 | 141.52 | 144.34 | 43.90 |
| 2 | 349.65 | 131.75 | 120.62 | 125.84 | 49.47 |
| 3 | 332.55 | 122.46 | 129.38 | 121.69 | 40.94 |

The first linked call was always upright, so timing cannot isolate orientation from first-use effects. These times exclude camera, preview, fit ranking and garment rendering. No sustained frame rate claim. No personal capture, camera permission, login or provider call. The raw aggregate logs remain local under tmp/fv216.

## Next

Plan one focused session for camera input conversion, orientation and lifecycle checks using synthetic inputs and an empty scene. Claude Code Opus High for code and tests, Codex High for review and verification. Keep the manual height fallback and automatic sizing disabled. Independent depth, hidden feet, real-world validation and fit remain open. Follow [advance notice](2026-12-15-216-vivo-linked.md) before any live human trial.

## TUMHARA KAAM

USB can be disconnected. No personal photos or measurements needed.
