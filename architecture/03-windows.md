# 03 · Windows store software

**5.07 implementation update · 26 December 2026.** [S09](../staff/REPORTS.md) computes unit movements and linked fitting counts from recorded events in the current branch zone. The impression, physical try-on and ratings metrics below are targets without verified producers. Keep conversion unknown for incomplete attribution. Use a supervised signed package and inventory drain check for updates. No automatic restarts or unattended updater. [Evidence](../PROJECT_MEMORY/work/2026-12-26-741-reports-windows.md).

**5.06 implementation update · 26 December 2026.** [S07 and S08](../staff/COUNTER.md) use online, branch and actor scoped server recovery. Receipts record inventory movements only. Fitting attribution remains a future option. Confirm rechecks the whole basket. A partial return uses one disposition per confirmed group. Only an owner can release or write off held pieces. Native packaging, device tests and rollout remain separate.

**5.05 implementation update, 26 December.** [Online receiving](../staff/RECEIVING.md) uses a durable server intent before confirmation. The Windows DPAPI design below remains an alternative for a future offline journal. Recovery reads the authenticated actor’s open intent. No offline inventory writes. S05 supports single reviewed code and chart replacements for sourced variants. S06 uses the v2 intake route with edition checks. Legacy receipts support committed replays only when the switch is enabled. Sales recovery and damaged return handling remain with 5.06.

**Local S03 and S04 update · 26 December 2026.** [737](../PROJECT_MEMORY/work/2026-12-26-737-catalogue.md) verifies [new edition imports](../staff/IMPORTS.md) in a browser with isolated PostgreSQL. Structured files and one-item pages use staff review. The backend enforces editor publication permission. Existing SKU replacements, automatic cropping, arbitrary multi-item layouts and deployment controls are outside this implementation. The detailed target design below remains a reference for future capabilities.

