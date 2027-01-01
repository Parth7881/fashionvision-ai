# 299 · Unsaved manual input cleanup · 17 December 2026

Part 2 of 8 active. Seven streams open. Part 1 complete at supervised scope. Follow-up to [298](2026-12-17-298-signed-ui.md), which found four stored rows after each Finish. Codex authored SQL, tests and checks. Synthetic, disposable data only.

## Design review and references

Reviewed [first fitting](../FIRST_BUILD.md), [repository register](../REPOSITORIES.md), tool guide, G3 setup, milestones and engineering priorities. Same gap. Compared the active revision contract with [UNIQLO MySize Assist](https://faq-in.uniqlo.com/pkb_Home_UQ_IN?c=category_uq%3AUQIN_CAT01_03&fs=Search&id=kA0Ie000000TNqJ&l=en_US&pn=1), which allows deletion from the personal information page. An unsaved shared-device visit has no persistent profile. Keep current inputs while active, then remove them automatically during committed transitions. A Back action only hides results.

Via GitHub, read [supabase/auth logout](https://github.com/supabase/auth/blob/master/internal/api/logout.go), blob 310b7c0d60688fff3d62ca73b2c71b616c88b882. Its transaction and local versus global scope informed the store and fitting boundary. Two guessed cleanup/model paths were unavailable. No upstream code copied. No new repository. No provider or dashboard access.

Considered a Finish-only API delete, which misses correction and owner revocation. Skipping all writes loses active observations required by the fitting contract. Chose a [PostgreSQL transition trigger](https://www.postgresql.org/docs/16/sql-createtrigger.html) in the existing transaction. [Row policies](https://www.postgresql.org/docs/16/ddl-rowsecurity.html) already hide old data, so inspect actual rows independently. Keep invoker permissions, qualified names and a [fixed search path](https://www.postgresql.org/docs/16/sql-createfunction.html). To handle phones that never return, added one bounded maintenance pass using [SKIP LOCKED](https://www.postgresql.org/docs/16/sql-select.html) and the existing device key with [nonblocking transaction locks](https://www.postgresql.org/docs/16/functions-admin.html). A skipped visit needs a future pass.

## Evidence

- Before [011](../../database/migrations/011_manual_input_cleanup.sql), three focused API tests failed. Revision, successful timeout recovery and concurrent revocation each retained a label and a manual input. Windows sandbox blocked pg_ctl. Tests used disposable PostgreSQL 16.2 on loopback with local execution permission. Initial function-level custom setting failed migration under fv_owner. Used the existing transaction-local protocol switch and restore, then reran on fresh clusters.
- [API suite](../../backend/test_api.py) 50/50 in 74.9 s. Correction, late duplicate, stale Finish, retried Finish and concurrent revocation behaved as expected. A second active device retained both inputs. Idle and maximum-age 404 requests rolled back, successful recovery committed removal.
- [Database suite](../../database/test_database.py) 19/19 in 14.9 s. Verified duplicate fitting UUID in another store, v1 and photo sources preserved, no service DELETE or maintenance privilege, rollback and protocol restoration. Idle and maximum-age cases skipped while busy and closed on retry. Fresh visits stayed active. 101 expired visits yielded 100, 1 and 0 closures in successive transactions.
- [Signed screens](../../mobile/tool/signed_ui.dart) and signed renewal 2/2 in 30 s. All nine aggregate checks required total stored inputs to equal current entries. Both closed visits had zero. Manual loopback 1/1 in 15.9 s. Ordinary Flutter tests 124/124. Flutter analysis and backend Ruff clean.
- Measurement 245/247 planned in 46.1 s, two optional SDK checks skipped. Total 441/441 executed passed (100%), 441/443 planned (99.5%). Final results count each test once. Fixture runtimes include setup and do not predict production latency. No paid inference, physical test or deployment. No claim of body or fit accuracy.

## Limits and handoff

[Retention boundary](../../database/README.md#manual-v2-retention). The offline pass is callable only by privileged maintenance in local tests. No scheduler, historical cleanup, backup deletion or physical erasure. Closed shortlists and low-entropy request digests can still reveal size information. Real inputs remain on hold. Next, review derived evidence and retry fingerprints, prove stale payload conflicts still work and test scheduled expiry recovery with synthetic inputs. Use GPT-6 High. Allow one focused session for that review. The 4–7 session pilot estimate depends on independent camera scale evidence. Automatic sizing remains off.

## TUMHARA KAAM

No phone, photo, human test or measurements required. Continue visual design if desired. Wait for a separate notice before any human trial.
