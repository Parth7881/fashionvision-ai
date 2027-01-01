# Fashion Vision · First fitting API

[Session 101 operational checks](../release/README.md) require migrations through 038 for [scheduled monitoring](../release/SCHEDULED.md). Uvicorn exposes a liveness check, a writable database readiness check and token-protected aggregate metrics. Keep operational routes off the public gateway. The expiry worker writes its own heartbeat on commit. Run export_contract.py with --check to enforce a read-only contract comparison.

[7.03 and 7.04 customer accounts](CUSTOMER.md) · Apply migration 036 before the current expiry worker and API. Optional separate customer issuer, 47-path contract. Guest-only mode remains available. Earlier migration numbers below refer to previous milestones.

[7.01 and 7.02 private guest visits](GUEST.md) require migration 035, including for the current expiry worker. The opt-in guest contract has 36 paths and replaces legacy sharing routes when enabled. Build the browser assets before packaging. Production activation and signing remain pending.

[Capabilities and checked stock](STOCK_SYNC.md) · migration 034 first. Current default contract has 35 paths and the optional desk contract has 60. The counts and rollout notes below refer to prior milestones.

[Stock version · 6.01](../PROJECT_MEMORY/work/2026-12-26-745-stock-sync.md). The optional desk contract had 57 paths. GET /v2/desk/stock-version reads the authenticated staff branch ID and a decimal revision string. Consumers must check the branch, compare revisions without conversion to floating point and reload their authorized view after a change. This signal cannot establish availability, catalogue freshness or reservation. Deploy desk support before enabling a client that uses the signal. The standard API then exposed 34 paths.

[5.07 owner reporting](../staff/REPORTS.md) uses migration 033 under the existing branch desk switch. GET /v2/desk/report accepts 1, 7, 30 or 90 calendar days. Test access, links, recovery and date boundaries via python -B backend/test_reports.py. The default API remains unchanged.

[5.06 sales and returns](../staff/COUNTER.md) requires 032 and FV_COUNTER=1 with desktop and branch desk enabled. The extended schema includes basket, view and action routes. Coordinate all writers before changing the flag. Run python -B backend/test_counter.py for conflict, recovery and inspection checks.

[5.05 receiving](../staff/RECEIVING.md) requires migration 031 and the extended desk. Enabling FV_RECEIVING disables new legacy receipts on that instance. Coordinate all replicas and clients before switching.

For optional [catalogue imports](../staff/IMPORTS.md), also apply [030](../database/migrations/030_catalogue_import.sql), enable the desk and supply the pinned reader overlay for documents beyond CSV. Keep real uploads disabled until the release checks in the operating guide pass.

Apply all migrations through [029](../database/migrations/029_branch_desk.sql) before upgrading the API and expiry worker, including stores with preview disabled. Follow the [paired preview deployment sequence](TRY_ON.md). Monitor maintenance failures and preview cleanup counts separately from provider deletion.

[Instrumented camera mode](STATION.md) uses migration 023. Apply it before this backend even for manual visits. No field profile is enabled. Keep registered installations out of legacy fixed-line trials.

[Staff desktop](../staff/README.md) uses the current branch and sign-out endpoints with [migration 022](../database/migrations/022_staff_signout.sql). Optional desktop origin access is off by default. Verify with `python -B backend/test_staff_desktop.py`.

[Part 4 ranking replay](../PROJECT_MEMORY/work/2026-12-25-708-ranking.md) uses synthetic inventory. Run `python -B backend/ranking_replay.py --timing` from the root with the test dependencies. The [optional staff reviews and Flutter ranking](OUTFITS.md) require migrations through 027 and separate enablement. Run `python -B backend/test_outfit_service.py` for isolated integration tests.

[Part 3 supervised preview](PREVIEW.md) is a separate opt-in service with a local replay. Keep the regular API off that path.

## Offline camera and wear comparison

