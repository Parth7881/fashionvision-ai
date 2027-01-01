# 303 · Session 8 · Manual size chart evidence · 17 December 2026

Part 2 of 8 active. Seven streams open. Part 1 complete at supervised scope. [Session 7](2026-12-17-302-scale-benchmark.md) left physical scale unsupported. Codex wrote and verified this local change. No live data or device access.

## Review and selection

Read the repository register, G3 setup, milestone and tool notes, [fit rules](../../architecture/05-ai.md), [catalogue decisions](../../catalog/design-decisions.yaml) and [Impeccable results guidance](../../tools/design/IMPECCABLE.md). Existing gap. Via GitHub inspected [FIT-VTO](https://github.com/HarryWang355/FIT-VTO) README blob fc35f776. Keep body and garment dimensions separate. No model, code or dataset imported. [NIST conversion table](https://www.nist.gov/system/files/documents/2025/12/23/2026_HB130-IV_A_UPLR-20251215.pdf#page=42) supports exact 2.54 cm per inch.

Checked the official regular chest charts for [Nike US](https://www.nike.com/size-fit/mens_tops_alpha), [Nike Asian sizing](https://www.nike.com/gb/size-fit/mens-tops-asian-alpha) and [adidas US](https://www.adidas.com/us/help/size_charts/men-shirts_tops). Selected a few rows for isolated offline rule checks, using the Nike inch and adidas centimetre columns. Never average or join market tables. Input 39 inches and 99.06 cm both yielded M, L and M respectively. At 39.5 inches the adidas cm example fell in a gap. We decline to infer a preference at shared boundaries or interpolate into a gap. These are chest interval comparisons for regular sizes only. Neither a retail item nor a customer profile was created from the charts. No scraping, new repository, supplier approval or fit validation.

## Implementation and evidence

Before the fix, six invalid source subcases still recommended M. The seventh failure confirmed M when another stocked label had no chart. Brand separation and shared endpoints already behaved correctly. [Matcher](../../backend/fashion_api/fittings.py) now verifies source range and normalized columns, compares exact decimals and withholds a recommendation when another eligible size remains plausible. The prior approach of testing only stored centimetres could change a boundary after rounding. [Supported format and scope](../../backend/MANUAL_V2.md#chart-evidence-for-a-new-ranking). Explicit labels keep separate semantics.

- [API tests](../../backend/test_api.py) passed 61/61 in 115.0 seconds, including one sweep of 1,200 comparisons against an independent integer oracle. A separate published-chart test passed its 30 cases across three tables, five values and two input units. Verified conflicting observations leave no input, rank or spent key. Verified overlaps, sold-out labels, boundaries, missing records and different brands.
- [Signed screens](../../mobile/tool/signed_ui.dart) and [disposable fixture](../../mobile/tool/signed_fixture.py) checked three visits. A 101 cm chest fell on two synthetic ranges. The screen withheld the shirt recommendation and kept the explicit trouser label. No stale read or retained measurement after Finish. Signed loopbacks 2/2 in 36 s, separate phone loopback 1/1 in 18.1 s. Flutter 124/124 and analyzer clean. PostgreSQL 19/19 in 18.9 s.
- Measurement 255/257 planned in 51.1 s. Two opt-in MediaPipe tests skipped. Total 463/463 executed passed (100%), 463/465 planned (99.6%). Do not count internal examples as independent suite tests. Ruff and formatting clean for changed backend Python. Regenerated OpenAPI hash unchanged, 31 paths. Local timings cover tests and setup. No production latency claim or paid inference.

## Limits and next action

A syntactically consistent source reference does not verify a supplier. This pilot checks one body dimension per garment. Cut, rise, stretch, intended ease, multiple required dimensions, real inventory and human outcomes remain unverified. The new rule version applies to new snapshots. Existing snapshots retain their original decisions. No APK, deployment, camera, real measurements or changes to stock. Automatic sizing stays off.

Next use GPT-6 High for one focused session on supplier chart review before publication, including edition and market identity, missing metadata, wrong landmarks and unsupported ranges. Keep unverified stock outside production. Total Part 2 duration remains unknown pending independent physical evidence and consented validation.

## TUMHARA KAAM

No phone, personal data or hardware purchase required. Wait for separate notice before any human test.