**Design proposal · 13 December 2026.** This is the staff side of [one fitting](../PROJECT_MEMORY/FIRST_BUILD.md). The [ten staff pages](../ARCHITECTURE.md#7-staff-software-and-customer-website) are planned. The [5.01 staff client](../staff/README.md) covers pre-linked staff selection and sign-out in a local browser. [5.02 onboarding](../staff/SETUP.md) and [5.03 branch desk](../staff/DESK.md) run locally. Native compilation, installer, document pipeline and live identity integration remain open. The current development server covers a small part of the journey. All operations below are proposals unless marked v1.

## One branch per session

Run React and TypeScript in a packaged Tauri 2 webview. Split the client into access, imports, catalogue, stock, checkout, reporting and administration modules. One session controller owns branch context, pending requests and cache eviction. Derive API types from the [OpenAPI contract](../backend/openapi.json). Validate responses at the client boundary. Keep each endpoint, payload and method explicit. FastAPI and PostgreSQL own permissions and stock.

Use a narrow Rust bridge for credential storage, user-selected files, label printing, an interrupted-operation journal and updates. Allow only the needed [Tauri capabilities](https://v2.tauri.app/security/capabilities/) for the bundled window. Validate each command's arguments and destination. Supplier content may appear as escaped text or a server-rendered image. Keep remote content outside the privileged webview.

1. **S01 · Sign in and store setup.** After verified staff sign-in, fetch allowed stores. An invited employee redeems a store-bound invitation. A new owner creates the branch and first membership atomically under an authorised setup flow. The server verifies the selection and issues a scoped staff session. Account recovery returns to S01. No authorised membership means no access. The [staff bootstrap API](../backend/README.md#staff-sign-in-and-branch-selection) covers existing links and branch selection locally. Pre-linked staff can use the local React view. [5.02](../PROJECT_MEMORY/work/2026-12-25-734-setup.md) verifies operator-approved first ownership, in-app invitations and recovery locally. Provider delivery and native packaging are pending.
2. **S02 · Store overview.** Load permitted counts, their branch and the reporting cut-off time. Route pending reviews to S04, unreceived editions to S05 and sale exceptions to S08. A missing count stays unknown. Recheck access on resume. On a branch switch, cancel old requests, discard screen data, advance a local session generation and ignore late responses from the prior generation. [5.03](../staff/DESK.md) verifies stock, unreceived variants, unpublished drafts, sales and returns. Queue navigation depends on S04, S05 and S08.
3. **S10 · Staff, devices and settings.** Owners manage invitations, grants, device expiry, revocation, branch time zone and audit history. Protect the last active owner from accidental removal. Android can use the same staff identity at setup. The [local enrolment API](../backend/README.md#android-installation-proof) checks active owner authority and key possession, then issues a limited device session. The phone works independently of the Windows process. Revocation must invalidate server access and return the phone to locked Home on its next check. Test offline lock and cleanup separately. The [two owner operations](../backend/README.md#owner-device-access) run locally with test sessions. [5.03](../staff/DESK.md) verifies the controls on loopback. Native Windows testing and real phone checks remain open.

### Staff permissions

Default policy for each store. Apply it at the server on every operation, including file retrieval, export and retries. Hide inaccessible actions in the client. Record grants, denials and changes with actor, time, target and store. A staff session grants no access to personal shopper images or body measurements.

| Operation | Owner | Catalogue editor | Cashier |
| --- | --- | --- | --- |
| Read published stock and permitted S02 counts | Yes | Yes | Yes |
| Upload, view supplier sources, correct drafts | Yes | Yes | No |
| Publish or retire an edition | Yes | With explicit publish grant | No |
| Receive stock and reprint an existing tag | Yes | Yes | No |
| Look up sale, sell, inspect and return | Yes | No | Yes |
| Review discrepancies, manage roles and devices, see S09 | Yes | No | No |

The [existing SQL](../database/migrations/001_store_stock.sql) implements three staff roles and receipt, sale and return permissions. [029](../database/migrations/029_branch_desk.sql) adds staff grants and audit records. Enforce the editor grant in S04 before enabling edition publication. A single owner can both correct and publish. Record both actions.

## S03 → S06 · Bring an item into stock

| Page | Staff action and proposed service operation | Success and recovery |
| --- | --- | --- |
| S03 Import documents | Start import with file name, byte count and type. Stage bytes privately under the authorised store. Recompute content hash server-side. | Reopen the same store's duplicate batch. A corrected file creates a new batch linked to its predecessor. Show queued, processing, review, failed or cancelled states from the server. Resume by batch ID. |
| S04 Review and publish | Load original page or sheet evidence alongside each proposed field. Submit changes with draft revision and correction reason. Approve a specific revision. | A concurrent edit returns a conflict and reloadable field differences. An edit invalidates prior approval. Publish only the explicitly approved selection. Leave unresolved rows in review. |
| S05 Catalogue and size charts | Search all authorised editions, including zero stock. Inspect the chart and publication history. Start a correction from the current edition. | A replacement preserves piece identity for the same physical variant. A different size or colour SKU needs a distinct variant. Missing source evidence routes to S04. |
| S06 Stock and piece tags | Choose a published variant, assign a unique physical tag, receive one piece, then print the committed tag. | A failed print offers reprint of the same tag. Reconcile physical counts against a fresh server snapshot. Record discrepancies for owner review. No direct quantity edits. |

**Processing.** Validate file type, size and decompressed limits, quarantine unsafe input and run isolated parsers with time and memory bounds. Never execute macros, spreadsheet formulas or instructions embedded in documents. Apply the [OWASP file upload guidance](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html). Use CSV or openpyxl for sheets, pdfplumber for digital PDF and Tesseract for scans. An optional structured model suggestion must include source evidence or an unknown value. Workers may write draft rows only. Retry by batch, parser version and attempt, ignoring late results after cancellation or staff edits.

**Review and publication.** Preserve the supplier identifier, named garment, visible crop, colour, label, measurement basis, units, original value, normalised value and source page or cell. Hold incomplete crops, inconsistent units and unresolved product matches. Preserve unknown fit when the chart lacks a supported body range. Publish in one transaction after rechecking permission, approval and expected live edition. Lock selected variants in stable order, retire prior editions, write new revisions and advance a proposed store-wide `publication_revision`. Roll back the full selection on conflict. Publication changes no piece quantity. Reverse a correction with a new reviewed revision. The [v1 catalogue](../backend/fashion_api/main.py) lists only live in-stock items, so it cannot populate S05 on its own.

## S06 → S08 · Piece ledger and recovery

These [v1 operations](../backend/README.md#client-map) already exist locally. Use one fresh UUID in `Idempotency-Key` per logical write.

| Operation | Body | Required receipt |
| --- | --- | --- |
| S06 `POST /v1/stock/receipts` | `variant_id`, `piece_tag` | `piece_id`, receipt status and stock revision |
| S07 `POST /v1/sales` | `piece_tags`, optional `fitting_id` | `sale_id`, sold tags and stock revision |
| S08 `POST /v1/returns` | `sale_id`, `piece_tags` | `return_id`, restocked tags and stock revision |

**Receipt boundary.** The v1 receipt handler checks that the variant exists in the store. Its `available` receipt status alone cannot certify publication. For the target release, validate the expected live edition inside the transaction for a new receipt. A replay of a committed receipt must still return its prior result after an edition change. Only the refreshed catalogue determines current visibility.

**S07 · Checkout.** Resolve physical tags against the active store. Reject duplicates and submit one atomic basket within the [v1 limit of 100 tags](../backend/fashion_api/contracts.py). For optional attribution, propose a dedicated short-lived checkout reference resolved server-side to the eligible store fitting. Keep the private QR claim separate. The v1 database serialises stock changes by store. A lost race for one piece rolls back the basket. Reload conflicting tags and require a fresh confirmation for a changed basket. Payments, invoices and POS integration remain outside this scope.

**S08 · Sales and returns.** A proposed sale lookup returns eligible piece tags and return history. The v1 return restocks only pieces still assigned to that original sale. Call it only after inspection. A damaged piece must stay unavailable. Before accepting such returns, add an inspection hold state and an audited release or write-off operation. Exclude held pieces in availability queries and sale predicates. [Shopify's inventory states](https://help.shopify.com/en/manual/inventory-and-locations/fundamentals/inventory-states) distinguish stock held for quality checks. [ERPNext's ledger](https://docs.frappe.io/erpnext/immutable-ledger-in-erpnext) and [stock implementation](https://github.com/frappe/erpnext/blob/develop/erpnext/stock/stock_ledger.py) inform the use of traceable corrections.

**Interrupted write.** Before sending, persist store, actor, operation, UUID and exact request in a journal protected for the current Windows user with [DPAPI](https://learn.microsoft.com/en-us/windows/win32/api/dpapi/nf-dpapi-cryptprotectdata). Never store login tokens in it. Require the matching authenticated staff member and store to recover the request. Mark an unanswered write pending. On reconnect, query a proposed operation lookup or replay that identical v1 request with the same key after reconfirming the unresolved intent. A changed payload or different actor cannot recover the original result. Escalate unresolved cases to owner reconciliation. Remove the journal entry after definitive resolution. Block new offline writes and duplicate pending scans.

Apply the [v1 error mapping](../backend/fashion_api/access.py). On 401 require sign-in. On 403 stop and verify membership. For `409 already_exists` inspect the original tag. For `409 piece_unavailable` refresh the basket. Treat `409 request_key_reused` as a reconciliation incident. Correct a 422 before creating a new request. Handle a timeout or retryable 503 through the journal.

**Refresh by client.** After commit, on focus, reconnect or conflict, Windows refreshes only the active branch's catalogue and ledger records permitted for the staff role. Staff cannot read shopper shortlists. Mark stale stock and disable checkout until refreshed. A pending receipt remains unconfirmed until its original operation is resolved.

Android refreshes the active fitting's shortlist only after the shopper chooses Yes, while shared results are visible. The website refreshes only the approved guest visit before expiry or a saved visit owned by the signed-in shopper. Compare `stock_revision` and the proposed `publication_revision` on refresh. The existing [shortlist catalogue digest](../backend/fashion_api/fittings.py) describes ranking inputs. Revalidate changed editions before repeating size advice. Retain original requested and suggested roles. A sale of the last shirt makes it unavailable on both shopper clients on refresh. A returned piece becomes eligible only if its edition remains live.

## S09 · Reporting and release

Compute aggregates server-side by store and local calendar period using UTC event times. Count distinct fittings, displayed look impressions, explicitly observed try-ons, linked purchases, returned pieces and submitted ratings separately. Deduplicate events by ID. Report linked fittings over eligible fittings with both counts and attribution coverage. Separate unmatched purchases and missing ratings. A generated preview does not establish a physical try-on. The current ledger lacks prices, so report sale counts and units only.

Follow the [desktop review guide](../tools/design/IMPECCABLE.md) for keyboard scanning, visible pending writes and clear draft status. Test a signed [Windows installer](https://v2.tauri.app/distribute/windows-installer/) on a clean PC with and without WebView2. Verify [signed updates](https://v2.tauri.app/plugin/updater/), defer restarts during unresolved writes and retain a compatible recovery build.

**Evidence required before release.** Existing [database](../database/TEST_RESULTS.md) and [API](../backend/TEST_RESULTS.md) reports cover synthetic local cases. Next exercise two branches, revoked permissions mid-review, an unseen scanned chart, competing edits, printer failure, two simultaneous sales, restart after commit, a damaged return and both clients refreshing. Record incorrect publications, duplicate effects, stale-stock duration, p50/p95 latency and import cost per reviewed item. These desktop and device results are pending.
