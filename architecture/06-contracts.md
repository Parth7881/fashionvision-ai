# 06 · Shared API, data and recovery

**Contract review · 14 December 2026.** This is the joining point for [Android](02-android.md), [staff](03-windows.md), [private web](04-website.md) and [AI](05-ai.md). v1 means the current local contract. Nine fitting, two staff identity, two enrolment, two renewal and two owner administration v2 operations now run locally. Other v2 operations, jobs and deployments remain proposed. The target extends the same domain model. Do not generate a v2 SDK from this document.

## Existing v1 reference

Exact paths, success schemas and required request UUIDs come from [OpenAPI](../backend/openapi.json). Actor checks come from [routes](../backend/fashion_api/main.py), [sharing](../backend/fashion_api/sharing.py) and [scoped transactions](../backend/fashion_api/access.py). S = staff, D = enrolled device, B = claiming browser, C = authenticated personal account. A dash in the key column means there is no Idempotency-Key header in the schema.

| Verb | Path | Actor | Input | Success | Key | Retry consequence |
| --- | --- | --- | --- | --- | --- | --- |
| GET | /v1/catalogue | S,D | – | 200 Catalogue | – | Read current published, in-stock variants |
| POST | /v1/stock/receipts | S | Receipt | 200 Received | UUID | Same tag and operation, no duplicate receipt |
| POST | /v1/sales | S | Sale | 200 Sold | UUID | Recover original sale, preserve optional fitting association |
| POST | /v1/returns | S | Return | 200 Restocked | UUID | Same inspected pieces on original sale |
| POST | /v1/fittings | D | Selection | 200 Fitting | UUID | Never reopen a finished fitting |
| POST | /v1/fittings/{fitting_id}/revise | D | Change | 200 Fitting | – | Expected revision, stale writes conflict |
| POST | /v1/fittings/{fitting_id}/recommendations | D | Analysis | 200 Ranked | – | Same inputs and revision recover original shortlist ID |
| GET | /v1/fittings/{fitting_id}/shortlist | D | – | 200 Shortlist | – | Current availability on existing order |
| POST | /v1/fittings/{fitting_id}/finish | D | Current | 204 – | – | Safe repeated close for matching revision |
| POST | /v1/shortlists/{shortlist_id}/handoff | D | Empty | 200 Handoff | UUID | Same request cannot extend deadline |
| POST | /v1/claims | B | Claim | 200 Reservation | UUID | Same browser key plus same token |
| POST | /v1/claims/complete | C+B | Empty | 200 Saved | – | Bound cookie and same verified subject within reservation |
| GET | /v1/me/shortlists | C | – | 200 History | – | Only the authenticated owner |
| GET | /v1/me/shortlists/{shortlist_id} | C | – | 200 Shortlist | – | Original presentation and refreshed availability |

All request bodies marked Empty are JSON `{}`. Actors S, D and C currently arrive as opaque bearer sessions. B completion needs the `__Host-fv-reservation` cookie in addition to C. Public knowledge of a list UUID gives no read authority. v1's uniform `Problem` has `code` and `retryable`. The generated contract cannot alone prove authorization or browser behaviour.

### Test the baseline

Use a development device session to create a fitting with `{"collection":"men","category":"formal","requested_type":"shirt"}`. Send the returned revision plus `observations` containing `{"dimension":"chest","source":"manual","amount":98,"unit":"cm"}` and `{"dimension":"waist","source":"label","size_label":"32","size_system":"waist-us"}`. The response is Ranked metadata. Read the shortlist separately.

Use the [Pydantic contract](../backend/fashion_api/contracts.py) and [rule implementation](../backend/fashion_api/fittings.py) as truth. Roles are `requested`, `suggested`, `set`. Fit states are `chart_match`, `label_match`, `fit_unconfirmed`. An unconfirmed result has null recommended size even when a product label exists. The only v1 preview state is `unavailable`. v1 may pair a shirt and trousers and groups by style and colour. It cannot rank all category combinations, personalize colour or prove physical fit.

