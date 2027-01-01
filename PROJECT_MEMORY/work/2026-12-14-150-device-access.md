# Request 150 · 14 December 2026 · Store device access

## TUMHARA KAAM

No new install, credentials or retest needed. Owner confirmed screen fit, buttons, countdown and video, Yes/No and Home in the offline Vivo demo. This is an owner report. No live login, camera, AI or QR flow was exercised.

## Research before implementation

* [Shopify POS device management](https://help.shopify.com/en/manual/sell-in-person/hardware/manage-pos-devices) separates device visibility and remote sign-out. Use status plus a targeted owner command. Our server cannot confirm a disconnected screen has cleared.
* [Square device codes](https://squareup.com/help/us/en/article/8339-set-up-device-codes) associate a device with a business location. Resolve branch from the authenticated owner. Keep our agreed staff sign-in and avoid adding pairing codes to the phone design.
* [OWASP session management](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html) supports server-side invalidation. [PostgreSQL locking](https://www.postgresql.org/docs/16/explicit-locking.html) informed reuse of the transaction advisory lock. A pre-wait session lookup alone admitted a queued read after revocation.
* Inspected the registered [FastAPI HTTPBearer source](https://github.com/fastapi/fastapi/blob/master/fastapi/security/http.py#L270-L327) through GitHub, blob b4d79724db647c521c5b6c2f1404ba5c1e12d62a. Optional parsing can return None. Keep explicit authentication plus server-side owner checks. Existing [Flutter walkthrough](../../mobile/test/walkthrough_test.dart) uses a synthetic player. The owner's phone report complements it.
* Independent read-only review recommended cancelling reservations from ended visits, preserving saved history, using the active fitting's protocol for closure and deferring issuance until installation proof. Adopted all four. Neither an arbitrary UUID nor a claimed branch proves installation identity.

## Local results

[Migration 006](../../database/migrations/006_device_access.sql), [API](../../backend/fashion_api/main.py), [session guard](../../backend/fashion_api/access.py) and [contract](../../backend/README.md#owner-device-access) cover two operations. Same-store owner only. The directory lists registration state and times. Revocation is terminal for the registration. The server cancels unsaved claims, closes an active visit, clears display authorization and revokes all tokens for that phone in one transaction.

| Scenario | Expected | Observed |
| --- | --- | --- |
| Missing owner credentials, other branch or incorrect role | Reject or hide device | Missing route initially gave 404. Now 401, 404 or 403 respectively |
| Phone waits for lock and its session is withdrawn | No catalogue | Initially 200. Now 401 after recheck |
| Concurrent same-key revoke then second target | Safe replay then conflict | Both 204, changed known target 409. Other phone remained usable |
| Active v2 Yes visit | Close and blank | End timestamp present, display false and counter zero |
| Legacy unused and reserved links, saved visit | Invalidate unsaved only | Unused and reserved returned 409, prior saved look readable |
| Rolled-back revoke | No change until successful retry | Active after rollback, revoked after retry |

Local synthetic checks on PostgreSQL 16.2 passed. [27 API tests](../../backend/test_api.py) in 56.158 s and [16 database tests](../../database/test_database.py) in 25.770 s. Those are suite durations. Service latency and phone lock time are unmeasured. Ruff passed. OpenAPI 1.2.0 has 24 paths. No model, customer data, paid API or deployment. No fit or preview inference. Old demo APK unchanged.

## Handoff

Next connect verified staff identity and store membership, then verify installation possession before issuing a restricted device grant. Test rejection, expiry, replacement, lost connectivity and lock on the phone. No new milestone trigger. No live staff provider or Windows integration yet.

Claude Code was not invoked. Available headroom after the reserve is unconfirmed. For a future approved isolated review, supply only the [master prompt](../AI_WORKFLOW.md#master-prompt-for-a-coding-decision), public comparisons above, selected device contract, StoreGrant interface, migrations and synthetic cases. GitHub source access and local test tools were verified for Codex only. Invite alternative designs for identity and installation proof and ask for a decisive test. Codex owns verification.
