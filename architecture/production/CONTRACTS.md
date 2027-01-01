# Interface, state and data contracts

**7.03 and 7.04 · Session 100.** [Customer schema](../../backend/openapi-customer.json) and [runtime conditions](../../backend/CUSTOMER.md) cover account verification, explicit saving, optional session-only auto-save, history and deletion recovery. The guest, staff and customer variants are distinct. Earlier implementation notes are historical.

**7.01 and 7.02 · Session 99.** Use the [guest schema](../../backend/openapi-guest.json) and [release notes](../../backend/GUEST.md) for the working opt-in v3 subset. Browser status and visit reads require a bound cookie. Decision and polling require the issuing device. Save, account and history contracts below remain proposals.

**Local implementation, 26 December 2026.** [Capabilities, branch changes and snapshots](../../backend/STOCK_SYNC.md) have local contracts. Other v3 entries remain targets unless the corresponding export and tests show otherwise. The current client uses changes as invalidations and never maintains a second inventory.
[Master](README.md) · [34 local operations](../06-contracts.md) · [Runtime schema](../../backend/openapi.json)

## Compatibility envelope

Keep /v1 development and /v2 fitting and device semantics unchanged. Never expose development claim or fixture identities through a production gateway. Paths below are proposed suffixes for the next versioned contract (/v3). Names resolve earlier conceptual paths. Do not point an existing app at these routes. Generate request and reply schemas with error examples and actor tests before enabling a route. GET capabilities returns supported flow versions and limits, never grants access. An absent or unverifiable feature flag means off.

Every business row carries store_id and an opaque identifier. Include store_id in unique keys and parent references even when IDs are globally random. Derive scope from an active grant inside the transaction, never a submitted branch string. Personal history resolves through verified ownership, across only the subject's saved records. Use a non-owner service role, row policies, explicit actor checks and transaction-local scope reset. No inherited worker grants to API users. Use fixed search paths for privileged functions.

**Command rule.** Authenticate, validate purpose, parse strict schema, bound all lists and byte sizes, reject extra fields. For mutable business commands use a client-generated UUID idempotency key scoped to actor, store, route and resource. Bind to a canonical request digest including version. Hold the key and domain changes in one transaction. For new sensitive digest types use a keyed digest with rotation metadata. Never log bodies. Check current grants and tombstones again before replaying minimal receipts. Equal retry returns same effect, changed content conflicts. A terminal receipt cannot refresh a deadline or authorize a read. Reserve recovery and identity exchange follow [their specific proof rules](../04-website.md). Keep permanent unique business references for piece events beyond the transport retry window.

Use UTC server timestamps, monotonic durations locally, decimal unit conversions, explicit currency and integer minor units. Carry opaque trace ID. Responses that contain personal data use no-store. 401 re-authenticate, 403 deny, 404 conceal inaccessible resources, 409 state/version conflict, 410 expired where existence is already authorised, 413 excessive input, 422 unsupported evidence, 429 quota and 503 temporary failure. Return stable reason and retry instructions without internals. Only retry transient operations with the original identity, bounded jitter and a live deadline.

## Proposed minimum contracts

| Actor and command | Required fields in addition to scoped ID | Success, invariant and conflict |
|---|---|---|
| Owner POST /invitations, PATCH /memberships/{id} | role, grant version, expiry for invite | Membership version. Prevent removal of last owner, revoke stale sessions |
| Editor POST /imports and PATCH /imports/{id}/rows/{row} | file digest, length, format then evidence and expected draft revision | Isolated upload ID then revision. Reject stale edits, preserve originals |
| Publisher POST /imports/{id}/publish | approved digest, expected revision, evidence IDs | Atomic edition IDs and catalogue cursor. No change to piece count |
| Stock reader GET /changes?after=cursor | branch-bound opaque cursor, bounded limit | Consecutive commits and next cursor or reset_required. No other branch events |
| Cashier POST /sales, /returns and /inspections | unique basket tags, sale reference for returns, condition and version | Committed receipt with sequence. No partial basket. Distinct original sale required |
| Device POST /fittings/{id}/consents | purpose, grant or withdrawal, policy version, revision, expected epoch | Purpose epoch. A withdrawal denies reads immediately at commit |
| Device POST /fittings/{id}/uploads, POST /uploads/{id}/complete | capture purpose, attempt, revision, epoch, MIME, bytes, checksum | Single-object write only then verified asset ID. No readable URL or client object path |
| Device POST /fittings/{id}/handoffs | revision, display version | Opaque QR and issue expiry only. Server resolves nonempty list internally |
| Browser POST /reservations | one-use issue token and independent retry nonce | Bound cookie and comparison challenge. Losing browser gets no list |
| Device POST /reservations/{id}/decision | approve or reject, revision, challenge generation | Atomic transition only for original installation. Never trust a browser approval |
| Guest GET /guest/visit, account POST /reservations/{id}/save | bound session, save also requires verified subject and explicit scope | Revalidated details or single-owner receipt, never a second owner |
| Viewer GET /previews/{id}, GET /media/{id} | scoped live viewer grant | Pending, unavailable or authorized bytes. No device access in private mode |
| Account DELETE /me/shortlists/{id} | subject, expected version | Tombstone and receipt. GET /me/deletions/{id} returns cleanup state only |