The [Android Measurement Lab](../mobile/android/stationprobe/linkprobe/README.md#automatic-recommendation) now uses [compiled chart intervals](lab_chart.py) directly on the device. No operator transfers readings to get suggestions. The private console below is a separate optional research tool for independent reference and wear scoring. Showing a recommendation before collecting feedback can bias a wear study. Do not count such a session as blind.

For a station reading the conservative 10 mm comparison now includes the absolute difference, independent reference bound, station scale bound and 0.05 mm display allowance. This stress test may reject an observed difference under 10 mm. It does not estimate a population error. A missing reference bound leaves the decision unknown.

`Station-Auto` privately freezes the two tentative chart choices before any reference or feedback. The console hides both choices, requests any independently tried items and reports comparison counts under `blind_check` only. The ordinary size and validated-site outputs stay empty. This is an exploratory replay. A label inferred from a site estimate is never sent to a customer. Use a separate observer for wear outcomes. The operator can restart the process, so the console alone cannot enforce blinding.

For [retrospective public data](wear_history.py), download the [recorded Kaggle archive](https://www.kaggle.com/datasets/rmisra/clothing-fit-dataset-for-size-recommendation) into temporary storage. Run `python -B backend/wear_history.py tmp/fit610.zip`. The script checks the archive digest and reads in memory without extracting files. Only aggregate comparisons are printed. Run `python -B backend/test_wear_history.py` for synthetic controls. See [method and denominators](../PROJECT_MEMORY/work/2026-12-22-610-wear.md). These controls have no supplier or store authority.

For the [surveyed Android lab](../mobile/android/stationprobe/linkprobe/README.md#fixed-station-transfer-for-research), enter four fields at the private console prompt. Use `Station-Marked` or `Station-Auto`, the two displayed girths in mm, and the displayed whole-mm scale bound. This bound is an additional input to the example chart check, separate from the independent tape uncertainty. The same chart item must cover the full ±10 mm hypothetical allowance, the extra scale interval and the half-step of display rounding. Never enter a station result using the three-field legacy fixture format.

Session 64 · The same in-memory command accepts one reviewed shirt chart, one trouser chart or both together. Shirt uses body chest at the underarm. Trousers use body waist at the waistline. Include all supplied columns. With both cm and inch rows, repeat the same variant UUID, label, edition and stock for each unit. Missing neighbours or mismatched metadata invalidate the input. A disagreement across unit columns withholds that item's hypothesis. No guessing between ranges. Both hypotheses lock together before reference or wear prompts. Only the matching garment type, UUID and revision can receive wear credit.

The output separates `within_by_site`, the joint `within_budget`, `wear` (shirt) and `trouser_wear`. An absent candidate or garment is never a successful try-on. A reported 10 mm comparison is conditional on the supplied reference bound and correctly marked sites. Automatic site readings cannot establish that bound. Use synthetic and public data for software checks. Do not import the example catalogues into a store.

[field_trial.py](field_trial.py) is an isolated local console review. No API change. Run `python -B backend/test_field_trial.py` for synthetic cases. For an approved comparison, use a private interactive terminal with `python -B backend/field_trial.py`. No photos, command line measurements or identifiers. Enter mode and the two ellipse estimates in mm by hand, or leave the line blank for refusal. The prediction is held in memory before independent reference readings and an optional matching wear observation. Blank means missing. It can neither authenticate the operator nor prove blinding across restarts. Only report de-identified aggregates, never a screenshot or a raw per-person record.

An optional argument is a path to an already checked, complete, single-source body chart snapshot outside the project. Use an array of rows as in [the synthetic test](test_field_trial.py), with real variant UUID, edition revision, quantity and reviewed source ranges. The operator must first verify provenance, completeness, stock and compatibility. This tool does not approve charts or sync stock. Only marked sites can display a hypothetical choice. Unknown site, missing chart, ambiguous range or unavailable choice yields no size. Legacy auto mode supports error comparison only. Match the actual tried UUID and revision with one of fits, too_small or too_large. This comparison never supplies store advice or proof of overall accuracy.

For offline rehearsal, [score_wear](replay_public.py) compares a preassigned tuple of first-choice `LookItem` snapshots or empty slots with a list of (one-based slot, variant UUID, edition revision, verdict) tuples. Use one store, one garment category and one rules version per plan, frozen before looking at the outcomes. Use only synthetic or public examples here. A sale or a requested label cannot supply a fit verdict. Outcomes are `fits`, `too_small` or `too_large`. Omit unobserved outcomes. Only available chart matches worn in the recommended variant and revision contribute to the conditional fit fraction. When there are no such trials it is null. Keep the planned denominator and missing counts alongside that fraction. The scorer has no service route and cannot verify provenance, consent or independence.

**New Android work uses [manual fitting v2](MANUAL_V2.md).** Eight device operations enforce display permission and versioned recovery. Staff inventory and catalogue stay on v1. Legacy sharing cannot claim a v2 list. No v2 QR implementation yet.

The [OpenAPI JSON](openapi.json) is the contract for three future clients. [Verification](TEST_RESULTS.md) covers a local FastAPI app with synthetic sessions and a fresh PostgreSQL database. The app and website have no visual implementation here.

## Offline manual fitting expiry

The [worker](fashion_api/expiry.py) is a separate process. Starting the HTTP app or applying [the migrations](../database/README.md#manual-v2-retention) does not start it. The local test suite uses disposable logins. No permanent worker has been installed.

1. Apply migrations through 013 in order. Provision a dedicated NOINHERIT login with only the fv_expiry group and database connection access. A trusted administrator maps its PostgreSQL role OID to one store in `fv.expiry_assignment`. Remove this mapping before retiring or recreating the login. Use a direct connection that preserves session identity.
2. Supply a protected libpq service configuration outside the repository. Set `FV_EXPIRY_SERVICE` to the service name. Never put passwords in command arguments or logs. With the backend dependencies installed, run `python -m fashion_api.expiry` from this directory under a process supervisor. Use one process per assigned login. Stop with SIGTERM or Ctrl+C.
3. The first pass runs immediately. Normal passes wait 30 seconds after completion. A shrinking backlog gets another pass after 2 seconds. A fully busy batch waits 30 seconds. Database failures retry after 5, 10, 20, 40 and then 60 seconds. Each tick opens a fresh connection with a 5 second connect timeout, 10 second statement timeout and 1 second lock timeout. A tick closes up to 100 visits.
4. Monitor `expiry_checked` events for closed count, remaining overdue count and oldest seconds past deadline. Alert on missing ticks, consecutive `expiry_failed` events or a growing overdue age. A skipped or offline visit may remain until a later successful tick. Review service outage recovery, the per-store query plan and sustained lock contention before release.

## Owner logout from Android

Apply [migration 010](../database/migrations/010_owner_logout.sql) after 009. Send the verified staff provider bearer to `POST /v2/devices/{device_id}/owner-logout` with `store_id` in the JSON body and a UUID Idempotency-Key. The API verifies the provider token. PostgreSQL locks the linked owner and checks membership before invoking the existing branch revocation procedure. A successful response returns only `store_id`, `device_id` and `revoked`. Retry a lost response with the same key and target. Reusing the key for another device under the same branch and owner returns 409.

The app requests fresh credentials for explicit logout. The API accepts a valid staff provider proof and checks current ownership. The proof alone does not establish when the password was last entered. The administrative route using a branch staff token continues to serve staff software.

## Staff sign-in and branch selection

The [staff routes](fashion_api/staff.py) verify a signed access token from a dedicated staff issuer. The planned client sends its email and password to the [identity provider](https://supabase.com/docs/reference/dart/auth-signinwithpassword). These API routes consume only the resulting token. Keep the shopper issuer separate. No live Supabase Auth project, mobile sign-in or new store registration was configured for this local check.

1. Apply all migrations through [029](../database/migrations/029_branch_desk.sql). The ordinary directory and branch session still require an existing staff link and membership. [Optional staff setup](../staff/SETUP.md) can create both on acceptance of an authorized offer. An email address alone never creates a link. Recovery checks remain active even if the setup routes are off. See [branch desk](../staff/DESK.md) for optional overview, change and history routes and the extended contract.
2. Configure the API from trusted server settings. `FV_STAFF_ISSUER` is the exact HTTPS staff issuer ending in /auth/v1. `FV_STAFF_JWT_KID` identifies the pinned signing key. `FV_STAFF_JWT_PUBLIC_KEY` is the corresponding ES256 P-256 public key in PEM. `FV_STAFF_TOKEN_KEY` is a separate server-only hex secret generated from at least 32 random bytes. Keep it distinct from `FV_HANDOFF_KEY`. Never send a private signing key to this service. No offline test requires real credentials.
3. Send the provider bearer to `GET /v2/memberships`. A linked account gets a branches array containing store_id, name and staff_role. An empty result means there is no available branch. Unlinked accounts receive 403.
4. Send the same proof to `POST /v2/sessions/select-store` with a new UUID Idempotency-Key and only store_id in the JSON body. The service checks membership again. The response includes access_token, token_type, store_id, staff_role and expires_at. Use this opaque staff bearer for existing staff routes. Keep it away from the shared device and shopper browser.
5. For a lost response, repeat the same selection with the same proof and key. The expiry stays fixed. A changed target under that key returns 409. Credentials for an expired or revoked session cannot be recovered by replay. Acquire fresh proof and make a new selection when appropriate.

The two routes return 503 if disabled, 401 on invalid proof, 403 on denied access and 422 on invalid selection data. Keys are pinned locally. Rotation, provider sign-out and revocation propagation need explicit deployment tests. The API does no online introspection. A provider-side logout alone can leave a signed JWT usable until expiry. An issued branch session lasts at most 15 minutes and ends by the original JWT expiry. Revoke the local link for immediate denial of subsequent requests. Requests already in flight and client-side cleanup require separate checks. Never log Authorization headers, bearer responses or raw provider tokens.

## Android installation proof

Local server only. Apply [migration 008](../database/migrations/008_enrolment.sql) after 007 and [migration 009](../database/migrations/009_renewal.sql) before running API 1.5.0. The [enrolment router](fashion_api/enrolment.py) uses the dedicated staff JWT directly for both steps. The current branch owner must have a live staff link and membership at each step. Never persist an owner grant on the shared phone.

1. Generate a new installation signing key in Android Keystore. Send `POST /v2/devices/challenge` with a fresh UUID Idempotency-Key, store_id and public_key. Encode the uncompressed P-256 public key as DER SubjectPublicKeyInfo in canonical standard Base64. At most five unexpired incomplete attempts per issuer and subject can be open. The service returns challenge and expires_at. The window ends in at most two minutes or at the provider token expiry if earlier.
2. Decode the Base64 challenge into 32 bytes and sign those bytes using SHA256withECDSA. Send `POST /v2/devices/enrol` with the same JWT, UUID, store_id and public_key, adding signature as a standard Base64 DER ECDSA signature. Keep the private key local. A success returns device_id, store_id, access_token, token_type and expires_at. Discard the temporary staff credentials. Device access lasts up to 15 minutes, bounded by the token used at redemption.
3. For a lost response, retry the same attempt within its original window. A fresh valid signature for those bytes is acceptable. Recovery cannot extend the grant. A challenge retry can return an old timestamp. Never use expired challenges. A previously enrolled key stays bound, including after expiry or revocation. Replacement requires a fresh key. If delivery is uncertain, check the owner directory and revoke stale registrations before replacement.

Missing or invalid proof returns 401, denied owner access, outstanding cap or expired redemption 403, missing receipt with valid proof 404, key conflicts 409, invalid input 422 and disabled setup or transient database failure 503. No staff permission comes with a device bearer. Revoke the device explicitly to end its independent access. Each signature proves possession at the relevant exchange. [Android adapter](../mobile/README.md#device-session-adapter) tests use an injected transport. Real provider integration, hardware attestation, operational throttling and receipt retention policy remain open. This exchange uses synthetic identities and software signing keys in tests.

## Device session renewal

The [local router](fashion_api/renewal.py) and [migration 009](../database/migrations/009_renewal.sql) rotate a still-live session on the same installation. Use only a device bearer and its matching P-256 installation key. The server determines the store and device. Never send a staff token, branch, device ID or private key here.

1. Before expiration, send `POST /v2/devices/renew/challenge` with the current device bearer, a new UUID Idempotency-Key and only public_key in the enrolment format. Reusing an open attempt preserves the same challenge and expiry. At most five unexpired incomplete attempts may be outstanding per device. The window is at most two minutes and closes by the original bearer expiry.
2. Decode challenge, sign the 32 bytes with SHA256withECDSA, and send `POST /v2/devices/renew` with the same original bearer and UUID, public_key and Base64 DER signature. A 200 returns the usual DeviceGrant. Atomically replace the local token and expiry before further requests. Device identity, branch and fitting remain unchanged. Renewal must never count as shopper activity.
3. If the response is lost, retry the signed second request with the original bearer, UUID and proof within the same window. A fresh signature over identical bytes is valid. Only the immediate live successor can be recovered. Ordinary API access and new challenges with the spent bearer fail. Other competing attempts lose. Never switch to a different account or replay across stores.
4. A grant lasts at most 15 minutes. The absolute stop is the earlier of the owner JWT expiry at setup and eight hours after issuance. Repeated rotation may give the same expiry near the stop. Do not spin on renewal. A missed expiry, revocation or unresolvable credential state requires locking Home and clearing sensitive content. Presently a fresh owner setup requires a new signing key. Pre-009 sessions have no renewal authority. A long-running business-day session and automatic recovery after expiry remain open design work.

Missing bearer or bad signature gives 401, failed renewal authority or expired attempt 403, malformed input 422 and disabled issuer or transient database failure 503. On uncertain delivery retain the original attempt only until its window closes. Use bounded retries. The Flutter host handles local disposal and lockout in synthetic tests. These client behaviours have not been tested on a handset.

## Owner device access

Local v2 uses the existing server-issued staff session and resolves the branch from that session. The two operations require an active owner. Apply [migration 006](../database/migrations/006_device_access.sql) first.

* `GET /v2/devices` returns a devices array ordered by UUID. Each item contains device_id, state (active, expired, revoked), expires_at and nullable revoked_at. Active describes the registration, not network presence. No device token, shopper or fitting details are returned.
* `POST /v2/devices/{device_id}/revoke` requires the empty JSON object and a UUID Idempotency-Key. A 204 means server-side access ended. Reuse the same owner, branch, target and key for a lost response. The request contains no other fields. The first revocation time is preserved, including on fresh-key repeats. A different known target under the same key returns 409. Revoked registrations stay revoked.
* Missing or invalid session gives 401, wrong actor or role 403, unknown and other-store target 404, malformed input 422. Retry a transient 503 with the original key. Confirm status in the directory after connection loss.

The [transaction](fashion_api/access.py) rechecks queued device sessions after acquiring the same lock as revocation. Revocation closes active v1 or v2 fittings, clears display permission and cancels outstanding unsaved QR handoffs, even after Finish. Saved account history stays available. Server denial cannot erase an already displayed offline screen. Live provider integration, phone signing and client lock on revocation are separate integration work.

## Client map

Routes in this legacy map use `/v1`. Protected routes use an opaque bearer session. For a retry of an operation marked **key**, send the same random UUID in the `Idempotency-Key` header. Generate a fresh UUID for a new operation.

| Client | Method and path | Behaviour |
| --- | --- | --- |
| Store staff | POST /stock/receipts · key | Receive one variant and piece tag. Response records availability at receipt time. |
| Store staff | POST /sales · key | Sell all listed tags atomically. An optional fitting ID must belong to this store. |
| Store staff | POST /returns · key | Restock inspected pieces against their original sale ID. |
| Staff or enrolled phone | GET /catalogue | Published in-stock variants and current quantities in the authorised store. |
| Enrolled phone | POST /fittings · key | Create one active fitting for the chosen collection, category and requested garment type. |
| Enrolled phone | POST /fittings/{fitting_id}/revise | Change selection using the current revision. Discard old results. Stale revisions conflict. |
| Enrolled phone | POST /fittings/{fitting_id}/recommendations | Send revision and optional manual observations. Identical inputs return the original shortlist. Change revision before replacing inputs. |
| Enrolled phone | GET /fittings/{fitting_id}/shortlist | Only the active phone fitting can read its live results. |
| Enrolled phone | POST /fittings/{fitting_id}/finish | 204 on success and safe repeat. Close access to this fitting. |
| Enrolled phone | POST /shortlists/{shortlist_id}/handoff · key | Issue a single-use token for an eligible list. Supply an empty JSON object. Use the absolute expiry time on retries. |
| Private browser | POST /claims · key | Explicitly reserve the token within 60 seconds. Return a secure, HTTP-only cookie. The browser generates its own independent key before sending. |
| Signed-in customer | POST /claims/complete | Supply an empty JSON object, the reservation cookie and the shopper bearer session. |
| Signed-in customer | GET /me/shortlists | List the authenticated customer's saved visit IDs. |
| Signed-in customer | GET /me/shortlists/{shortlist_id} | Reopen the saved list and refresh current availability. |

The 60 seconds apply to claiming. A local 10-minute reservation lets sign-in finish later. Retries after a lost response require both the original token and the browser's private request key. Keep that key out of QR content and logs. The database deadline stays fixed. Reissuing invalidates an unused code. A reserved claim can finish after the fitting ends. Never pass the handoff token to third-party URLs. The website should remove any fragment from its address bar and claim via POST only. No photo URLs are issued.

## Manual integration example

An enrolled phone sends this selection to POST /v1/fittings with a fresh request key.

```json
{"collection":"men","category":"formal","requested_type":"shirt"}
```

Use the returned fitting ID in the recommendations path. These values are synthetic API examples.

```json
{
  "revision": 1,
  "observations": [
    {"dimension":"chest","source":"manual","amount":98,"unit":"cm"},
    {"dimension":"waist","source":"label","size_label":"32","size_system":"waist-us"}
  ]
}
```

The integration baseline accepts manual centimetres or inches and a separate waist label. It matches approved body ranges at the supported landmarks. Missing evidence returns `fit_unconfirmed` and no recommended size. A garment's printed label remains a product detail. This version pairs shirts with trousers for the first two-piece example. The provisional full-set rule covers this combination only. Other types can be returned individually. Availability is refreshed when reading a list. No personalised ranking, photo sizing or generated preview is implemented. A successful response may contain fewer than ten looks or none.

## Local verification

The [signed device loopback](../mobile/README.md#signed-device-loopback) runs the Flutter client against this API over a real local socket and a disposable database. It uses a synthetic owner and a software key. The separate manual fitting loopback starts with an existing credential.

From the project root with Python 3.10 and [the existing disposable database setup](../database/README.md), install dependencies once on a new checkout.

```powershell
python -m pip install --only-binary=:all: --target .\backend\.deps -r .\backend\requirements-test.txt
```

Run the two test suites and regenerate the contract.

```powershell
python .\backend\test_api.py
python .\database\test_database.py
python .\backend\export_contract.py
```

The API tests use HTTPX ASGI transport and a separate restricted PostgreSQL login. All nine migrations run in filename order on disposable clusters. There is no external database, email or customer data in the tests. The fixtures create opaque sessions with synthetic identities. They do not authenticate a real customer. The exported contract contains field names and error schemas only.

To run a separate local HTTP server from a Python environment with the runtime requirements installed, provision a private development database, apply [the migrations](../database/migrations/) in order, and use a restricted LOGIN with permission to assume `fv_backend`. Supply `FV_DATABASE_URL` and `FV_HANDOFF_KEY` (at least 32 random bytes encoded in hex) from server-only configuration. Run `python -m uvicorn fashion_api.main:from_environment --factory --app-dir backend --host 127.0.0.1`. Do not use the migration administrator as the application login. The staff bootstrap needs a verified provider identity and a provisioned link. Phone setup uses the owner proof above. Shoppers still need separately provisioned sessions.

## Remaining boundaries

- The production identity provider, email OTP, Android device setup and user-facing access recovery still need integration. The database session lookup uses only server-issued token digests and validates store and device state. Clients cannot assign a store or role in the payload.
- HTTP errors include `code` and `retryable`. Handle 401 as missing or expired credentials, 403 as forbidden, 404 as hidden or missing records, 409 as a conflicting operation, 422 as invalid input and 503 as temporary unavailability. Never silently turn a stock conflict into a new purchase.
- Live testing on the phone, Windows app and browser, first-scanner protection for personal photos, deletion, production media controls and operational limits still need their separate work. The initial API contains no public registration endpoint and no production photo flow.
