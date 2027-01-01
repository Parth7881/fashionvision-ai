# Session 98 · 1.A + 6.04 + 6.05 · Request 750 · 26 December 2026

[All eight parts](../production-98.html) · [Landscape](../production-98.png) · [Board](../s6-05-board.png) · [Operations and rollout](../../backend/STOCK_SYNC.md)

## TUMHARA KAAM

No action now. No phone, live store, new data, physical setup or camera needed. When authorized later, use isolated stock and approved installed clients for the joint sale and return check in [745](2026-12-26-745-stock-sync.md). Keep sizing, fit and image quality trials separate.

## Work and selection

Reviewed [dependencies](2026-12-26-749-dependencies.md), [project decisions](../DECISIONS.md), [contracts](../../architecture/production/CONTRACTS.md), [milestones](../MILESTONES.md), [tools](../TOOL_CHOICES.md), [workflow](../AI_WORKFLOW.md), [register](../REPOSITORIES.md) and [Impeccable](../../tools/design/IMPECCABLE.md). Existing G7 stock scope. No new tool milestone, screen, service dependency or ML model. Codex wrote and reviewed changes directly. GPT-6 High recommended for the next consent and session boundary review.

- Reviewed the public [ERPNext bin implementation](https://github.com/frappe/erpnext/blob/develop/erpnext/stock/doctype/bin/bin.py) via GitHub, blob 1dc4fa794898a0f2168fc2778af09e4a69cbc0f7. Its ledger-based actual quantity check informed the independent projection comparison. Our physical pieces can be held or written off, so a simple total of sales minus returns would restore quarantined goods incorrectly. No external code imported. Offline register check verified 71 unique entries.
- [Microsoft Graph delta](https://learn.microsoft.com/en-us/graph/delta-query-overview) informed the branch checkpoint and reset. [PostgreSQL isolation](https://www.postgresql.org/docs/current/transaction-iso.html) informed the single-statement snapshot and stable SQL check. [Flutter offline-first guidance](https://docs.flutter.dev/app-architecture/design-patterns/offline-first) informed the foreground refresh. Avoid a persistent shopper cache and local inventory deltas. One repeated delivery could otherwise double-count the same movement. No private inputs sent to external services.
- [Android coordinator](../../mobile/lib/src/coordinator.dart) and [store UI](../../mobile/lib/store_screens.dart) negotiate before unlocking the menu. Optional preview, paired, outfit and camera flows require server support. A v2-only host without the feature endpoint retains manual input. Never switch a registered camera to trial depth. Server validation remains authoritative.
- [API](../../backend/fashion_api/sync.py), [staff origins](../../backend/fashion_api/staff.py), [Windows overview](../../staff/src/desk.tsx), [watcher](../../staff/src/stockWatch.ts). Corrected the missing desktop preflight route. Revisions remain decimal strings. A fresh snapshot replaces the displayed values and checkpoint as one unit. No local write replay on reconnect. Standard contract has 35 paths and desk has 60. Regenerated seven exports and two Windows type files. [Evidence](../../architecture/production/EVIDENCE.md) refreshed.
- [034](../../database/migrations/034_stock_check.sql) checks history, receipt tags, sale ownership and projection. [Scheduled command](../../database/audit_stock.sql) persists branch holds before returning an alert. The API role cannot run this cross-branch command. Checked reads withhold mismatches immediately. The separate audit command places the durable hold. Nightly scheduling and paging are deployment work.

## Verified locally

398 passing test executions across the suites and configurations below. Retries excluded. Some configurations exercise the same scenario. This count does not measure product accuracy.

| Area | Count | Evidence |
| --- | ---: | --- |
| Flutter default, depth build tests, HTTP | 175 + 8 + 2 | Analysis clean. Unsupported version, denied response, service error, legacy fallback, camera profile and stale flags covered. [Tests](../../mobile/test/fitting_test.dart) and [loopback](../../mobile/tool/test_loopback.py). |
| API, DB, counter, branch, reports | 94 + 21 + 17 + 15 + 5 | [Counter](../../backend/test_counter.py) recovered the same receipt on a new authenticated grant for the original cashier. Old session rejected. Other accounts could not resume it. Hold, release and write-off counts matched. [Branch tests](../../backend/test_branch_desk.py) used five workers, 40 receipts and 20 snapshot reads. Device catalogue matched final stock 40. A failed multi-tag sale left the checkpoint unchanged. Gap, bad cursor, replay and foreign branch checked. |
| Scheduled job | 1 | [Real psql process](../../database/test_stock_audit.py) with a restricted login. Two synthetic branches, then one corrupt revision. Exit 3 twice with one persisted hold. A separate receipt corruption test blocked new stock and kept the other branch readable. |
| Node, Chromium | 31 + 1 | [Browser flow](../../staff/test/browser.mjs) on disposable PostgreSQL and HTTP. Disconnected overview hid the quantity. Missed sale recovered to 0 and stale cursor reset to 1 after a return. Separate conflict blocked in 5390 ms, return visible in 5278 ms. Single run timings. |
| Backend packaging, architecture | 4 + 24 | Checked packaged sync module, regenerated default contract baseline and checked 35 operations and 23 page IDs. Reviewed [board](../SESSION_BOARD.html) and 8-part page at three widths with navigation 6.05 to 7.01. |

Initial test harness referenced an unavailable response header variable. Replaced the mocked response with an invalid checkpoint sent to the real local API. Removed a stray SQL alias in the first migration draft and regenerated the stale contract evidence. Reran the affected suites. Ruff, TypeScript, Vite and Flutter analysis passed.

[Unsigned Android pilot](../../mobile/build/app/outputs/bundle/release/app-release.aab) 63.5 MB, 96 assets checked. [Windows x64 rehearsal](../../tmp/staff741/target/release/staff-rehearse.json) 5.15 MiB. Application, installer and lockfile hashes matched. Preserved the [previous rehearsal](../../tmp/staff741/sync-747/staff-rehearse.json). No installation, signing, deployment, physical trials or sustained store-scale performance claim. Full reconciliation reads branch history at snapshot time, so measure representative histories before rollout. No inference or model accuracy result.

## Handoff

[Five stock groups](../SESSIONS.md) locally verified across four sessions. Next Codex task is 7.01 private QR approval, rejection, expiry and replay isolation. No physical Part 2 prerequisite for building it. Four website groups and three release groups remain from the current independent plan, with no promise of a session count. Private archive refresh cannot contain the upcoming final answer.
