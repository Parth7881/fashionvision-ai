# Android manual fitting · local v2

## Supervised camera route · 23 December 2026

The original manual endpoint retains its manual and label contract. The separate `POST /v2/fittings/{fitting_id}/camera-recommendations` uses device authentication, the active store visit, revision, and the same rank idempotency namespace. Disabled unless the service is explicitly configured for one supervised station via `FV_TRIAL_STATION`. See the [client setup](../mobile/README.md) and [strict request contract](fashion_api/camera.py).

The request contains revision, source `two_view_v1`, the approved station profile, and two front and two side samples. Each sample has chest and waist spans in tenths of a millimetre in the reference plane. The service checks repeatability, independently corrects scale, integrates each ellipse, and uses the full interval across all four pairings. It adds an experimental 10 mm reserve, the scale bound and 0.2 mm rounding allowance. This is a conservative trial rule with no demonstrated individual coverage probability.

Only a unique reviewed chart interval with available stock can contribute a size. A missing or conflicting neighbour can suppress a style. A full set needs both pieces. The response uses `camera-chart-v1` and the same private summary, explicit display choice, stock recheck, revision and finish lifecycle. There is no manual observation insert for camera inputs. Protocol fingerprints and derived looks still use the existing ephemeral database lifecycle. Device authentication does not prove physical placement or the origin of a submitted span. Do not set the station variable for an unsupervised service.

**13 December 2026 · Synthetic development only.** Eight new device operations complement the 14 legacy routes. Use a pre-provisioned development device bearer session, PostgreSQL through [migration 005](../database/migrations/005_manual_display.sql) and the [manual router](fashion_api/manual.py). All writes require a fresh UUID `Idempotency-Key` per logical operation. Keep that exact key and body on a retry. Requests and responses must follow [OpenAPI](openapi.json).

Store inventory still uses the shared staff routes and `GET /v1/catalogue`. Start and complete each fitting within a single API version. v2 has no QR issue, claim, preview, live identity, personal photos or automatic size endpoints. Page 8 is a private placeholder in this exercise. Never substitute a v1 handoff for a private visit.

The [offline chart experiment](../PROJECT_MEMORY/work/2026-12-18-350-fit-tolerance.md) in `fittings.trial_candidates` evaluates a hypothetical error bound against complete single-market chart groups. Never connect this helper to request inputs or use it to relabel camera data as manual. Manual values keep their exact point and explicit labels keep their own sizing system.

For a dual-unit public table, [compare_columns](fashion_api/chart_review.py) evaluates two separate transcriptions of the same product and size labels. Supply a decimal amount in centimetres and an assumed total error in millimetres. A disagreement warrants source review. Agreement on one label does not prove publication rights, correct landmarks, a complete size run, a real measurement or comfort. This check is offline only and cannot grant a review. Reproduce the [India comparisons](../PROJECT_MEMORY/work/2026-12-18-423-india-charts.md) with `python -B .\backend\test_api.py PublishedChartChecks`.

## India chart rehearsal

For the [Session 44 India chart rehearsal](../PROJECT_MEMORY/work/2026-12-19-456-india-replay.md), run `python -B backend/replay_public.py` from the root. The [offline script](replay_public.py) reads fixed public examples. It has no live feed or stock writes. An excluded style has conflicting labels or disjoint unit ranges. A null selector check means no selector evidence was encoded. Each manual example uses a centimetre input and returns the metric and inch column outcomes separately. The ±10 mm sweep is a separate sensitivity test. No result authorises a catalogue change.

Rehearse the two numerical shirt charts and unverified trouser fallback with `python -B backend/test_api.py PublishedChartChecks ApiChecks.test_public_range_rehearsal_with_disposable_stock ApiChecks.test_unverified_pants_require_manual_choice`. All database identities, reviews and stock are synthetic.

## Page sequence

