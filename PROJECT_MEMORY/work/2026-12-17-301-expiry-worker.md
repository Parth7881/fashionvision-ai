# 301 · Session 6 · Manual result privacy and offline recovery · 17 December 2026

Part 2 active. Part 1 complete at supervised scope, seven streams open. [Session plan](2026-12-17-300-session-estimate.md). Codex implemented and checked the changes locally. No customer records, paid inference, live deployment or device access.

## Review before implementation

Consulted the repository register, database guidance, G3 setup, milestone and tool guides and first fitting contract. Same gap. Inspected [Supabase Auth local logout](https://github.com/supabase/auth/blob/master/internal/api/logout.go) via GitHub, blob 310b7c0d60688fff3d62ca73b2c71b616c88b882. Scoped transaction handling fits the existing lifecycle. [UNIQLO MySize Assist](https://faq-in.uniqlo.com/pkb_Home_UQ_IN?c=category_uq%3AUQIN_CAT01_03&fs=Search&id=kA0Ie000000TNqJ&l=en_US&pn=1) allows profile deletion. The shared phone has no persistent v2 profile. [Stripe idempotency](https://docs.stripe.com/api/idempotent_requests) compares repeat parameters. A retired fitting cannot be safely recreated by discarding its request key. Use a spent key without a measurement fingerprint. Keep changed payload rejection while active. No upstream code copied, new repository or private upload.

Reviewed [PostgreSQL constraints](https://www.postgresql.org/docs/16/ddl-constraints.html), [function permissions](https://www.postgresql.org/docs/16/sql-createfunction.html), [session identity](https://www.postgresql.org/docs/16/functions-info.html), [Psycopg commit and rollback](https://www.psycopg.org/psycopg3/docs/basic/usage.html) and [Python event waits](https://docs.python.org/3/library/threading.html#threading.Event.wait). Reviewed failure cases against the existing FK graph and device locks. Deleting only JSON leaves normalized recommendations. An in-process timer would depend on the API lifetime. Reuse the existing batch with an independent restricted login and count-only reporting. No permanent assignment or supervisor configured.

## Implementation and evidence

- A failing test initially found a shortlist, an outfit, one matched item and two rank fingerprints after correction. [012](../../database/migrations/012_retire_manual_results.sql) removes all four forms inside the transaction. Both key records remained spent. [API](../../backend/fashion_api/manual.py) rejected both replay and replacement, returned 404 on a closed visit, and denied key reuse for a subsequent visitor. Active replay still returned the same summary. Revocation and both expiry clocks cleared results. Back and private display retain an active fitting. Legacy saved-list tests passed.
- [013](../../database/migrations/013_expiry_worker.sql) and [worker](../../backend/fashion_api/expiry.py) restrict execution to an assigned database login. Ordinary service and unassigned login denied. Neither direct table reads nor arbitrary-store expiry succeeded. One advisory lock produced zero closures and one overdue visit. After an invalid local connection port and restoration, the worker committed one closure without phone traffic. The next pass closed zero. The other store retained both inputs. [API tests](../../backend/test_api.py) used a simulated wait clock, a real disposable PostgreSQL connection for recovery and a mocked error series for bounded delays. No driver detail in events.
- [Database tests](../../database/test_database.py) used duplicate IDs across stores, including outfit and request IDs. Rollback kept the active item. Commit removed only the target store's evidence. The initial fixture omitted a required display counter. Set it to the rank command's actual zero and reran the complete suite.

## Final checks

API 53/53 in 95.6 s, PostgreSQL 19/19 in 19.4 s, Flutter 124/124, signed loopback 2/2 and manual loopback 1/1. Measurement 245/247 planned in 53.2 s, two opt-in MediaPipe checks skipped. Total 444/444 executed passed (100%), 444/446 planned (99.55%). Count each test once. Ruff check and changed Python formatting clean. Regenerated OpenAPI hash identical, 31 paths. Local suite timing includes setup and is not a production latency measure.

[Operating notes](../../backend/README.md#offline-manual-fitting-expiry). No live scheduler, permanent database migration, real wall-clock supervision or backup purge. Deployment, sustained lock starvation, credential rotation and historical retention still require verification. Active hashes, remaining selection metadata, WAL and backups must be treated as sensitive. No physical erasure claim. Automatic camera sizing remains off.

## TUMHARA KAAM

No phone, personal measurements or purchases now. Next planned session is the independent scale feasibility check with a non-human target, GPT-6 High. Give advance notice before any physical trial. Full Part 2 timing remains unknown until scale and endpoint evidence is credible.
