# Part 2 · Session 45 · Supervised manual fitting on Vivo

19 December 2026. Request 459 including [equipment and phone availability](2026-12-19-460-device-setup.md) and [reconnection](2026-12-19-461-reconnect.md). Combine remaining feasible checks without another round of chart searches or synthetic model tuning. G3 continues. Codex GPT-6 direct work. GPT-6 High recommended for evidence review. No external inference or customer data.

## Scope and evidence

The [five pilot checks](2026-12-18-425-part2-open.md) still require physical and wearer evidence. The [surface comparison](2026-12-19-455-surface-cues.md) and [public style check](2026-12-19-456-india-replay.md) already cover the available data. A real USB phone adds evidence about the manual fallback. Stop when three independent visits and their database cleanup are verified or a specific device limitation prevents it. Keep automatic sizing disabled.

Reviewed milestones, tool guide, repository register, mobile and measurement guidance, Impeccable and existing [signed UI checks](../../mobile/tool/signed_ui.dart). Same gap, no new SDK dependency in the store app. Used [Flutter integration testing](https://docs.flutter.dev/testing/integration-tests), [Flutter repository](https://github.com/flutter/flutter/tree/master/packages/integration_test) and the installed SDK binding implementation to run real Flutter widgets with simulated text and taps. Used [Android reverse port forwarding](https://developer.android.com/develop/ui/views/layout/webapps/access-local-server) for a TLS loopback server. The Uvicorn settings page was inaccessible, so verified the local package through the existing fixture. The first Sizebay URL failed. [Sizebay product guide](https://sizebay.com/en/virtual-try-on/) distinguishes product-specific sizing from photo preview. We kept the existing explicit measurement and label contract. Their marketing claims do not validate our accuracy. No new GitHub repositories. Register check passed for 63 entries.

## Test design

[Host](../../mobile/tool/device_rehearsal.py) copies store sources to a temporary project and checks the merged manifest and app ID before installation. [Device test](../../mobile/tool/device_rehearsal.dart.in) uses an isolated phone grant, local test API and disposable PostgreSQL. No staff login, cloud store, camera, operator data, or real stock. The host checks visits separately from the UI. No screenshots or customer records in the report. The one-use grant assumes a trusted local testing environment. Keep it out of deployment.

| Synthetic input | Required outcome |
| --- | --- |
| Chest 98 cm and explicit waist label 32 | Shirt M, trouser 32 identified as requested |
| New visit, skip | Empty manual fields, both fits unconfirmed, no inherited label |
| Chest 101 cm shared by M and L, waist 32 inches | Shirt unconfirmed, unique trouser chart match 32 |

Every visit requires explicit display confirmation, a details check and return to home. Verify three closed visits with no active fitting, measurements, remaining shortlists or ranking hashes. Ended visit bookkeeping may remain in the disposable database. No physical accuracy or wear inference from these checks.

## Failure paths

The connected run then stopped at step two. The test host mistakenly denied the [store client's read-only v1 catalogue route](../../mobile/lib/src/api.dart). Reproduced 404 instead of 200 in a focused regression. Allowed GET of that path only alongside the fitting v2 routes, and checked readiness before the first tap. POST and a trailing slash remain rejected. No production endpoint changed.

Scoped package checks to the primary Android profile after a secondary-profile access error. Disabled incremental Kotlin compilation only for the temporary workspace after a Windows file lock. Flutter's log reader failed to connect to the first debug install. Switched to an APK with a private verdict. USB dropped during the next run and the app reported a manual step failure. Android used code_cache for systemTemp. Made the primary profile path explicit, recorded a numeric step and checked for the exact reverse mapping before removal. No failed run counts as a pass.

## Local verification

With the catalogue corrected, the phone reached ranking after manual entry but reported offline. Centring and checking taps confirmed that the screen advanced to the ranking request. The host saw no ranking response. With the local server keeping idle sockets open for 60 seconds, all three visits passed and the three closed rows had no residual observations, lists or hashes. That check isolated a timing sensitivity. The exact transport failure was not captured.

The [Dart idle connection setting](https://api.dart.dev/dart-io/HttpClient/idleTimeout.html) and bundled SDK source use 15 seconds. Installed Uvicorn uses 5 seconds. The [USB socket check](../../mobile/tool/check_usb_idle.dart) showed that the original client reused a socket after four seconds. It uses a real Dart server, a 150 ms reuse interval to allow return to the pool and a four-second pause. The original policy failed the final comparison on an isolated copy. The [client](../../mobile/lib/src/api.dart) now retires idle IPv4 loopback connections after three seconds. Three consecutive checks reused the immediate connection and opened a fresh one after a pause. Keep remote origins, request deadlines, retry rules and TLS checks unchanged. The server override was removed for the final run.

[Host regressions](../../mobile/tool/test_device_rehearsal.py) 6/6, Ruff clean. Store Flutter analysis clean and tests 134/134, local loopback checks 2/2 passed. Including the one distinct idle socket test gives 143/143 local checks. See [reproduction](../../mobile/README.md#supervised-android-fitting-rehearsal). Test APK and temporary workspaces are excluded from the store build. No release, model update, external account action or deployment.

## Final Vivo run

With the standard five-second server setting, all three scripted visits passed on the connected Vivo using a fresh ARM64 debug build. Six successful shortlist reads, three successful finishes, three ended visits. Zero active visits, entries, stored observations, live or stale lists and hashes, display false. Verified both trial package IDs absent on the primary profile, no reverse mappings and zero temporary fit45 build folders. The earlier 60-second run is a comparison only. The merged manifest checks rejected camera access. No human input or sign-in verification. A debug run on one device cannot establish other phones, remote networking or wear accuracy.

Part 2 has 45 counted sessions, zero additional sessions for this device rehearsal. Seven streams remain unfinished. All five pilot areas still have work. Codex owns the independent two-span physical audit once a suitable reference is available. Avoid more repetitions with unchanged data. The automatic measurement path, participant readiness, independent body comparisons and real stocked garment fit remain unverified. No reliable estimate for those outcomes.

## TUMHARA KAAM

No further phone test, customer photo or purchase requested. If an independently checked long reference becomes available, that is the first useful input for the physical test. The existing tape remains usable for setup.
