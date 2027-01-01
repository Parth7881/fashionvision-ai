# G1 · Local PostgreSQL foundation

[Migration 038](migrations/038_scheduled_checks.sql) adds preview and stock workers. Apply as migration admin. Provision the two new role memberships and run the [scheduler checks](../release/SCHEDULED.md). Preserve stock quarantine during upgrades.

[Migration 037](migrations/037_operations.sql) adds aggregate expiry health. Apply before the matching API and worker. Rebind expiry assignments after isolated recovery. [Backup limitations and restore drill](../release/README.md).

[034](migrations/034_stock_check.sql) adds stock checks and branch holds. Run the [audit command](audit_stock.sql) with a separate restricted login. Read the [deployment and recovery sequence](../backend/STOCK_SYNC.md) before enabling clients.

[033](migrations/033_owner_report.sql) adds a store-period index and an owner-only aggregate function. [Upgrade preflight](../staff/tools/check-drain.sql) requires a maintenance connection and previously paused writes. [Guide](../staff/REPORTS.md). The test harness now preserves the disposable cluster on uncertain shutdown. Never delete a failed cluster while a postmaster may still own it.

[032](migrations/032_checkout.sql) adds authenticated transaction recovery, inventory inspection history and hold, release and write-off operations after 031. Preserve inspection guards during [rollback](../staff/COUNTER.md).

[031](migrations/031_receiving.sql) follows 030 for the [receiving workflow](../staff/RECEIVING.md). It adds branch and actor scoped receipt recovery, count records and reviewed corrections to sourced editions.

[030](migrations/030_catalogue_import.sql) adds optional [private supplier imports](../staff/IMPORTS.md), approval and new edition publication after 029. No automatic stock receipt.

Current staff setup requires the entire ordered sequence through [029](migrations/029_branch_desk.sql). See [staff provisioning](../staff/SETUP.md) for the separate operator role, recovery boundary and acceptance checks. The historical migration table below is partial. See [the branch desk](../staff/DESK.md) for 029 upgrade and rollback. The Windows test harness uses pinned tzdata to populate the bundled server's missing timezone directory. An external PostgreSQL installation must supply its own timezone data.

**Scope** — The first two migrations established [the G1 database checks](TEST_RESULTS.md). Later migrations support the [API tests](../backend/TEST_RESULTS.md). Only synthetic fixtures and temporary credentials were used. The temporary database is removed after each run. Keep the SQL files, which recreate the structure.

## What the migrations cover

| File | Responsibilities |
| --- | --- |
| [001_store_stock.sql](migrations/001_store_stock.sql) | Roles, store, membership, device, stable product identity, versioned catalogue, physical stock, sale and inspected return ledger |
| [002_fitting.sql](migrations/002_fitting.sql) | Source chart values, one active fitting per device, labelled or measured observations, ordered looks, garment roles and access after Finish |
| [003_api_sessions.sql](migrations/003_api_sessions.sql) | Server session digests, original fitting requests, snapshots and sale links |
| [004_handoff.sql](migrations/004_handoff.sql) | One-time claims, reservation expiry, saved account access and refreshed availability |
| [005_manual_display.sql](migrations/005_manual_display.sql) | Separate v1 and v2 fitting visibility, revoke display on revision or Finish, block legacy handoffs for v2 lists and store minimal command receipts |
| [006_device_access.sql](migrations/006_device_access.sql) | Store owner device directory, atomic revocation, fitting closure and unsaved handoff cancellation |
| [007_staff_access.sql](migrations/007_staff_access.sql) | Staff identity binding, active branch directory, scoped grant receipts and revocation |
| [008_enrolment.sql](migrations/008_enrolment.sql) | Installation key fingerprints, bound attempts, active owner checks and device grant receipts |
| [009_renewal.sql](migrations/009_renewal.sql) | Fixed installation deadline, renewal receipts, atomic bearer replacement and limited retry recovery |
| [010_owner_logout.sql](migrations/010_owner_logout.sql) | Resolve a verified provider subject to the current branch owner and revoke the requested device within the same transaction |
| [011_manual_input_cleanup.sql](migrations/011_manual_input_cleanup.sql) | Remove superseded and closed v2 manual measurements and labels. Provide one bounded expiry batch for a store with offline phones |
| [012_retire_manual_results.sql](migrations/012_retire_manual_results.sql) | Remove v2 recommendation snapshots, looks and item evidence. Clear retired rank fingerprints while keeping keys spent |
| [013_expiry_worker.sql](migrations/013_expiry_worker.sql) | Restrict the offline worker to a single assigned store and return aggregate backlog counters |
| [014_chart_review.sql](migrations/014_chart_review.sql) | Separate the chart market from the size system. Restrict new chart matches to a reviewed edition and its exact source evidence. |
| [015_chart_withdrawal.sql](migrations/015_chart_withdrawal.sql) | Record the original chart reviews and recheck them on active and saved reads. |
| [016_look_availability.sql](migrations/016_look_availability.sql) | Match stock to the product edition and size displayed in each look. Keep saved history scoped to its owner. |
| [017_live_size_group.sql](migrations/017_live_size_group.sql) | Withhold old chart advice when another size enters stock outside the original comparison. |
| [018_chart_scope.sql](migrations/018_chart_scope.sql) | Check that every original review belongs to the chosen size market and system, including older saved results. |

