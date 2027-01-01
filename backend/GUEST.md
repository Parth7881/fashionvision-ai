# Private guest visit · Parts 7.01 and 7.02

Use the [restricted HTTPS gateway](../release/GATEWAY.md) in guest mode. Device operations stay on the private store service.

For the optional account-enabled deployment, see the [customer runbook](CUSTOMER.md). This page describes guest-only behaviour. Use the shared browser bundle built with the customer schema in both modes.

[Contract](openapi-guest.json) · [Guest API](fashion_api/guest.py) · [SQL 035](../database/migrations/035_guest_visit.sql) · [Android](../mobile/lib/src/guest_panel.dart) · [Browser](../staff/guest/client.tsx) · [Design](../architecture/04-website.md)

## Scope

A shopper can take a catalogue shortlist away from an enrolled store phone. The store phone may keep its own product view hidden. This feature lets the shopper approve sharing looks and size advice with one browser. No raw body readings, media, sign-in, account ownership, permanent save or reservation of physical inventory. Separate paired try-on permissions never authorize this transfer. The guest capability is off by default.

| Step | Contract and invariant |
| --- | --- |
| Start | An authenticated device checks GET /v3/capabilities. Only guest=true enables Get QR. POST /v3/fittings/{id}/handoffs requires the active device, current fitting revision and display version. A generated PNG must decode to its own URL. A fresh issuance replaces an unclaimed QR. At most 20 issues per fitting. |
| Connect | The URL contains only an opaque fragment after /claim. The client removes it from the active URL. A GET makes no reservation. On an explicit tap, POST /v3/guest/reservations binds a browser to the first successful reservation within 60 seconds. A retry uses the same token and random UUID in memory. The database keeps digests for the link and binding. |
| Compare | The visitor sees six digits via GET /v3/guest/status. The issuing device polls GET /v3/fittings/{id}/handoffs/{pass_id} with revision and display_version. Compare the digits in person. Only that device can POST /v3/reservations/{reservation_id}/decision. The six digits alone cannot approve. Reject incorrect codes. |
| Read | GET /v3/guest/visit requires the exact ID plus bound cookie. The clean /visits/{id} page can reload. A bare /claim cannot recover an earlier visit. One active cookie slot per browser profile. A second profile with the URL cannot read the visit. |
| Refresh | Pending checks run every two seconds. Approved visits refresh roughly every four seconds while visible. An item sold since ranking loses its recommendation. Pair policy change or stock quarantine blocks reads. No persistent web storage for visit data. Offline, hidden, expired or denied views clear details. An already visible page can lag behind revocation until its next check. |
| End | A fitting revision, display change or device revocation cancels access. Finish cancels unapproved grants. An approved list can survive Finish until ten minutes after the first reservation. Device credentials must remain valid. Database time is authoritative. Expiry denies access even if cleanup is delayed. The expiry worker removes residual lists and passes for closed fittings in batches of 100. |

## Release and rollback

1. Use the existing server image dependencies including OpenCV. Apply migrations through 036 before upgrading the API and expiry worker. Verify each branch's dedicated expiry login and assignment. Monitor expiry failures, overdue counts and guests_purged. Test actual deletion under that login. Keep the worker running during rollback.
2. Build the web assets with the pinned staff lockfile, without the desktop entry point. The guest TypeScript bundle, HTML and CSS are packaged with the API. Keep the reserved server handoff key stable across workers and do not log it. Set FV_GUEST_ORIGIN to a canonical lowercase HTTPS origin without a path, trailing slash or default port. Startup checks the assets and database functions. All replicas must agree on the origin, key and schema.
3. At the guest edge allow only GET /claim, /visits/{id}, /guest.js, /guest.css, /v3/guest/status and /v3/guest/visit plus POST /v3/guest/reservations. Preserve Host, Origin and Date. Serve only TLS. Strip untrusted forwarded headers. No third-party assets, caching, analytics or service workers. Redact path IDs, query strings, bodies, idempotency headers, bearer tokens and cookies from logs. Bound connection counts and rate limit new reservations and reads before forwarding. Respect 2 s and 4 s polling. Use fixed-length JSON bodies up to 2048 bytes for these v3 writes. Keep authenticated device routes on the store API. Deny legacy sharing at the gateway even if configuration changes.
4. Before enabling, check readiness on every replica and perform a two-phone trial with approved test inventory. Confirm optical legibility, explicit match, reject, expiry, network loss and the original list after Finish. Monitor response latency, error rates and cleanup lag in staging. Roll back by blocking new issuance and public guest access first, draining grants and verifying cleanup before disabling the flag. Never route guest requests to development claims.

## Local verification from project root

Use isolated test databases. Use the camera Python for OpenCV, the project Flutter SDK for Dart, and the installed Chromium headless shell for the TLS test. The temporary certificate, browser state and generated identities are test-only.

```powershell
& '.\measurement\.venv\Scripts\python.exe' -B backend/export_contract.py --guest
& '.\measurement\.venv\Scripts\python.exe' -B backend/export_contract.py --customer
Push-Location staff
try { npm.cmd run guest:build } finally { Pop-Location }
& '.\measurement\.venv\Scripts\python.exe' -B backend/test_guest.py
& '.\measurement\.venv\Scripts\python.exe' -B backend/test_guest_browser.py
python -B backend/test_release_package.py
python -B mobile/tool/test_loopback.py
```

[API cases](test_guest.py) and [TLS harness](test_guest_browser.py) use disposable credentials. The [Dart transport driver](../mobile/tool/guest_transport.dart) accepts only loopback TLS. The [Chromium checks](../staff/guest/browser.mjs) exercise the real bundled web app. Physical scan quality, signed deployment and production traffic remain unverified.
