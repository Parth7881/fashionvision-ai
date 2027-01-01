# Request 158 · 14 December 2026 · Signed store-phone exchange

## TUMHARA KAAM

Keep the working walkthrough. No installation, live account, private key or personal data is needed for this local integration test.

## Test boundary

[Request 157](2026-12-14-157-android-session.md) exercised the Flutter session client with simulated network responses. The separate fitting loopback started with a device token. This increment checks the missing exchange, using the existing [Flutter session adapter](../../mobile/lib/store_session.dart), [HTTP transport](../../mobile/lib/src/api.dart), [enrolment](../../backend/fashion_api/enrolment.py), [renewal](../../backend/fashion_api/renewal.py) and a disposable PostgreSQL database.

Keep the test outside the shipped app. Use an ephemeral owner identity and a software signing key in place of the external identity service and Android Keystore. The test may use the existing loopback HTTP exception solely for 127.0.0.1. The client origin for normal use remains HTTPS. No sizing, camera, renderer, customer profile or QR behaviour is involved.

## Evidence behind the test

* [Flutter test binding](https://api.flutter.dev/flutter/flutter_test/TestWidgetsFlutterBinding-class.html) substitutes a failing HTTP client by default. [Dart scoped HTTP overrides](https://api.dart.dev/dart-io/HttpOverrides/runWithHttpOverrides.html) allow real network requests inside a test zone. Keep the normal unit tests isolated. Use real asynchronous execution for the [mock platform handler](https://api.flutter.dev/flutter/flutter_test/TestDefaultBinaryMessenger/setMockMethodCallHandler.html).
* [Dart process guidance](https://api.dart.dev/dart-io/Process/start.html) calls for consuming both output streams. Use a private pipe for software signing and never place credentials in command lines or diagnostics. Bind only the application server to a temporary loopback port.
* Inspected the registered [PyCA cryptography 51.0.1 signing interface](https://github.com/pyca/cryptography/blob/51.0.1/src/cryptography/hazmat/primitives/asymmetric/ec.py#L97-L104) via GitHub and the [ECDSA encoding guide](https://cryptography.io/en/stable/hazmat/primitives/asymmetric/ec/). Sign the decoded server bytes on P-256 with SHA-256 and DER output. A deliberately invalid signature must fail before the successful attempt.
* [Supabase session guidance](https://supabase.com/docs/guides/auth/sessions) describes response loss after rotation. Drop a successful response after the server commits, then check that the same signed attempt recovers the same replacement. [Shopify POS device controls](https://help.shopify.com/en/manual/sell-in-person/hardware/manage-pos-devices) informed the independent owner logout case. Test the actual Fashion Vision device revoke path.

## Review and handoff

Claude Code Fable High reviewed the test boundary. Codex accepted a scoped network override, a short synthetic owner token and a client-only time offset. Leave the server clock and fitting deadlines alone. Sent the isolated G2 register map, selected sources, case descriptions and access limits to Claude Code with tools disabled. No live provider, connected handset, private archive, store data or third-party deployment was used. No new milestone trigger.

## Verified locally

Claude Code Opus High authored the fixture and Flutter test. Fable High revised credential-safe assertions and required a clean child exit. Codex applied the source and verified it independently. Claude CLI estimated USD 2.70 across the design review, implementation and corrections.

* The signed test passed twice against fresh local PostgreSQL clusters in about 10 to 11 seconds per run. A modified signature received HTTP 401 and no grant. The valid signature enrolled a new installation, read a populated catalogue and started a fitting.
* A lost reply after committed renewal triggered a retry with the same UUID, bearer and signature. The retry recovered the same replacement. The fitting ID, revision, display version and deadlines stayed unchanged. The API rejected the previous bearer and returned HTTP 401 for the replacement after an independent owner revoke. The disposable fixture confirmed its live grant count fell from one to zero.
* Flutter analyzer and Ruff passed. All 74 existing Flutter tests and the separate manual fitting loopback passed. Both signed fixtures exited cleanly and the repeat left zero disposable cluster directories.
* A software P-256 key and synthetic staff identity stood in for Android Keystore and the identity provider. Actual handset enrolment, login and confirmed logout need a supervised trial. Codex next validates the trusted staff provider and authorized branch selection before that trial.

The [mobile test instructions](../../mobile/README.md#signed-device-loopback) provide the reproduction command. The resumed verification is recorded in [Request 160](2026-12-14-160-signed-loopback-verified.md).