### Offline supplier review

1. Stage a versioned edition, supplier-qualified variant key and body chart. The nullable `size_market` is the supplier's chart identifier for the market, 2–16 uppercase ASCII letters, digits, underscores or hyphens starting with a letter. It is distinct from the shopper's location and the sizing system. Missing market and existing unreviewed records cannot produce chart matches. There is no automatic backfill.
2. In trusted offline provisioning, independently authenticate an active store owner or catalogue editor. Compare the supplier document with the product. Supply a separate transcription to [approve](../backend/fashion_api/chart_review.py) with the store, variant, revision and reviewer UUID. Use the exact keys in [the synthetic example](../backend/test_api.py) under SHIRT_CHART, including a version-specific source reference. Never populate this evidence from the candidate view. The helper checks membership, equality and numeric consistency while locking the source rows. Provisioning operators must verify the document's authenticity and market meaning. A privileged database administrator is inside the trust boundary.
3. Draft reviews stay hidden until publication. A changed supplier key, product identity, market, relevant body chart or normalized bounds stops matching. Restoring the exact previous content matches an unrevoked review again. To permanently withdraw approval call `revoke` with the precise review UUID and reviewer. Retain the history, then approve a replacement explicitly. The runtime has no write grants or public review route. Staff departure does not revoke historical decisions.
4. The restricted owner view checks store and active access explicitly. The ranking service records the selected review first in `look_item.chart_reviews`, then the other stocked reviews that excluded neighbouring sizes. Device confirmations require the active fitting, device, protocol, current revision and v2 display permission. The saved query derives access from the shopper's saved handoff. Both use the same private confirmation view. The API [rechecks the result](../backend/MANUAL_V2.md#chart-evidence-for-a-new-ranking) without rewriting its history. Legacy chart matches without review IDs become unconfirmed.
5. Apply 015 with the matching backend in a coordinated upgrade. The SQL return type of `saved_list` changes and the HTTP schema stays the same. Older application processes cannot enforce this withdrawal rule. Production still needs a restricted authenticated operator workflow and load testing.
6. Apply 016 after 015 and before starting the updated API. The device query and saved function use the same invoker-only predicate on the snapshot. A sale or return changes availability for the same published edition. A replacement edition needs a fresh ranking even if the supplier retained the variant ID. A correction to the displayed size label, system, brand, garment type, colour or display code also withholds availability. The historical label remains the original shopper choice. The predicate never reads stock or grants access itself. It compares its arguments only. The saved function retains its ownership check and privileges.
7. Apply [017](migrations/017_live_size_group.sql) after 016. Device and saved reads keep their access checks. The private confirmation view additionally checks every currently stocked alternative in the selected store, collection, category, garment type, brand, style and colour. A returned piece or a new size lacking original review coverage suppresses the historical chart recommendation on refresh. A fresh rank can evaluate the new group. Selling the last uncovered peer restores eligibility if the original reviews are all still valid. Check the query plan on representative inventory before rollout.
8. Apply [018](migrations/018_chart_scope.sql) after 017 with the v5 matcher. It replaces the same private view and keeps the original permissions. If an old decision depended on a different size market or size system, a fresh ranking is required. No new customer data or columns are needed.

