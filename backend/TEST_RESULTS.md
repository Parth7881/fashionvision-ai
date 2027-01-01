# Local API verification

20 December 2026 · [Session 47](../PROJECT_MEMORY/work/2026-12-20-469-manual-fit.md). API 87/87 then a nine-test chart run with one additional distinct check. 88/88 total. Database 21/21. Migration 018 applied only on disposable clusters. No change to the exported HTTP schema.

20 December 2026 · [Session 46](../PROJECT_MEMORY/work/2026-12-20-462-cloud-review.md). Applied migrations through 017 on isolated databases. 83/83 API and 21/21 database checks passed. Two regressions first reproduced stale size advice after a return or a new unreviewed size. Both now withhold the recommendation. Other brands and extra units of the original size preserve it. No production upgrade.

**18 December 2026 · [Withdrawal](../PROJECT_MEMORY/work/2026-12-18-305-chart-withdrawal.md).** API 69/69, PostgreSQL 21/21, signed Flutter 2/2, manual phone loopback 1/1. Before the fix active and saved results continued recommending M after review withdrawal. Both reads now withhold it. Verified old approval replacement, chart drift, legacy history and the effect of losing evidence for a neighbouring label.

**17 December 2026 · [Supplier review](../PROJECT_MEMORY/work/2026-12-17-304-supplier-review.md).** 66/66 API file tests including the published-chart examples, PostgreSQL 20/20, signed Flutter loopback 2/2 and manual phone loopback 1/1. Reproduced a wrong-brand M before the fix. Confirmed withdrawal prevents a chart match on a new visit. Prior snapshots retain their original decisions. Only synthetic approvals.

**17 December 2026 · [Chart evidence](../PROJECT_MEMORY/work/2026-12-17-303-chart-evidence.md).** 61 API suite tests and one separate published-chart check passed. The latter samples 30 unit and market combinations. The endpoint sweep covers 1,200 independent integer comparisons inside one test. PostgreSQL passed 19/19. Signed Flutter tested a shared shirt boundary and an exact trouser label in one look. No supplier imports or physical fit evaluation.

**17 December 2026 · [Manual retention and expiry](../PROJECT_MEMORY/work/2026-12-17-301-expiry-worker.md).** 53 API checks and 19 PostgreSQL checks passed on disposable databases. Two signed Flutter loopback checks and one manual loopback passed. The standalone worker recovered after a failed database connection, left another store untouched and reported backlog for a busy visit. Scheduling delays were simulated. No worker was deployed.

**14 December 2026 · [Android owner logout](README.md#owner-logout-from-android).** All 49 API checks and 16 PostgreSQL checks passed on disposable databases. The new case verified two separately enrolled devices, denial of unauthorized calls, idempotent replay, key conflict, owner membership removal and denial after revocation. The signed Flutter loopback used a synthetic provider identity and the new API. [Request 168](../PROJECT_MEMORY/work/2026-12-14-168-android-pilot.md)

**14 December 2026 · [Device renewal](README.md#device-session-renewal).** 48 API checks, 16 database checks and the existing synthetic fitting loopback passed locally. The eight new API cases cover rotation, frozen fitting deadlines, concurrent attempts, proof rejection, expiry, revocation and bounded retry. See [request 156](../PROJECT_MEMORY/work/2026-12-14-156-renewal.md). Android signing and live provider integration remain pending.

**14 December 2026 · [Installation proof](README.md#android-installation-proof).** 40 API and 16 database checks passed locally. Seven new cases cover signed enrolment, concurrent first redemption, replay, expiry, owner withdrawal, limits, queued revocation and denied roles or incorrect proofs. [Request 155](../PROJECT_MEMORY/work/2026-12-14-155-enrolment.md) records evidence and remaining Android integration.

**14 December 2026 · [Staff identity](README.md#staff-sign-in-and-branch-selection).** All 33 API checks and 16 database checks passed. The separate synthetic mobile fitting loopback passed on rerun. [Request 153](../PROJECT_MEMORY/work/2026-12-14-153-staff.md) records the initial failures and evidence. No live provider or enrolled phone was involved.

**14 December 2026 · [Owner device access](README.md#owner-device-access).** 27 API and 16 database tests passed on disposable local databases. Tests include an invalidated queued session, scope, concurrent retries, closure and unsaved versus saved claims. See [request 150](../PROJECT_MEMORY/work/2026-12-14-150-device-access.md). No production authentication or live client result.

**13 December 2026 · [Android manual fitting v2](MANUAL_V2.md).** All 23 API tests and 15 database tests passed using synthetic fixtures. Eight new API tests cover the display decision, conflicting and stale requests, recovery, expiry, isolation and stock changes. [Work note](../PROJECT_MEMORY/work/2026-12-13-134-manual-v2.md) and [test log](../PROJECT_MEMORY/work/134-local-tests.txt). The original run follows.

## Gap 2 · Local verification · 12 December 2026

All 15 API tests and 14 database tests passed against independent disposable PostgreSQL clusters. API requests used HTTPX against FastAPI in process. The synthetic accounts covered two stores, multiple devices and two personal shoppers. No live OTP, device camera, desktop UI or deployed browser was involved.

During the run a foreign-store receipt using an already occupied tag produced the wrong error. The handler now checks the permitted variant before writing. A lost QR claim response also made the original browser unable to recover. The browser can now reuse its private request key without extending the database reservation.

## test_api.py

```text
test_claim_retry_after_lost_response_does_not_extend_deadline (__main__.ApiChecks) ... ok
test_concurrent_qr_has_one_claim_and_no_second_active_reservation (__main__.ApiChecks) ... ok
test_device_revoked_or_session_expired_is_denied (__main__.ApiChecks) ... ok
test_empty_shortlist_cannot_be_shared (__main__.ApiChecks) ... ok
test_fitting_isolation_and_measurement_errors (__main__.ApiChecks) ... ok
test_garment_width_alone_is_not_a_fit (__main__.ApiChecks) ... ok
test_new_fitting_is_idempotent_and_stale_requests_do_not_reopen (__main__.ApiChecks) ... ok
test_no_anonymous_or_forged_access (__main__.ApiChecks) ... ok
test_openapi_lists_explicit_errors (__main__.ApiChecks) ... ok
test_qr_reissue_expiry_and_finish (__main__.ApiChecks) ... ok
test_reserved_before_expiry_and_saved_after_finish (__main__.ApiChecks) ... ok
test_reverse_full_set_and_wrong_label (__main__.ApiChecks) ... ok
test_revision_invalidates_old_selection_and_link (__main__.ApiChecks) ... ok
test_shirt_and_companion_same_session_live_stock (__main__.ApiChecks) ... ok
test_stock_replay_and_sold_out (__main__.ApiChecks) ... ok

----------------------------------------------------------------------
Ran 15 tests in 33.972s

OK
```

## test_database.py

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
Ran 14 tests in 23.185s

OK
```

## export_contract.py

```text
openapi.json v1.0.0 - 14 paths
```
