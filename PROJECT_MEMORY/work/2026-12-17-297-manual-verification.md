# 297 · Manual fallback verification · 17 December 2026

Resumed [296](2026-12-17-296-manual-entry.md). Part 2 active. Part 1 supervised scope complete. Seven streams open. Same G3 sources, [Flutter controller reference](https://github.com/flutter/flutter/blob/493b58a7f990b9f69491a0116208c713946ece77/packages/flutter/lib/src/widgets/editable_text.dart#L178-L238), design review and tool choices. No new external service or private data. Codex implemented and checked the changes locally.

## Local verification

| Check | Observed | Scope |
| --- | --- | --- |
| Flutter suite | 124/124 passed (100%) | 7 editor scenarios and 6 incompatible claim cases included |
| [Manual loopback](../../mobile/tool/test_loopback.py) | 1/1 passed (100%) | Dart client, HTTP and isolated PostgreSQL. Final run 13.897 s including fixture |
| [Signed loopback](../../mobile/tool/signed_loopback_test.dart) | 1/1 passed (100%) | Enrolled local transport, temporary software signer, synthetic identity. About 13 s |
| Measurement regression | 245/247 planned (99.2%) | 245/245 executed. Two optional MediaPipe checks skipped. 46.993 s |
| Total | 371/373 planned (99.5%) | 371/371 executed (100%). The earlier focused tests are included, not counted twice |

Five invalid payloads returned 422, covering camera and depth sources, extra confidence, unsupported height and a unit on a label. The synthetic waist chart spans 80–83 cm. Measured 32 inches (81.28 cm) matched. A skipped chest had no size. A 32 cm waist and a matching label in the wrong system separately returned empty. Signed flow produced shirt chart match M and requested trouser label 32. A revision without observations returned two unconfirmed items with null recommendations. No measurement was reconstructed from the camera. The client cannot verify whether someone typed a true reading or whether the server's chart is accurate.

Fixed the test helper's raw list type. Rechecked validation with a unit already chosen. Unusable catalogue labels cannot be silently normalized into another size or remove waist entry. Tested cancellation, failed and simulated successful capture, large text and background exit. [Flutter analyzer](../../mobile/README.md#reproduce-on-this-windows-workspace) clean. Python loopback Ruff check passed. ARM64 debug bundle built, source manifest, video registration and 96 assets checked. Windows sandbox initially blocked SDK Git pipes and temporary PostgreSQL. Local runs outside it succeeded. No backend schema, live database or account changes.

## Limits and next

Widget tests use a synthetic transport. Separate loopbacks use the real local API and disposable PostgreSQL. No physical phone, customer, live camera, hosted deployment, signed distribution APK or automatic measurement accuracy tested. No paid model use. Timings include test setup and are not app latency.

Next exercise the actual pilot UI against the local service with synthetic values, including a lost chart match, privacy on Back and a second shopper. Plan one session with GPT-6 High for that step. The earlier 4–7 session Part 2 estimate assumes independent scale validation and remains conditional. Automatic sizing stays disabled. Notify the owner before any human test.

## TUMHARA KAAM

No phone connection or personal input needed now. Optional [screen review](../../output/capture/capture-fit-input.png).