A variant belongs to one store. Its supplier key is a stable, supplier-qualified internal key. Each edition records one version of its product data. A physical piece keeps its identity through catalogue changes. The availability view counts unsold pieces of the live edition at query time. A shortlist records the edition used when the recommendation was made. A sale changes present availability while retaining that historical choice.

The test runner seeds fixtures through an isolated migration administrator. Actual requests run after switching to `fv_backend`, a restricted role. Only a trusted backend may supply the verified store, actor ID and actor type as transaction-local context. No SQL connection or settings are exposed to clients. Do not use the database owner for runtime requests. A new future service must validate the incoming session before setting any context. The SQL role itself cannot determine whether a supplied identity is authentic.

## Reproduce on this Windows project

Python 3.10 x64 and test-only dependencies are available locally. From the project root run

```powershell
python .\database\test_database.py
```

For a fresh setup install test wheels into the ignored local folder once.

```powershell
python -m pip install --only-binary=:all: --target .\database\.test-deps -r .\database\requirements-test.txt
```

The runner uses a throwaway PostgreSQL cluster, a random loopback port, a new random password and empty data directory. For a different PostgreSQL test installation set `FV_PG_BIN` to its bin directory first. A migration administrator creates two cluster roles and a private schema. Target an empty isolated cluster. Each migration owns its transaction and applies once in numeric order. Failed migrations roll back. For repeat local runs the runner creates a fresh cluster. These scripts do not perform an in-place production upgrade.

## Rules for the next implementation

- In one transaction per request, use `SET LOCAL ROLE fv_backend` with a suitably restricted login and bind `fv.store_id`, `fv.actor_id` and `fv.kind` using parameterised `set_config(..., true)`. See [session and transaction examples](test_database.py). The settings expire on transaction end. Staff and device permissions are distinct.
- `fv.apply_stock(request_key, action, tags, received_variant, original_sale)` returns a UUID. Look up its stock revision from `fv.stock_operation` and affected pieces in `fv.stock_event`. The operation stores a canonical payload for comparison. One store row is locked for a short transaction. Avoid network calls inside it. Reuse the key on retry. A changed payload with the same key is a conflict. A return here means an inspected, restockable piece referencing its last sale.
- `fv.revise_fitting` invalidates old observations and looks for device reads. `fv.finish_fitting` closes the active session. Migration 011 removes old v2 manual and label observations on revision and all remaining ones on closure, including revocation. The app must also clear local caches. Legacy claimed snapshots follow the separate G2 contract.
- Keep size label, manually measured value and estimated value separate. A SQL constraint can validate units and chart ranges. Size selection, outfit ranking, camera accuracy and image quality require their own work.
- Later features need additional migrations for reviewed imports, media jobs, consent and retention. Health checks and backup procedures belong to deployment. The embedded test build is for local testing only.

## Manual v2 retention

The triggers run in the existing transaction. Back and private display leave the active inputs intact. A rollback preserves them. On v2 revision or closure, remove corresponding manual inputs, labels, shortlist JSON and digest, normalized outfits and garment evidence. Each retired rank command retains its unique key and routing metadata with a null fingerprint. A restrictive insert policy requires fresh receipts to carry a fingerprint. Legacy saved lists remain separate.

No historical backfill runs on installation. Earlier closed records, selection metadata, remaining non-rank receipts, photo observations, database files, WAL and backups need separate retention review. Treat active input hashes as sensitive since small measurement ranges make values guessable.

The local [database tests](test_database.py) call `fv.expire_manual_fittings(store_uuid)` as `fv_owner` in a short transaction. This maintenance function locks up to 100 expired v2 rows in a single store, skipping locked rows, and attempts the same device lock as the API without waiting. It closes eligible visits after two minutes idle or fifteen minutes total. The integer result counts closures. A zero can mean visits were busy. Retry on later ticks even after zero. Commit each batch separately to release locks. The application role has no execute permission or direct delete grant.

The [worker](../backend/README.md#offline-manual-fitting-expiry) can execute only the no-argument wrapper via its group role. No scheduled job is installed. Before persistent use, provision restricted execution, monitor the oldest expired visit, backlog and errors, test outages and prevent starvation under sustained contention. Never give the runtime owner credentials. Without a scheduled pass or a successful request, inactive rows can remain indefinitely.
