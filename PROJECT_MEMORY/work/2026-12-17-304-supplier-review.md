# 304 · Session 9 · Supplier chart review · 17 December 2026

Part 2 of 8 remains active. Seven streams open. Part 1 has supervised evidence only. Codex implemented and checked this local continuation of [Session 8](2026-12-17-303-chart-evidence.md). The goal was to prevent a plausible but unreviewed or mismatched chart from assigning a size on a new ranking.

## Review and selection

Checked the project repository register, database task lookup, G3 setup, milestones, tool choices, [catalogue rules](../../catalog/design-decisions.yaml) and [result checks](../../tools/design/IMPECCABLE.md). Same workstream. Read [FIT-VTO](https://github.com/HarryWang355/FIT-VTO) via the GitHub connector, README blob fc35f776. Its separate body and garment fields support retaining basis and landmark as part of the comparison. No external code, data or models imported. Compared [Nike US](https://www.nike.com/size-fit/mens_tops_alpha) and [Nike Asian sizing](https://www.nike.com/gb/size-fit/mens-tops-asian-alpha) with the existing offline market examples. [Google Merchant guidance](https://support.google.com/merchants/answer/6324502?hl=en) distinguishes a label from its size system. Keep the supplier chart market explicit as well. Do not infer it from shopper location, brand, unit or currency.

Reviewed PostgreSQL 16 [foreign keys](https://www.postgresql.org/docs/16/ddl-constraints.html), [owner bypass of row policies](https://www.postgresql.org/docs/16/ddl-rowsecurity.html), [view security](https://www.postgresql.org/docs/16/sql-createview.html) and [row locks](https://www.postgresql.org/docs/16/explicit-locking.html). Applied composite edition and membership keys, scoped owner view and shared locks during provisioning. The application role cannot approve by supplying review metadata. No external services, staff credentials, supplier files, devices or paid inference used.

## Implementation and counterexamples

Reproduced the bug first. An edition changed to a different brand still returned M for 98 cm. A generic approved flag would also travel with a changed row. [Migration 014](../../database/migrations/014_chart_review.sql) compares a stored transcription and normalized values to the exact current edition. [Offline review](../../backend/fashion_api/chart_review.py) checks a supplied independent transcription, reviewer membership and converted bounds. [New rankings](../../backend/fashion_api/fittings.py) include the review ID in the catalogue fingerprint and keep unverified stock in the ambiguity check. Explicit labels retain their independent meaning.

[API tests](../../backend/test_api.py) cover mismatched fields, reapproval, rejected reviewers, supplier and dimension changes. [Database tests](../../database/test_database.py) check duplicate supplier keys across stores, disabled access, denied writes, private records and retirement. [Signed Flutter test](../../mobile/tool/signed_ui.dart) repeats 98 cm after withdrawal of the review in the [disposable fixture](../../mobile/tool/signed_fixture.py). The expected display retains the requested trouser label but withholds the shirt size.

## Verification

- API 66/66 in 304 s, including the published-chart test. The 30 examples and 1,200 integer comparisons are internal cases, counted only inside their parent tests. The former failing brand test now withholds M. A market change also withheld M. A new matching review restored M, and withdrawal withheld it again.
- PostgreSQL 16.2 passed 20/20 in 34.2 s. Standard Flutter 124/124, analyzer clean. Manual phone loopback 1/1 in 37.2 s. Signed loopback 2/2 in 93 s including four visits through the screens. The first 98 cm input matched M. Repeating it after withdrawal showed Fit unconfirmed and retained requested label 32. Each finished visit left zero stored observations.
- Measurement 255/257 in 106.2 s. Two optional tests skipped. **468/468 executed passed (100%). 468/470 planned (99.6%).** No physical accuracy denominator. Timings are for local test runs including setup, without a production latency benchmark. Backend Ruff clean. Regenerated OpenAPI hash unchanged, 31 paths.

## Limits and next action

This comparison cannot authenticate a supplier document, determine whether two identical transcriptions are truthful, validate a market code against an issuer, or infer ease, cut and physical fit. The offline operator must independently authenticate the reviewer and check the document. Matching restored content can reuse an unrevoked approval. Explicit revocation closes that review permanently. Existing snapshots keep the decision made at ranking. No live deployment or production update. Automatic sizing remains off.

Next use GPT-6 High for a focused local session on withdrawal during an active fitting, replay and retained results. Preserve privacy, stock history and requested labels. Keep real supplier approval, authenticated publication and independent station and human validation separate. No reliable total Part 2 session count yet.

## TUMHARA KAAM

No phone, personal data or new equipment required. Human testing needs separate advance notice and consent.
