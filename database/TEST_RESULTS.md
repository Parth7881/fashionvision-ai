# G1 · Verification record

20 December 2026 · [Session 47](../PROJECT_MEMORY/work/2026-12-20-469-manual-fit.md). Applied through 018 on disposable PostgreSQL. Database 21/21. Active and saved reads no longer confirm a mixed-market legacy match. No live upgrade.

20 December 2026 · [Session 46](../PROJECT_MEMORY/work/2026-12-20-462-cloud-review.md). Applied migrations through 017 on isolated databases. 83/83 API and 21/21 database checks passed. Two regressions first reproduced stale size advice after a return or a new unreviewed size. Both now withhold the recommendation. Other brands and extra units of the original size preserve it. No production upgrade.

14 December 2026 · [Migration 009](migrations/009_renewal.sql) applied to disposable PostgreSQL 16.2. All 16 database and 48 API checks passed. The API suite exercised concurrent renewal, device locking, expiry and a synthetic long owner session. [Evidence](../PROJECT_MEMORY/work/2026-12-14-156-renewal.md).

14 December 2026 · [Migration 008](migrations/008_enrolment.sql) applied on disposable local clusters. All 16 database and 40 API checks passed. Enrolment tests use the restricted API role, generated keys and synthetic owners. Two simultaneous first redemptions returned the same device grant. See [request 155](../PROJECT_MEMORY/work/2026-12-14-155-enrolment.md).

14 December 2026 · [Migration 007](migrations/007_staff_access.sql) applied on fresh PostgreSQL 16.2 clusters. 16 database checks and 33 API checks passed. The latter include concurrent first selection, link withdrawal, membership removal and restoration using synthetic tokens. [Staff identity work note](../PROJECT_MEMORY/work/2026-12-14-153-staff.md).

14 December 2026 · All 16 database checks passed on PostgreSQL 16.2 with [migration 006](migrations/006_device_access.sql), including restricted direct access, owner scope, rollback and successful retry. [Device access evidence](../PROJECT_MEMORY/work/2026-12-14-150-device-access.md).

13 December 2026 · All 15 database checks passed with [migration 005](migrations/005_manual_display.sql). Legacy access to a v2 fitting was tested independently of the API. All 23 API checks passed separately. See [work note](../PROJECT_MEMORY/work/2026-12-13-134-manual-v2.md) and [test log](../PROJECT_MEMORY/work/134-local-tests.txt).

## Original verification

12 December 2026 · Local Windows laptop · Synthetic fixtures only.

Command run from the project root

```powershell
python .\database\test_database.py
```

Observed output

```text
PostgreSQL 16.2
test_basket_failure_rolls_back_all_pieces (__main__.DatabaseChecks) ... ok
test_chart_separates_garment_and_body_and_rejects_reversed_range (__main__.DatabaseChecks) ... ok
test_cross_store_receipt_is_rejected (__main__.DatabaseChecks) ... ok
test_duplicate_receipt_preserves_stock_and_rejects_changed_payload (__main__.DatabaseChecks) ... ok
test_phone_cannot_edit_stock_and_revocation_ends_access (__main__.DatabaseChecks) ... ok
test_private_shortlist_clears_on_finish_and_rejects_foreign_variant (__main__.DatabaseChecks) ... ok
test_republication_keeps_stock_and_hides_drafts (__main__.DatabaseChecks) ... ok
test_sale_retry_and_return_are_bound_to_original_piece_and_sale (__main__.DatabaseChecks) ... ok
test_shortlist_requires_live_stock_at_insertion_and_keeps_history (__main__.DatabaseChecks) ... ok
test_single_active_fitting_and_separate_label_and_measurement (__main__.DatabaseChecks) ... ok
test_store_filter_survives_omitted_where_and_identical_tags (__main__.DatabaseChecks) ... ok
test_two_concurrent_retries_share_one_receipt (__main__.DatabaseChecks) ... ok
test_two_parallel_sales_have_one_winner (__main__.DatabaseChecks) ... ok
test_unassigned_staff_and_unset_context_get_no_data (__main__.DatabaseChecks) ... ok

----------------------------------------------------------------------
Ran 14 tests in 18.369s

OK
```

An earlier check caught an item entering a new look without stock. The insert policy now checks current availability independently from the rule for reading saved items. The test reran against a fresh cluster after that correction. This record covers the database layer. It makes no claim about the future HTTP authentication layer or physical phone.