## Local v2 manual fitting

The [manual router](../backend/fashion_api/manual.py) adds the following paths. [Android integration notes](../backend/MANUAL_V2.md) define the two version counters and retry behaviour. Device actors only. The two query parameters for the detail read are required. No v2 QR, OTP, personal media, camera estimates or live enrolment yet.

| Verb | Path | Actor | Input | Success | Key | Retry consequence |
| --- | --- | --- | --- | --- | --- | --- |
| GET | /v3/capabilities | D | – | 200 Capabilities | – | Supported fitting version and configured options only |
| GET | /v2/device/active-fitting | D | – | 200 DeviceState | – | Closure and version reconciliation only |
| POST | /v2/fittings | D | Selection | 200 Active | UUID | Same initial fitting, no reopening |
| POST | /v2/fittings/{fitting_id}/activity | D | Current | 200 Active | UUID | Same key never extends idle time twice |
| POST | /v2/fittings/{fitting_id}/revise | D | Change | 200 Active | UUID | Recover resulting revision if still current |
| POST | /v2/fittings/{fitting_id}/recommendations | D | Analysis | 200 RankSummary | UUID | Count and empty reason without look details |
| POST | /v2/fittings/{fitting_id}/camera-recommendations | D | CameraAnalysis or DepthAnalysis | 200 RankSummary | UUID | Registered mode requires exact exposure IDs. Retry with the same key and body |
| POST | /v2/fittings/{fitting_id}/display-choice | D | DisplayChoice | 200 DisplayResult | UUID | Reject a superseded decision |
| GET | /v2/fittings/{fitting_id}/shortlist | D | – | 200 Displayed | – | Current revision, display_version and Yes required |
| POST | /v2/fittings/{fitting_id}/finish | D | Current | 204 – | UUID | A repeated Finish cannot close the next visit |

## Staff identity

