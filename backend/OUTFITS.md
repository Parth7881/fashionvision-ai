# Outfit ranking · staff review and store fitting

[Staff review evidence](../PROJECT_MEMORY/work/2026-12-25-733-release-ranking.md) · [Staff contract](openapi-staff-outfits.json) · [Pilot evidence](../PROJECT_MEMORY/work/2026-12-25-710-outfits.md) · [Default schema](openapi.json) · [Opt-in schema](openapi-outfits.json) · [Flutter control](../mobile/lib/src/outfit_options.dart)

## Enable in a local store

1. Apply the ordered [database migrations](../database/migrations/) through [029](../database/migrations/029_branch_desk.sql) before running this server, even when the flag is off. No real store has been migrated here.
2. For staff publishing, enable `FV_STAFF_DESKTOP=1`, `FV_OUTFIT_RANKING=1` and `FV_OUTFIT_REVIEWS=1` together. Build the [desktop client](../staff/README.md) with `VITE_FV_OUTFIT_REVIEWS=1` and the configured issuer. A missing reviewer flag keeps both review routes absent. The provisioning example below remains available for trusted operators with an independently verified identity.
3. Start the API with `FV_OUTFIT_RANKING=1` and build the store client with `--dart-define=FV_OUTFIT_RANKING=true`. Both default to off. Existing camera calibration and preview switches remain independent. A simulated station in tests does not authorize a real camera.

```python
version = decide(connection, store_id, authenticated_reviewer_id,
                 (shirt_id, shirt_revision), (trouser_id, trouser_revision),
                 "approved", expected_version=0)
```

Use the returned version for the next decision on the **same two editions**. The first version supplied is zero. A decision applies only to a published shirt and trousers in one store, collection and category. An active owner or catalogue editor can approve, exclude or return to neutral. A repeated decision at the current version returns that version. A stale writer must reload the latest decision. History survives flag rollback. New editions require fresh decisions.

## Staff procedure

Use the current branch session. POST two exact display codes (`shirt_code`, `trousers_code`) to `/v2/outfit-pairs/inspect`. Check garment, brand, size, colour and edition. Zero matches means no eligible published pairing. Over 40 matches returns 409 pair_too_broad. Resolve ambiguous codes in the catalogue. The backend never auto-selects a size.

POST the same codes, the two exact edition references, decision and the returned version as a decimal string in `expected_version` to `/v2/outfit-pairs/publish`. Store and reviewer come from the session. Active membership and live editions are checked in the transaction. On 409 or a lost acknowledgement, inspect again before deciding. Disable the desktop control and then the reviewer routes to stop new staff changes. Existing decisions remain in force.

## Fitting protocol

Use the existing v2 visit and idempotency key. POST the original manual fields to `/v2/fittings/{fitting_id}/outfit-recommendations` or the original numeric camera fields to `/v2/fittings/{fitting_id}/camera-outfit-recommendations`. Include this additional property for an empty selection.

```json
{"preferences":{"preferred":[],"colours":[],"colour_opt_in":false}}
```

Select up to four different stocked variants by exact variant_id and revision and up to four distinct catalogue colours. Nonempty colours require explicit opt-in. Picks are local to the current fitting revision. Only a request fingerprint, policy metadata and the normal fitting records are stored. The server derives scope and pairing decisions itself. No new shopper profile, photos or inferred tastes enter ranking.

Resolve stock and fit first. Compare requested fit, companion fit, explicit item matches, approved pairing, then consented colours. Break exact ties deterministically. Exclusions apply in either direction. A full set needs both pieces. The ranker returns up to ten looks or fewer, including zero. Display requires the existing separate decision. Consent to preview remains separate.

## Failure and rollback

- Malformed or duplicate preferences fail validation. Stale, foreign or sold preferences fail with 409. Refresh stock and start a fresh selection. A changed payload cannot replace a ranked revision.
- A newer review in the same store, collection and category invalidates active reads and rank retries with 409. Revisit the selection. The phone must refresh to learn of a server change. Existing v1 saved lists containing a currently excluded pair are hidden as a whole, with 404. An unrelated approval alone does not remove historical access.
- On refresh, a sold item loses availability. The opt-in list also clears label-based size advice. Legacy records keep the original label with unavailable status. Chart evidence checks are unchanged.
- Return clients to the default build before disabling the API flag. Keep migrations through 029 and current exclusions. An enabled client against an older server gets no optional route. Never retry automatically with fewer constraints.
- Store provisioning, sustained load and held-out shopper evaluation remain open. [Local integration tests](test_outfit_service.py) cover concurrent publishing, a synthetic 2,002-edition catalogue and denied access. No live provider is required.
