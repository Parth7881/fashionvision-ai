# Preview and stock supervision · P3 and P6

## Activate in isolation

1. Drain writes for the schema upgrade. Use a migration administrator for [038](../database/migrations/038_scheduled_checks.sql) after 001–037 on the writer. Restore matching role definitions before loading a backup. Use one writer with its own clock and fence any previous primary. Do not point the workers at a replica.
2. Create separate LOGIN NOINHERIT principals with CONNECT and only the corresponding watch membership. Each [service file](README.md#staging-contract) needs its own section, host, port, dbname, user, authentication and TLS settings. Require verify-full and mount a trusted CA for remote access. Use separate secrets outside the repository. Do not share the expiry, audit, release or API account. The stock scheduler has no general permission to run manual audits or release a hold.
3. Load the agreed application digest. Start [Compose](compose.yaml) in isolation. Both workers use the same [allowlisted module](../backend/fashion_api/scheduled.py). Use one instance of each per database. Other instances will skip overlapping work. Separate processes keep the preview schedule independent of the stock query. Each reconnect uses a 4 s connection timeout per host. On DB errors the process logs a fixed event once and retries after 2, 4, 8, 16 and then 30 seconds until restored or stopped. SIGTERM interrupts the wait. Preserve the stock worker's 330 s termination grace.
4. Verify the authenticated scrape and all five new alerts in a disposable environment. Require fresh timestamps and confirm the expected number of open grants and stores with operations. A zero count alone is insufficient. The protected scrape reports aggregate integers only. Compare the deployed preview image and origin against the release record independently. Rehearsal defaults to preview off. Do not widen traffic until alert delivery and the separate edge and recovery controls are verified.

## Schedules and alerts

The [rules](alerts.yml) evaluate every 15 s after a 15 s scrape interval. A new alert must persist for 30 s. Allow for detection, evaluation, hold and delivery latency. The 90 s preview limit measures heartbeat age, not time to a human page. The monitor itself needs separate external supervision.

| Alert | Trigger and action |
| --- | --- |
| PreviewWatchStalled | No committed sample, a future clock, a sample older than 90 s or a missing heartbeat metric on a successful scrape. Check the writer clock, credentials, locks and query plan. Preview runs at startup and every 30 s with a 15 s statement limit. A second instance skips a successful check less than 20 s old. |
| PreviewUnhealthy | At least one open grant has expired, has a conflicting API identity, or lacks expiry, reviewer, asset, branch budget, pool capacity or timely cleanup. Old unsettled charges, unverified removal, overdue visits and review p95 above 50 s also alert with preview stopped. Compare [branch status](../backend/RELEASE_TRY_ON.md) in the restricted operations process. Stop expansion and reconcile evidence. Never automatically submit a replacement render. |
| StockWatchStalled | Missing, future or more than 390 s since a committed poll, or missing signal on a successful scrape. The window permits a 5 min audit. Check DB access, schema version and transaction contention. |
| StockAuditOverdue | No successful audit, a future result or yesterday's slot still current after 00:10 UTC. Each 30 s poll inspects the UTC day. On first start or a missed day run one current snapshot immediately. Missed historical snapshots cannot be recreated. Lock wait is capped at 3 s. Only a commit advances the slot. |
| StockQuarantined | One or more actual holds, including those from a manual check. Freeze the affected store, preserve evidence and follow [stock reconciliation](../backend/STOCK_SYNC.md). The alert reflects current holds even when today's audit has finished. Never clear quarantine merely to silence the alert. |

A release stopped intentionally has no budget requirement. A disabled runtime with an outstanding open grant is a build fault. A failed scrape, unavailable database and stalled expiry retain their existing rules. Missing scheduled data does not disable checkout. Branch safety continues to depend on the existing transaction controls. An audit is a snapshot and does not establish physical counts.

## Recovery and rollback

A failed transaction rolls back its progress, including any uncommitted holds. Previously committed holds survive. Investigate repeated failures immediately. If necessary stop the affected scheduler and use the trusted operator's manual procedure. Run the manual stock audit after interrupted recovery before reopening. Manual audits do not take the scheduler lock, so pause the scheduled audit first if overlap is undesirable. [Restore](recovery.py) clears both progress rows. Rebind workers and require fresh checks after restoring. Do not reuse a saved heartbeat.

For application rollback leave the additive schema, state and all quarantines in place. Keep compatible workers and metrics available or cover both procedures manually with an independent alarm until compatibility is restored. Reverting to an older API can cause missing-series alerts. Never edit the timestamps to bypass them.

## Rehearse

Use the measurement Python environment for [worker tests](../backend/test_scheduled.py) and [recovery](test_recovery.py). Run [promtool cases](test_monitor.py) with the pinned image. Run [the isolated stage](test_stage.py) with the immutable local Linux image ID. It generates its own credentials, advances a disposable fixture to a missed slot, introduces a stock mismatch and waits for a firing quarantine alert. It publishes no ports and sends no external pages. Before real rollout, test restore, alerts, clock synchronization, database load and access in the target environment.
