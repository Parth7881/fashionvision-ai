# Part 2 · Session 31 · Manual fitting and automatic measurement

18 December 2026. The two requested review sessions are complete. Keep manual fitting available for controlled development with synthetic stock. Do not deploy this build, claim camera accuracy, use it with shoppers or approve an automatic size. [Session 30](2026-12-18-423-india-charts.md) covered the measurement denominator and independent unit columns.

## What works locally

The signed [manual flow](../../mobile/tool/signed_ui.dart) uses the Flutter screens, local HTTP service and disposable PostgreSQL. The identity, signing hardware and camera are simulated. Typed measurements, explicit labels and no measurement are separate choices. The [Dart check](../../mobile/tool/test_loopback.py) verified that a camera estimate cannot be submitted as a manual source. A failed countdown took no photo and made no additional request until the explicit manual choice. A chart withdrawal removed the affected recommendation. These tests do not verify garment comfort.

Two new cases extend the original seven visits. The failure model was a response arriving after focus loss or an unsubmitted draft surviving a pause. In visit eight the bridge held the real ranking response after confirming one stored observation. The app became inactive and resumed before delivery. No summary, gallery permission prompt or additional shortlist fetch appeared. In visit nine a direct pause with text in the editor removed the field and text on the first pumped frame. Both cases stayed locked. All nine closed visits had zero observations, stale shortlists and retired rank fingerprints in the fixture. This does not audit backups, the keyboard, unrelated logs or a hosted database.

| Session 31 local suite | Passed | Time |
| --- | ---: | ---: |
| Measurement, including optional SDK tests | 396/396 | 51.9 s |
| Flutter package | 128/128 | 38 s |
| Signed local integration | 2/2 | 51 s |
| Dart to local service | 2/2 | 18.4 s |
| Packaged manifest regressions | 5/5 | under 1 s |

Total 533/533 (100%). Visits are included in one signed test. Session 30 counts are excluded. Flutter analyzer, Dart formatting and Ruff on changed Python files passed. No paid inference. Local times include test harness overhead. Live performance and body accuracy remain unmeasured.

## Build and access boundary

Built the default [main entry](../../mobile/lib/main.dart) explicitly using Flutter debug ARM64 and no enrolment configuration. APK local output is mobile/build/app/outputs/flutter-apk/app-debug.apk. SHA-256 16259E739462A1E676AE1BEA0EDAD4F387F23D5EC19FB148604F9FAD93CF2836. One debug signer, v2 signature verified. [Android check](../../mobile/tool/check_android.py) matched 96 app assets, checked archive integrity and compared actual packaged permissions. The source declares internet. The APK adds network state, wake lock and a package-specific receiver permission. No camera permission. Backup and cleartext traffic disabled, excluded from recents. The [host](../../mobile/android/app/src/main/kotlin/ai/fashionvision/store/MainActivity.kt) sets a secure window and disables state restoration. These are static checks. The [opt-in pilot](../../mobile/lib/pilot.dart) is separate. No new installation, hosted migration, device run or deployment. The [earlier Vivo pilot](2026-12-14-198-pilot-complete.md) exercised access and revocation only.

Source-only checks missed merged permissions. Added [negative tests](../../mobile/tool/test_apk_manifest.py) first against the missing checker. Verified the direct test runner executed five cases including injected camera permissions, changed package, missing flags and unexpected activities. Use the [build instructions](../../mobile/README.md) for reproduction. The sandbox blocked Flutter's Git pipe and previously blocked PostgreSQL startup. Approved local runs used the workspace SDK and disposable clusters.

## References and decision

Reviewed G3 and mobile register, milestones, tool guide and [Impeccable](../../tools/design/IMPECCABLE.md) for shared-screen privacy. Checked 61 register entries offline. Used [Flutter binding source](https://github.com/flutter/flutter/blob/493b58a7f990b9f69491a0116208c713946ece77/packages/flutter_test/lib/src/binding.dart) and [lifecycle guidance](https://api.flutter.dev/flutter/dart-ui/AppLifecycleState.html) to separate transport from delivery and exercise a skipped inactive event. [Android merging](https://developer.android.com/build/manage-manifests) and [APK Analyzer](https://developer.android.com/tools/apkanalyzer) informed the packaged check. [UNIQLO MySize](https://faq-eu.uniqlo.com/articles/en_US/Knowledge/MySize-Assist-EU) is a comparator for assisted input only. No new repository or provider trial. Public references only. GPT-6 local work, High recommended for the next evidence review.

## Remaining evidence

1. Independent scale and depth. The [flat check](2026-12-18-421-old-wall.md) reused one tape. The [rod](2026-12-18-419-spacing.md) averaged 1.69% high. No correction or retake based on the grid result.
2. A separate camera implementation, reviewed data handling, owner notice and participant consent must precede [independent measurement trials](../../measurement/HEIGHT_TRIAL.md). No held-out human measurements here. Retain refusals and missing visits in the denominator.
3. An exact store item, approved supplier evidence and independent wear outcomes are required for fit validation. The two online comparisons found 192 differing decisions and confer no store approval.

Part 1 closed for supervised scope. Part 2 local review closed after 31 sessions. Seven streams still have open work. No further scheduled retest until evidence or implementation changes. If Part 2 resumes, use 32. Part 3 is next for separate preview work only. No provider evaluation started.

## TUMHARA KAAM

No USB, purchase, retake or personal photos now. No customer use of this debug package. Await a separate notice before any participant trial.
