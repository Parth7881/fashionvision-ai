# Stock recovery and device compatibility

## Deployment order

1. Back up the branch database. Apply [034](../database/migrations/034_stock_check.sql) after 033 using the migration administrator. Run the scheduled check once in staging before enabling clients.
2. Update every API worker with the same server secret and enable staff desktop and branch desk for staff installations. Check the real bundled origin. Old clients retain their v1 and v2 paths. Do not expose desktop capabilities to arbitrary origins.
3. Require [desk schema](openapi-desk.json) paths before upgrading Windows. A missing or unreadable snapshot is an unavailable view. Roll the Windows client back first if needed. Keep 034 and any open holds during application rollback.
4. Update Android separately. After authorized previous-visit cleanup, a device requests GET /v3/capabilities. Manual v2 requires a compatible version, 120 s idle limit and at most 10 looks. A 404 on this endpoint alone falls back to v2 manual mode. A denial locks the app. Network, malformed or conflicting responses stop the flow. The device intersects its own flags with server support. A registered station requires the depth build and still requires a current device binding, independent depth and verification. A feature flag never authorizes a measurement.

## Stock protocol

GET /v3/stock/snapshot returns the authorized overview and a branch checkpoint under one statement snapshot. The service checks the current ledger including piece state, tag membership, operation sequence and committed receipt linkage. Missing history or projection mismatch returns HTTP 503 with code stock_inconsistent. This read does not write a hold. GET /v3/stock/changes?after=...&limit=64 returns up to 100 consecutive decimal revision strings, a cursor, a more flag and the observed head. A cross-branch checkpoint, rotated key, gap or rewind returns 409 reset_required. A bearer is always required. Avoid recording query strings.

The desktop checks while visible every five seconds. Repeated signals have no inventory effect. Any change, reset, resume or periodic full refresh replaces the entire small summary and checkpoint together. No saved bearer, offline write queue or client-side stock arithmetic. On lost sign-in, reauthenticate and choose the correct branch. Recover the original cashier's pending job in Sales & returns before attempting a new operation. Check history for closed receipts. Never retry an uncertain sale with a new key. Android uses the current authorized catalogue or shortlist view. It never receives staff history.

## Scheduled check and incidents

The [scheduled stock worker](../release/SCHEDULED.md) runs the audit once per UTC day with immediate catch-up. For independent checks after interrupted recovery or when the scheduler is offline, run [audit_stock.sql](../database/audit_stock.sql) using psql -X -w -f database/audit_stock.sql with a private connection service and dedicated NOINHERIT login granted only fv_stock_audit. The job reports aggregate counts. Attach monitoring to nonzero exit and missed completion. The manual check does not update scheduler timestamps. A hold from either path appears in the same alert. External delivery must be verified separately.

A discrepancy persists a branch hold before the job exits with an error. New stock revisions are rejected, available inventory is suppressed and checked snapshots are withheld. Existing isolated branches can continue. Treat a timeout or job failure as unknown coverage. Pause affected sales, preserve original receipts and compare events, piece assignments, the last known good backup and physical counts. An authorized owner must review corrections and the operator must verify stock_matches against the current revision under a branch lock before any audited release of a hold. No automatic repair, public unlock endpoint or deletion of history. Application rollback must preserve quarantine. Existing signed-in clients still need to refresh before observing a hold.

## Local verification

Use python -B with database/test_stock_audit.py, backend/test_branch_desk.py, backend/test_counter.py, staff/test/loopback.py and mobile/tool/test_loopback.py from the project root. Loopback requires the respective client toolchains. Record timing and database plan for representative branch history before rollout. The integrity query checks the whole branch at snapshot time. The small revision check uses the branch revision index. No sustained production load target is inferred from fixture timings.
