# Fashion Vision AI | Product and evidence map

**Purpose**  Help a shopper discover outfits that the store can supply, review available sizes, optionally preview clothing and privately revisit a selection. The store remains responsible for inventory, inspection and checkout.

Read [current progress](PROJECT_MEMORY/PROGRESS.md) before relying on a historical result. The [architecture](architecture/production/README.md) records a target design. The [decisions](PROJECT_MEMORY/DECISIONS.md) and code show later changes. [Claude's reading guide](CLAUDE.md) explains how to follow those changes without starting work.

## A single fitting

1. The Android station establishes the store context. Capture requires consent and an eligible device. Missing or uncertain sensor evidence must keep the measurement path unavailable.
2. The backend evaluates approved chart and measurement evidence. A successful pose alone cannot authorize a size. Manual selection remains a separate path.
3. Reviewed catalogue information and the inventory ledger constrain the shortlist. Ranking can return fewer than ten looks or no result. A stock change can invalidate a previously offered garment.
4. Optional try-on uses separately approved assets and admission checks. A preview illustrates appearance. Physical fit requires independent measurements and garment trials.
5. Staff actions update the inventory ledger. A private, expiring link can let the shopper view an authorized selection. Identity, sharing, expiry and deletion follow separate rules.
6. Release and recovery checks apply across all five steps. A local pass cannot authorize a production rollout.

## Where to inspect each part

| Part | Start here | Follow the decision | Evidence or open question |
| --- | --- | --- | --- |
| P1 Android | [Store entry](mobile/lib/store_release.dart) and [client guide](mobile/README.md) | [Station](backend/STATION.md) and [registration](backend/fashion_api/registered.py) | [Station tests](backend/test_registered.py). Check the configured station before any capture. |
| P2 Measurement and fit | [Measurement](measurement/README.md) and [depth](measurement/depth.py) | [Instrument](backend/fashion_api/instrument.py), [fittings](backend/fashion_api/fittings.py) and [chart review](backend/fashion_api/chart_review.py) | [Depth tests](measurement/test_depth.py). Physical sensor compatibility, calibration and fit validation are distinct. |
| P3 Virtual try-on | [Preview](backend/PREVIEW.md) and [offline review](preview_lab/MODEL_REVIEW.md) | [Worker](backend/fashion_api/try_worker.py) and [release control](backend/fashion_api/try_release.py) | [Try-on tests](backend/test_try_on.py). Verify model rights, approved inputs and service readiness before use. |
| P4 Outfit ranking | [Outfit rules](backend/OUTFITS.md) | [Ranking](backend/fashion_api/outfit_ranking.py) and [pairings](backend/fashion_api/pairings.py) | [Service tests](backend/test_outfit_service.py). Separate rank correctness from shopper relevance. |
| P5 Staff and checkout | [Staff guide](staff/README.md), [receiving](staff/RECEIVING.md) and [counter](staff/COUNTER.md) | [Desk](backend/fashion_api/desk.py) and [receiving](backend/fashion_api/receiving.py) | [Receiving tests](backend/test_receiving.py). Verify permissions, inventory conflicts and signed desktop delivery. |
| P6 Inventory | [Stock sync](backend/STOCK_SYNC.md) and [database](database/README.md) | [Sync](backend/fashion_api/sync.py) and [migrations](database/migrations) | [Database tests](database/test_database.py). Store or POS integration requires a real authorized source. |
| P7 Customer website | [Guest](backend/GUEST.md) and [account](backend/CUSTOMER.md) | [Guest access](backend/fashion_api/guest.py) and [customer](backend/fashion_api/customer.py) | [Guest browser](backend/test_guest_browser.py) and [account tests](backend/test_customer.py). Check expiry and deletion. |
| P8 Release and recovery | [Release](release/README.md), [continuity](release/CONTINUITY.md) and [incident procedure](release/INCIDENT.md) | [Pipeline](release/pipeline.py), [approval](release/approval.py) and [custody](release/custody.py) | [Recovery exercise](release/test_pitr.py). Do not reopen or deploy on the basis of a local drill. |

## How to resume

Read [the six-group audit](PROJECT_MEMORY/work/2026-12-30-784-audit.md) and [its final local recovery check](PROJECT_MEMORY/work/2027-01-01-792-recovery.md). All six scoped software groups had local evidence at that checkpoint. The owner reported both poses detected. This does not settle depth, centimetre accuracy, recommendation accuracy, external infrastructure, or deployment.

For a hardware decision, identify the exact supported synchronized sensor and interface, review the adapter and failure cases, and only then plan an authorized station trial. For offline work, select a specific gap from the latest engineering note and reproduce it against existing fixtures. Keep live trials deferred until requested.

For a backup question use [the recovery guide](BACKUP.md). Never use the encrypted snapshot as an AI knowledge base. Source and work notes are the readable record.
