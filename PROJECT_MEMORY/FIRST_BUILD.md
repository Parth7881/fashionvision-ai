# G1 + G2 · First fitting contract v0.1

**12 December 2026.** The [database foundation](../database/README.md) and [first HTTP contract](../backend/README.md) are verified locally. The [generated v1 specification](../backend/openapi.json) governs exact HTTP fields. A manual fitting can return a chart-supported size or uncertainty. Camera and client integration remain pending.

## Data to represent

Use PostgreSQL. Give each record a UUID. Use UTC timestamps for transactions. Derive store membership or device assignment from authenticated server state. Enforce same-store references with composite keys on store and record ID. Reject expired or revoked device sessions. Expose staff operations to the permitted role only.

| Entity | Minimum fields beyond identity | Invariant |
| --- | --- | --- |
| store, membership, device | store name, account ID and role, device installation ID and revoked time | A shared phone can read published catalogue data and manage its own active fitting. Only authorised staff publish or change stock. |
| variant | store ID, revision, style ID, brand, collection, category, type, colour, size label and system, supplier key, display code, publication state | Unique internal variant per store and revision. Preserve source keys as text. A new catalogue revision cannot create inventory. Maintain a stable variant ID across revisions. |
| measurement | store ID, variant ID, chart revision, dimension, landmark, body or garment basis, original unit, original value, normalised minimum and maximum, source reference | Validate ordered ranges and compatible landmarks. A finished shirt chest cannot serve as a body chest range without an approved allowance. |
| stock piece and event | store ID, variant ID, unique piece tag, status, event type, actor, time, transaction ID | Receive once. Sell only an available piece. Store the event and piece state atomically. A return references the sale. |
| request receipt | store ID, actor, operation, request key, payload fingerprint, result reference | Replaying the same request returns its original outcome. Reusing the key with changed input returns a conflict. |
| fitting | store ID, device ID, revision, selection, input observations with source and units, status | One active fitting per device. A new selection invalidates stale work. Finish prevents further fitting reads from the shared phone. |
| shortlist, look, look item | store ID, fitting ID, revision, chart and rule versions, display rank, variant ID, role, fit status, evidence, availability at ranking | Preserve item roles and original order. Refresh current availability separately. The same shortlist ID can later be claimed through QR. |

## First service boundary

Prefix the [existing route proposals](../ARCHITECTURE.md#6-data-ownership-apis-and-recovery) with `/v1` in this draft. A local test setup supplies two enrolled devices in different stores, a staff identity and catalogue revisions. Staff request keys are required for stock changes. Use the same request key for retries of the same operation.

| Caller and method | Required input | Success result |
| --- | --- | --- |
| Staff · POST /stock/receipts | Variant ID, piece tag, request key | Piece ID, available status, stock revision |
| Phone · POST /fittings | Collection, category, garment role, request key | Fitting ID and initial revision |
| Phone · POST /fittings/{id}/recommendations | Revision and manual observations, each with dimension, source, value and unit or label system | Shortlist ID, rule version, catalogue revision and stock revision |
| Phone · GET /fittings/{id}/shortlist | Own active fitting ID | Up to ten ordered looks with item role, code, size label, fit status, reason, current availability and preview state |
| Staff · POST /sales | Piece tags, request key, optional fitting link | Sale ID, sold pieces and updated stock revision |
| Phone · POST /fittings/{id}/finish | Current fitting revision | Closed state. Repeated finish is safe. Clear local customer data. |

Use 401 for missing or expired identity, 403 for an unauthorised operation, 404 for an inaccessible record, 409 for stale revision, conflicting retry or sold piece, and 422 for incompatible inputs. Return a stable error code and whether to retry. An empty result is a successful query. Preserve a reason such as `no_available_stock`. An uncertain fit is a valid result with `fit_unconfirmed` and missing evidence listed. Keep raw images and personal credentials out of the response.

## Known answers for the first development run

The [local API tests](../backend/TEST_RESULTS.md) cover stock, sessions, private handoff and the manual chart baseline using synthetic data. Model accuracy and client behaviour need separate validation.

| Case | Expected behaviour |
| --- | --- |
| Isolated test store A has a synthetic shirt with approved body chest bands S 90–95 cm and M 96–101 cm. Receive one M and one suitable trouser. Enter chest 98 cm. | Recommend M as requested, show the compatible trouser as suggested. These invented ranges exist only in a test fixture. |
| Request a trouser, then request Full set. | Reverse requested and suggested roles. Full set requires both pieces. |
| Sell the final M twice with the same request key. Try a separate buyer with another key. | One sale. The retry returns that sale. A competing checkout conflicts. A fresh recommendation cannot include that M. |
| Store B has an identical supplier code and more stock. | No store B piece, fitting or image appears for store A. |
| Supply only the finished garment dimensions from the sample shirt without an approved body range or allowance. | Keep fit unconfirmed. Preserve garment measurements with their source. |
| Enter trouser label 32 and separately test measured waist in inches. | Use label 32 in the applicable label system in the first run. Use the compatible body chart in the second. Manual input overrides an image estimate. |
| Finish and begin a second fitting. | Previous shopper data is inaccessible on the shared phone. The store device remains enrolled. |

## Interfaces to complete later

The Windows import workflow will replace prepared catalogue revisions. A production camera will add observation quality, lens calibration and capture revision. The renderer will attach a preview to a look ID. Single-use reservations and saved-list access were exercised in the local API. Settle wrong-scanner confirmation, live OTP and deletion before using customer photos. These areas remain open in [the tracker](PROGRESS.md).