These four operations require a signed provider JWT from the configured staff issuer. The device setup calls below require an active branch owner. Other staff routes use the opaque branch grant. Read the [identity and revocation limits](../backend/README.md#staff-sign-in-and-branch-selection) before client integration.

| Verb | Path | Actor | Input | Success | Key | Retry consequence |
| --- | --- | --- | --- | --- | --- | --- |
| GET | /v2/memberships | S | – | 200 Directory | – | Return active branches of the pre-linked identity |
| GET | /v2/sessions/current | S | – | 200 Branch | – | Recheck the staff bearer and current role before opening a workspace |
| POST | /v2/sessions/end | S | Empty | 204 – | – | End this staff bearer only. An already invalid token returns 401 |
| POST | /v2/sessions/select-store | S | Choice | 200 Grant | UUID | Same subject, issuer, session, branch and key recover the live grant without extending it |
| POST | /v2/devices/challenge | S | KeyProof | 200 Challenge | UUID | Same owner session, branch, public key and attempt recover the same challenge and expiry |
| POST | /v2/devices/enrol | S | SignedProof | 200 DeviceGrant | UUID | Reuse the challenge UUID. Return the same live device grant within the original proof window |
| POST | /v2/devices/{device_id}/owner-logout | S | OwnerLogout | 200 LogoutReceipt | UUID | Recheck the provider identity and active owner role. Same branch, owner, device and key repeat the receipt |

See the [enrolment wire format](../backend/README.md#android-installation-proof). The device bearer grants fitting and catalogue access. Staff credentials must be cleared after setup.

## Device renewal

Both operations use the original device bearer. Only the signed redemption retry can recover the immediate live replacement after rotation. See the [renewal protocol](../backend/README.md#device-session-renewal).

| Verb | Path | Actor | Input | Success | Key | Retry consequence |
| --- | --- | --- | --- | --- | --- | --- |
| POST | /v2/devices/renew/challenge | D | RenewalKey | 200 Challenge | UUID | Preserve the original challenge window for a live request |
| POST | /v2/devices/renew | D | RenewalProof | 200 DeviceGrant | UUID | Same signed attempt and original bearer can recover one active grant within the window |

## Store device administration

Both local routes require an active owner membership in the staff session's selected store. The [access contract](../backend/README.md#owner-device-access) covers errors and pending integration.

| Verb | Path | Actor | Input | Success | Key | Retry consequence |
| --- | --- | --- | --- | --- | --- | --- |
| GET | /v2/devices | S | – | 200 DeviceDirectory | – | Owner only, current branch and status |
| POST | /v2/devices/{device_id}/revoke | S | Empty | 204 – | UUID | Owner only, same device replay preserves first revocation time |

## Proposed v2 changes

The nine fitting, two staff identity, two enrolment, two renewal and two owner administration operations above run locally. This section describes the target across all actors, including capabilities beyond those operations.

Only start exposing new operations after documenting their exact schemas, scopes, failure codes and test examples in versioned OpenAPI. Preserve corresponding v1 route shapes under `/v2` where semantics permit. Paths in this table are relative to `/v2`. Commands use an independent request UUID and a payload digest. Use the current resource revision on edits. Do not add personal data to keys.

| Boundary | Operations and smallest request | Result and rule |
| --- | --- | --- |
| Login and branch | `POST /auth/challenges`, `POST /auth/verify`, `GET /memberships`, `POST /stores`, `POST /sessions/select-store`, `POST /sessions/revoke` | Separate staff and personal purposes. Authenticated, authorized first setup creates the store and initial owner once. Server checks membership on branch selection and subsequent operations. Never auto-create a store on routine sign-in. |
| Administration | `POST /invitations`, `POST /invitations/accept`, `PATCH /memberships/{id}` | Check owner grants. Add owner-assisted recovery at the absolute deadline. Invalidate old sessions on replacement. Prevent last-owner removal. |
| Staff documents | `POST /imports`, `GET /imports/{id}`, `PATCH /imports/{id}/rows/{row}`, `POST /imports/{id}/approve`, `POST /imports/{id}/publish` | Batch, digest, parser version, evidence pointers, draft revision, selected rows and approval. Recheck publish grant and revision inside commit. Advance publication_revision. Stock unchanged. |
| Edition and physical stock | `GET /editions`, `GET /pieces/{tag}`, `GET /sales/{id}`, receipt, sale and return routes, `POST /inspections` | S05 includes zero-stock variants. Validate active edition on receipt. A damaged piece remains unavailable in a separate hold state. Preserve a sale's actual tags and optional consented attribution. Cashier operations can use opaque tag lookup by POST instead where access logs cannot redact paths. |
| Browse and fitting | Catalogue, create, revise, recommendations, read shortlist, finish, `GET /device/active-fitting`, `POST /fittings/{id}/display-choice` | Add style filter, publication counter, measurement evidence, consent versions and retryable revise. Active lookup returns identifiers and status only. Ranked adds `look_count` and nullable `empty_reason`. Require an affirmative current display choice before device detail or image reads. Revoke that permission on Back or No. |
| Preview | `POST /fittings/{id}/uploads`, `POST /uploads/{id}/complete`, `POST /shortlists/{id}/previews`, `GET /previews/{id}`, `GET /media/{id}` | Bind purpose, fitting revision, capture attempt, declared bytes, digest and allowed input kind. Return short-lived upload capability. Revalidate the object and consent before queueing. API selects the ranked looks server-side. The private path relies on server-side scheduling after ranking and consent. The optional preview command is only for an authorized viewer retry. No device preview calls or job handles on Page 8. Resolve status and mediated assets only on authorized detail reads. |
| In-person handoff | Issue, reserve, `GET /fittings/{id}/handoff`, `GET /claims/current`, `POST /handoffs/{id}/approve` or `/reject`, complete, approved guest reads | Issue returns handoff ID and deadline. Reserve returns reservation ID, challenge and deadline. Status is scoped to the originating device or bound browser. Decision includes reservation ID and revision. Guest detail and media reads resolve the approved unexpired binding on every request. Completion verifies account, browser session generation and one-time or standing save consent. Enforce [transition rules](04-website.md) in every writer. |
| Account | History, auto-save preference, owner-only annotations, saved visit, `DELETE /me/shortlists/{id}`, `GET /me/deletions/{id}` | Authorize by subject, including on retries. Revoke first, return a receipt and processing state. Status reveals no content. Disable media and history as soon as revocation commits. |
| Reporting | `POST /feedback`, `POST /events`, `GET /reports`, `POST /me/shortlists/{id}/checkout-reference` | Enforce actor permissions, whitelist event kinds and deduplicate IDs. Optional one-use checkout reference links a sale to eligible visit items in the same branch. Separate from authentication and private sharing. |

**Failure contract.** Reject unsupported units, extra keys and contradictory labels before changing state. 401 → renew once or lock. 403 → drop inaccessible branch content. 404 → generic unavailable resource. 409 → reconcile revisions or recover the original operation, never substitute an item. 422 → correct input. Proposed 429 → respect the wait. For timeout, 503 or uncertain commit, reconcile or retry only when semantics are safe with the original key. Never automatically replay a destructive operation under a new store, actor or key. Limit automatic retries with backoff and jitter, then expose pending status.

## Session and media ownership

**Proposed shared-phone timeout.** Expire the fitting after 2 minutes without a deliberate shopper action or 15 minutes from creation, whichever comes first. Use server deadlines checked on each operation and a cleanup task. Warn locally before expiry. Automatic polling, waits or background activity cannot renew the lease. Treat expiry as normal Finish. A lost connection must still blank sensitive content locally. Leaving the shared device unattended between intentional actions remains a risk. Test this interaction in the store before rollout. Count only explicit foreground actions such as Start, a confirmed selection or a request to continue. A proposed `POST /v2/fittings/{id}/activity` can acknowledge a deliberate local action when no other command is sent. Return the effective deadlines with fitting and activity responses. Fail closed if offline at the last acknowledged deadline. Revalidate fitting liveness on reserve and approval. A separate approved browser grant has its own fixed expiry.

An explicit Back from 7/8 hides the view immediately, revokes display authority and cancels outstanding challenge presentation before another choice. Reconcile approval state with the server. Explicitly reject any unsaved handoff being abandoned while the fitting is active. Do not silently issue a second one. Backgrounding a results page or losing shopper continuity forces closure before reuse. Server-side device revocation and privacy withdrawal also revoke unsaved approval. An already saved grant belongs to the account.

| Event | Authority to compute and retain | Authority to display |
| --- | --- | --- |
| Consent to preview, active fitting | Server queues by shortlist, resolves authorized input versions and owns look IDs. One consented front image is the first candidate. | None until Yes. A device changing to No loses detail access. |
| Approval, before account save | Bind the pending purpose to the exact reservation. Keep the work private. | No browser access to personal content. |
| Finish without an approved or saved grant | Fence and cancel jobs, discard transient media and remove inputs. | No device or browser access. |
| Finish after approval, save still pending | Only previously consented work tied to that approved reservation may finish within its deadline. Bind pending output to that reservation. | No device display. Approved guest reads remain scoped to the original deadline. Durable reads require account save. |
| Successful save | Atomically grant chosen previews to that account. Rebind authorized pending work to that grant without submitting twice. Fence excluded jobs. | Account may read chosen assets. If still active, the device uses its own independent display grant. |
| Expired reservation or changed revision | Cancel unsaved work for the expired or old authorization. A separate active consent may start a new authorized request. Preserve previous saved grants. | Revalidate each remaining grant on every read. |
| Delete visit or withdraw image consent | Tombstone affected assets, bump the epoch, fence all derived results and remove orphan bytes. Suppress any related device copy as well. | Subsequent reads fail. Reconnect and in-flight callbacks must recheck authorization. |

## Transactions and consistency

1. **Resolve authority.** Verify identity and installation, load current membership, set transaction-local identity, enforce store row policies and explicit grants. Runtime roles never own migrations. A session specifies one actor kind. Personal reads join the verified subject to a saved visit, then resolve its store internally.
2. **Accept a command once.** Store a receipt keyed by store, actor, operation and request UUID or the corresponding private scope. Compare the canonical payload including optional associations. A repeated key with changed inputs conflicts. A retry still needs current authorization. Avoid persisting secrets in the receipt. Compare [Stripe's retry semantics](https://docs.stripe.com/api/idempotent_requests).
3. **Protect the last piece.** Use the current [store-scoped stock transaction](../database/migrations/001_store_stock.sql). Keep transactions short. Lock rows in a consistent order and reject stale conditional writes. Record piece changes, immutable stock events, resulting revision and receipt atomically. Competing sales cannot both win. [Shopify documents why comparing expected state matters](https://shopify.dev/docs/api/admin-graphql/latest/mutations/inventorySetQuantities).
4. **Reconcile independently.** Publish catalogue edits in one transaction and keep stock history intact. Read all candidate variants, approved charts, stock and version metadata from one consistent snapshot. Tie one result to one fitting revision. On reconnect refresh live stock, preserving displayed ranks. Missing confirmation means unknown availability.
5. **Design for missed responses.** Use a minimal operation journal for unresolved staff writes, scoped to branch and actor. Reconcile with the original command identity before permitting another submission. The shared phone may retain a closure ID to reconcile Finish, never a prior shopper's body inputs, pictures or claim secrets.

## Asynchronous work and privacy

Start with one PostgreSQL job table as a transactional outbox. In the business transaction, enqueue the job with its authorized input references. Workers claim short leases using [PostgreSQL row locking](https://www.postgresql.org/docs/current/sql-select.html#SQL-FOR-UPDATE-SHARE). Skip locked rows only for job selection. Never use this queue shortcut to decide whether stock exists. Follow [AWS outbox guidance](https://docs.aws.amazon.com/prescriptive-guidance/latest/cloud-design-patterns/transactional-outbox.html) for duplicate delivery and commit boundaries.

* **Job lifecycle** runs from queued to leased, then ready, retry-wait, failed or cancelled. Lease expiry increments a fencing counter. A late attempt cannot commit against a newer lease. Do not hold a SQL transaction during upload, parsing or rendering. Pass provider idempotency where supported. Reconcile unknown remote job IDs or quarantine an indeterminate outcome instead of submitting a duplicate paid request.
* **Authorization epoch** is part of the job key alongside tenant, authorized purpose, attempt inputs, asset and model versions. Check epoch, tombstone, consent, fitting or valid grant, lease and current revision before reading, submitting, accepting and serving results. Deletion increments the epoch and prevents creating new jobs against that deleted grant. Include the epoch in keys to separate a later authorized job. Job identity alone cannot authorize recreation. A browser save may rebind existing jobs to the account in the same transaction as the grant without changing the approved inputs. Finish drops device permissions independently. Store only one provider submission reference per accepted attempt.
* **Race cleanup.** Write results only to private staging. Lock and revalidate before publishing the pointer in SQL. If revocation won, discard the object and enqueue cleanup. If publication won, deletion still cuts access immediately. Sweep unreferenced objects and provider requests. Expired staging never becomes public. Never promise an external provider has erased a copy until it acknowledges cleanup.
* **Lifetimes.** Process guidance frames in memory. Minimize uploads to the views necessary for the approved purpose. Delete raw inputs after work or abandonment. Prototype maximum for consented retry storage is 24 hours, with no retry beyond it. Finish stops device reads and cancels unneeded work. A still-valid approved reservation may retain only authorized pending outputs until completion or expiry. Carry forward only explicitly saved assets. Never copy body profiles into private history by default.
* **Recovery.** Record deletion receipts separately from content, replay revocations before reopening restored services, invalidate restored sessions and verify inputs against the current ledger. Store legal, backup and retention choices require review before live use. Deny new photo processing if consent or cleanup cannot be established.