| Phone state | Call | What may be kept |
| --- | --- | --- |
| Home or restart | GET /v2/device/active-fitting | `active` is null or has fitting_id, revision, display_version, idle_expires_at and expires_at. It cannot restore a prior shopper's selections or confirm a right to display details. |
| Garment chosen | POST /v2/fittings | Selection returns the active identifiers and deadlines. Only one active fitting per store device across protocols. |
| Correction or changed inputs | POST /v2/fittings/{id}/revise | Send the current revision and full selection. Increment once, delete prior manual and label observations and clear display authority. A same-key retry recovers the resulting revision while current. |
| Deliberate interaction | POST /v2/fittings/{id}/activity | Send current revision only for real foreground activity. The response contains current deadlines. Duplicate keys cannot renew twice. |
| Analysis | POST /v2/fittings/{id}/recommendations | Receive ranked metadata, revision, look_count and empty_reason. No garment details. An empty result returns `no_eligible_stock`. Let the shopper change selection or Finish. |
| Display choice or Back | POST /v2/fittings/{id}/display-choice | Send expected revision, expected display_version and strict JSON boolean show_on_device. The acknowledged choice increments display_version. No choice is accepted until a nonempty list exists. |
| Shared results | GET /v2/fittings/{id}/shortlist?revision=1&display_version=1 | Use actual acknowledged counters. Requires current Yes. Response includes both counters and refreshed availability. Never download on No. |
| Finish | POST /v2/fittings/{id}/finish | Send revision. A valid close or matching retry returns 204. Clear shopper data on the phone immediately and reconcile before the next visitor. |

## Example with fixture-only stock

Start with `{"collection":"men","category":"formal","requested_type":"shirt"}`. Use the returned fitting ID in each subsequent path. A typical first ranking request is

```json
{
  "revision": 1,
  "observations": [
    {"dimension": "chest", "source": "manual", "amount": 98, "unit": "cm"},
    {"dimension": "waist", "source": "label", "size_label": "32", "size_system": "waist-us"}
  ]
}
```

A label is not a measured circumference. Skipping input is valid. Numbers from a camera are unsupported here. With the synthetic shirt and trouser available, expect a single look. The repeated request can recover the same snapshot, including after an interrupted response. A changed input needs a revised fitting. The live availability read may change after a sale.

### Chart evidence for a new ranking

The shared matcher records `manual-chart-v5` for new snapshots. Existing snapshots retain their original rule IDs. Only a chest body range at the underarm for shirts or a waist body range at the waistline for trousers can support a chart match. The chart row belongs to that store, variant and edition. Never combine ranges from different market charts to fill gaps.

Check the market and size system of all stocked peers in the group before accepting a unique measured match. A single remaining candidate cannot claim a chart match when eliminating its neighbours required crossing systems or markets. In this case return `fit_unconfirmed`, `incompatible_size_charts` and no recommended size. Overlapping possibilities remain `ambiguous_range`. Exact label requests remain separate. Equivalent cm and inch inputs use the same comparison. The API continues to compare a manual point, with no camera estimate or implied error bound.

[Migration 018](../database/migrations/018_chart_scope.sql) applies the compatibility check to original review dependencies on saved and active reads, including pre-v5 snapshots. On refresh, a chart-matched variant without sellable stock loses its recommended size and becomes unconfirmed with reason `size_unavailable`. Lost chart coverage takes precedence with `chart_no_longer_verified`. An inspected return can restore a match when all the evidence still holds. No different size is substituted automatically.