## Transaction boundaries and indexes

| Aggregate | Keys and indexes | Atomic write |
|---|---|---|
| Identity | installation key, membership (subject, branch), session digest and expiry | Check active role and session generation, rotate credentials, record revocation |
| Import and catalogue | unique batch digest + parser profile, (variant, edition), review evidence hash | Freeze named item, chart scope, source locator, rights and asset versions before publish. Retire by revision |
| Inventory | tag unique within branch, immutable movement ID, sale line and returned sale line, branch sequence | Append movement, update piece projection, sequence, outbox and receipt together |
| Fitting | active device uniqueness, unique (visit, revision) shortlist, display version | Serialize revision, invalidate prior guest grants, fence work, preserve already saved history under its own scope |
| Preview | unique fingerprint + authorization epoch, job state + due time, lease fence, provider request ID | Commit pending work with the business trigger. Output pointer becomes visible after final checks only |
| Private visit | issue digest, one winning binding, expiry index, owner and deletion generation | Record approval, save or revoke under the same lock order. Remove from history synchronously on delete |
| Cleanup | object generation, deletion receipt, provider evidence, next retry | Idempotently revoke references before deleting bytes and recording completion |

### Inventory and Windows

S01 sign-in, S02 overview, S03 import, S04 review, S05 catalogue, S06 receive, S07 sell, S08 inspect or return, S09 reports and S10 admin. [Role matrix](../03-windows.md) applies to every command and export. Use Tauri 2 with bundled React and TypeScript, signed updates, narrow Rust commands for selected files, printing, OS-protected secrets and a minimal encrypted pending-command journal. No arbitrary shell, remote privileged HTML or SQL. Journal holds original command identity and minimum non-personal payload for unresolved sales. On branch switch, stop old requests and clear read models. Reconcile pending writes under the original grant only.

Quarantine inputs by random object ID. Allowlisted file signatures, decompression/page/pixel limits, malware scan, isolated parser without network or macros. Extract supplier text and coordinates with pdfplumber, OCR only for unreadable pages. Require reviewer evidence for conflicting units, folded image, uncertain product match, missing chart basis and publication rights. A corrected source creates a new draft. Never infer units from proximity. Refuse formula execution and escape spreadsheet export cells. Model suggestions are untrusted drafts. No automatic grants, prices, stock counts or labels from prompts.

**Stock state.** Unreceived → available → sold → returned for inspection → available or quarantined. Retired variants cannot be sold as new stock. Current v1 returns restock directly, so only submit after inspection confirms resalable condition. Introduce the inspection state behind a versioned migration before accepting damaged returns. Until cutover only one sale writer is authoritative. External POS integration requires store and external movement IDs, reconciliation and explicit cutover. Payment capture is outside scope.

1. Lock branch revision row, then affected piece rows in stable tag order. Validate all tags, current store, published edition, unsold state and sale linkage before any mutation. Roll back on any failure. No transaction spans a provider or client round trip.
2. Allocate per-branch commit sequence under that same lock. Bundle all changes at a sequence into one record. Deliver at least once. Deduplicate by branch and event ID. Consumer applies only the next contiguous bundle and advances cursor in the same transaction. Future bundle means fetch gap. Duplicate means no effect.
3. Snapshot reads use a consistent transaction with high watermark. For large catalogues page through a frozen snapshot ID. Replace local cache atomically then resume strictly above watermark. On expired cursor rebuild. Push is a wake-up hint only. Offline devices cannot finalize sales or promise availability.
4. Reconcile nightly and after interruption by comparing immutable movements with piece projection, unsold counts and receipts. Quarantine discrepancies, require owner resolution by compensating event. Reprints keep the original tag. Shortlisting never reserves stock.

### QR, recovery and privacy

Use [W01–W04 and the full transition table](../04-website.md). High-entropy issue secret in URL fragment, strip immediately, no referrer or third-party scripts. GET has no effect. Explicit reserve within 60 s. Compare challenge on both devices before approval. Bind to secure HttpOnly same-origin session, verify Origin and CSRF on writes. Lock visit then handoff then binding, test deadlines after locks. First reservation sets a non-sliding 600 s deadline. Approval and current binding are both mandatory. Account authentication never implicitly claims or saves. Rotate session after login and explicitly bind claim to the new generation.

Normal Finish preserves only previously approved temporary rights until expiry and independently saved rights. Revision or device revocation ends unsaved rights. Delete or processing withdrawal fences affected media everywhere. Reopening history refreshes availability and chart eligibility without replacing the original selection. Lost cookies do not grant recovery by URL alone. A separate checkout reference, single-use and branch-bound, can link sales with permission. Never accept a QR handoff as a piece tag.

[Baseline A.1](ADDENDUM.md) limits parser authority to producing untrusted output. Only a separate validating importer may write drafts. Private pages and media also require noindex and nofollow response headers.
