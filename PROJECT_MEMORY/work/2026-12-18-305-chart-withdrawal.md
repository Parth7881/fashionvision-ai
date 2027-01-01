# 305 · Session 10 · Withdrawal during a fitting · 18 December 2026

Delivery #2 active, seven open. #1 complete for the supervised pilot. Codex (GPT-6.3 Astra) continued [Session 9](2026-12-17-304-supplier-review.md) locally. The goal was to prevent an active or saved shortlist from presenting a withdrawn chart as a confirmed size.

## Review and decision

Checked the repository register and database lookup, first build, G3 measurement setup, tool guide, reminders and [Impeccable results guidance](../../tools/design/IMPECCABLE.md). No milestone transition. The GitHub connector returned the [FIT-VTO README](https://github.com/HarryWang355/FIT-VTO) at blob fc35f776. The distinction between garment and body fields supports retaining a product label while withdrawing a body-based recommendation. No model, data or code imported. [Shopify LineItem](https://shopify.dev/docs/api/admin-graphql/latest/objects/LineItem) keeps original order values alongside a variant reference. Adapted this idea to preserve the internal ranking and refresh its displayed evidence.

Read PostgreSQL 16 on [statement snapshots](https://www.postgresql.org/docs/16/transaction-iso.html) and [definer privileges](https://www.postgresql.org/docs/16/sql-createfunction.html). The scoped device view and saved function use one query per read for confirmation and stock. The saved function keeps a restricted search path, shopper checks and explicit grants. Checked [HTTP no-store](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Cache-Control), [Flutter disposal](https://api.flutter.dev/flutter/widgets/State/dispose.html) and [timer cancellation](https://api.dart.dev/dart-async/Timer/cancel.html). A no-store response alone cannot update an open panel.

## Counterexamples and implementation

Before the change, a single synthetic withdrawal left M visible in both the device and saved reads. The new test failed on M. Looking up any current approval could restore this stale decision after reapproval. Checking only M would miss the case where a now-withdrawn L chart excluded L. Re-ranking history could change items and would need retained observations.

[Migration 015](../../database/migrations/015_chart_withdrawal.sql) and [manual-chart-v4](../../backend/fashion_api/fittings.py) bind the original review IDs, including the other sizes ruled out from the original stocked group. Missing proof, including pre-migration records, gives unconfirmed fit. The HTTP recommendation clears its size. The product label, historical decision, requested labels and independent availability remain available. Replaying rank keeps the same summary. Rerank in a new revision for updated inventory. [Database instructions](../../database/README.md#offline-supplier-review) cover coordinated installation.

[Flutter gallery](../../mobile/lib/src/store_result.dart) checks chart matches on opening Details and ten seconds after each successful response while still relevant. A pending check hides the size. [Coordinator](../../mobile/lib/src/coordinator.dart) validates item identity and rejects superseded responses. Ten seconds is a local trade-off between delay and requests. A withdrawal can remain visible until the next check. Polls do not renew idle time. An operator must still authenticate suppliers.

## Verified locally

- [API](../../backend/test_api.py) 69/69 in 98.5 s, including withdrawal, neighbour dependency, repeat ranking, changed market, missing historical proof and an identical replacement approval. Saved owner saw the downgrade after Finish. Wrong shopper received 404. The stored presentation remained identical.
- [PostgreSQL](../../database/test_database.py) 21/21 in 16.0 s. The device confirmation was visible only to the active authorized device in the correct protocol with display permission. Another phone and staff saw zero rows.
- Flutter 127/127 with analyzer clean. Checked offline, changed edition and a private choice during a pending check. [Signed loopback](../../mobile/tool/signed_ui.dart) 2/2 in 34 s with simulated timer advancement and five UI visits through HTTP and PostgreSQL. At 98 cm the fourth visit changed from M to Fit unconfirmed after withdrawal. Requested trouser label 32 remained. The fifth visit withheld M. Each finished visit left zero fixture observations. Manual phone loopback 1/1 in 15.6 s.
- Measurement 255/257 in 42.4 s. Two optional checks skipped. **475/475 executed passed (100%), 475/477 planned (99.6%).** Backend Ruff clean, 31 OpenAPI paths and unchanged export hash. Durations include local setup and carry no production latency estimate.

## Limits and next action

V1 QR reservation and saved API exercised with synthetic identities. V2 still has no live QR handoff. Browser, hosted latency, real supplier data, actual store use and human fit remain untested. No APK, deployment, paid inference or device access. Keep automatic sizing disabled. Next allow one focused session with GPT-6.3 Astra High to review the independent physical scale and endpoint requirements against existing evidence and prepare a reproducible non-human station check. Full #2 duration depends on physical repeatability and consented validation.

## TUMHARA KAAM

No phone or camera needed for this session. Give advance notice before any physical trial and obtain consent before human testing.