New rankings require an [offline review](../database/README.md#offline-supplier-review) bound to the exact supplier key, product attributes, chart market, size system, label and source. The catalogue digest includes the matching review UUID. Missing, changed or withdrawn evidence leaves the article available for browsing without a chart recommendation. A requested label is still a separate user choice.

Rank retries preserve the same summary. Each authorized details read checks the selected review and those that ruled out alternatives in the original stocked group. A missing dependency, changed chart, retired edition or replacement approval downgrades that item to `fit_unconfirmed` with `recommended_size=null` and reason `chart_no_longer_verified`. The historical product label remains catalogue metadata. Legacy matches that lack approval IDs are unconfirmed. Stock availability updates independently. Recalculate against changed inventory or new approvals in a new revision.

With [migration 017](../database/migrations/017_live_size_group.sql) every other currently sellable variant in the same selected group must have a current review covered by the original decision. For example, if only M was in stock at ranking and L returns later, the next details read withholds M advice until the original evidence covers the full group again or a fresh ranking evaluates it. The response reuses `chart_no_longer_verified`. This includes a newly added size whose chart may eventually rule it out. The historical label and availability stay independent. Replays, extra units of M and unrelated products do not change the old decision. The API does not push updates to an already displayed result.

An item is available only while an unsold piece belongs to the same published edition and the displayed product fields still match. A new edition under the same variant cannot supply stock to the old look. The [database predicate](../database/migrations/016_look_availability.sql) also catches size label and size system corrections within one edition. A requested label describes the original selection and may remain visible with Unavailable.

The Flutter client checks every time details open and checks again ten seconds after each successful response while the panel remains open. It hides stock status and chart matches during the check, including when other items only have a requested label or unconfirmed fit. A failed read hides results. This is polling, so a withdrawal or sale can take until the next read to appear. QR history uses the existing v1 saved route. V2 has no QR handoff.

For this pilot use explicit `cm` or `in` and a nonblank reference. Supported source values are one positive decimal or a closed pair with a hyphen or en dash. Each endpoint has up to six integer and six fractional digits. Check both converted endpoints against the stored three-decimal centimetre columns. Compare the shopper input with the exact converted source bounds before storage rounding. Keep fractions, open-ended bounds, unsupported units, missing provenance and conflicting conversions unconfirmed pending review. A nonblank reference alone cannot establish supplier approval.

Group eligible stock by brand, style, colour and garment type. Reject known mismatches. If adjacent sizes share a boundary, or a neighbouring size has no usable chart, leave the choice unconfirmed with no recommended size. One representative variant can still be displayed for browsing. An exact trouser label and sizing system can produce a requested label without a physical fit claim. Each full-set item retains its own evidence. The API rejects two observations for the same dimension without spending a rank key.

* **Private first.** Submit `{"revision":1,"display_version":0,"show_on_device":false}`. The result acknowledges version 1, with no product details. A read for version 1 returns 403.
* **Shared first.** Instead, an initial Yes with version 0 acknowledges version 1. Read with revision 1 and display_version 1. To go Back, blank the display immediately, cancel reads, discard cached results and post false with expected version 1. The server acknowledges version 2. An old Yes retry or old read receives 409. A current read without permission gets 403.
* **New fitting input.** Send the same or new selection with the current revision to revise. The new revision starts at display_version 0. Repeat ranking before asking for a new choice.

## Recovery and limits

The client must serialize choices and treat every display command as a change in local generation. A queued response applies only to the same shopper, fitting, revision, display version and visible screen. Data already returned to a phone cannot be remotely erased by an HTTP response. Prevent redisplay locally. A simultaneous pair of choices with the same expected version has one winner. If a No conflicts, keep the screen blank, retrieve the latest counters and submit No against the current version while the same fitting remains active. If continuity is uncertain, close instead. Never automatically retry a conflicting Yes with fresh counters.

An uncertain response can be retried with the same UUID. Keys are scoped to device, store and operation. Reusing one for different data conflicts. A superseded display choice cannot be restored by its old receipt. A successful rank replay preserves order and cannot grant visibility. For a stale revision or lost app state, retrieve only identifiers. Never guess a revision or communicate the previous fitting to a different shopper.

The prototype uses a two-minute idle timeout and a fifteen-minute maximum from creation. Database time is checked after the device lock on entry to each v2 transaction. Creation, revision, explicit display changes and deliberate activity set idle time. Ranking, reads and duplicate retries cannot renew it. Keep the phone's local deadline conservative and refresh the metadata when needed. A backgrounded result screen should close. The API checks expiry on demand. With [migration 011](../database/README.md#manual-v2-retention), a committed Finish, expiry or device revocation deletes the remaining manual and label rows. An offline store can also run a bounded database maintenance pass. Back and private display preserve active inputs. A rejected request rolls back changes, so a successful recovery read or the next valid v2 start commits cleanup. [Migrations 012 and 013](../database/README.md#manual-v2-retention) also retire the recommendation snapshot, item evidence and rank fingerprints on correction or closure. An old rank key cannot be used to issue a new rank. Its prior visit returns 404 after closure. A stale revision returns 409. The [optional worker](README.md#offline-manual-fitting-expiry) covers phones that never return when deployed. No physical erasure guarantee.

The protocol scope is set by the trusted router. Restrictive row policies isolate fitting and request rows across API versions. A guard on the old issue procedure's destination prevents a v2 list from entering the legacy claim flow. Display checks run inside the API transaction. Database credentials remain server-only. The legacy flow still exists for its own synthetic fixtures and must be retired before public exposure.

[Tests](test_api.py) run over HTTPX with disposable PostgreSQL. They do not exercise a real phone, background behaviour, mobile rendering or a deployed service.
