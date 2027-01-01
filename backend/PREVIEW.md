# Supervised shirt preview · Part 3.05–07

This document covers the earlier injected service. The [paired store runtime](TRY_ON.md) uses separate routes, migration 025 and the same reservation and image checks. Apply all migrations through [026](RELEASE_TRY_ON.md) before the current worker. The account cap and review queue require paired mode.

The standard store app and API ship with preview disabled. The optional flow uses a previously approved still and one reviewed flat short-sleeve top. It has no authority over measurement, fit, stock or sale. [Design](../architecture/production/ADDENDUM.md) · [Offline evidence](../PROJECT_MEMORY/work/2026-12-25-706-preview-service.md) · [Optional schema](openapi-preview.json).

## Repeat the local experiment

Use the Python 3.10 [test setup](README.md) with [preview dependencies](requirements-preview.txt), the disposable PostgreSQL cluster, the local Flutter SDK and the fictional `person.png`, `shirt.png` and `worn.png` from [3.04](../preview_lab/GARMENTS.md) in `output/imagegen/part3-04`. The generated examples are local test inputs. Do not use customer files to replace them or package these files as app assets.

```powershell
python -B backend/test_preview_service.py
python -B backend/test_preview_media.py
python -B mobile/tool/test_loopback.py
python backend/export_contract.py
python backend/export_contract.py --preview
Set-Location mobile
& ..\tmp\flutter\bin\flutter.bat test --no-pub
& ..\tmp\flutter\bin\flutter.bat analyze --no-pub
```

The [test harness](test_preview_service.py) uses HTTPX MockTransport for both provider calls. The [Dart client](../mobile/tool/loopback.dart) uses loopback HTTP to exercise the real API and database. Flutter widget tests separately check display, stop, private mode and cleanup. There is no provider inference in this test. The successful decision deliberately simulates six reviewer approvals. A second case withholds print-scale approval for the same output.

## Runtime contract

1. Apply migrations in order through [024](../database/migrations/024_preview_budget.sql), including [020](../database/migrations/020_preview_jobs.sql). The opt-in API factory accepts `preview_engine=Engine(resolve, review, transport)`. Only a server-side composition root may inject these dependencies. The standard factory and environment leave the route absent. Flutter requires `FV_PREVIEW` at build time and an active shared fitting. Enabling the UI alone gives no authority.
2. The [phone](../mobile/lib/src/preview.dart) waits for explicit permission for the selected look. POST `/v2/fittings/{fid}/preview` with device bearer, one UUID Idempotency-Key for the intent, revision, display_version, look_id, action and consent. Only start has consent true. The client cannot provide media, URLs, store IDs, verdicts or credentials.
3. Start queues one job for the current display and look. Read drives dispatch and status polling. Cancellation records a terminal state even if it arrives first. No background queue processor is required. The provider call runs outside the transaction. An uncertain submission is held to avoid another charge. A separate key cannot replace that look within the same display. Cancellation prevents release and cannot recall data already submitted.
4. [Engine](fashion_api/preview_engine.py) calls resolve(scope) for a fresh server-owned Grant. Scope includes store, fitting, revision, display, look, variant, edition and colour. Bind the consent epoch, normalized PNG still, reviewed source digest and model profile. Resolve must use a trusted local snapshot, expire and invalidate it on withdrawal, and never infer rights from the phone. No eligible source means unavailable.
5. [FASHN transport](fashion_api/preview_transport.py) accepts the single-output v1.6 profile. The per-process limit still defaults to zero. The service also requires a durable store allocation and a one-use ticket. See the operating procedure below.
6. Only a bounded single PNG with matching job ID and compatible aspect ratio reaches review(scope, binding, digest, raw). Independent review must return an exact Review for this input and output with explicit identity, garment, colour, structure, print scale and background approval. Missing or negative evidence blocks display. A format or colour metadata check alone cannot establish visual fidelity.
7. [The service](fashion_api/preview.py) checks current authority, stock, input binding, deadline and lease again before delivery. PostgreSQL stores job metadata only. The 60-second deadline stops release. A change of display, revision, hide or finish removes the job. Expiry alone is not immediate row deletion. The phone stops polling before the deadline and closes the panel after 55 seconds, on hide or on interruption. A supplied approved original can remain visible when generation fails. Otherwise the app gives an unavailable message. Device memory erasure and upstream deletion need independent verification.

## Deployment order and spend controls

Pause dispatch and drain older workers first. Install 024 before upgrading the [expiry worker](fashion_api/expiry.py) and application. The updated worker expects both maintenance functions even with preview disabled. A pre-migration job that lacks a ticket cannot deliver. If rolling back, disable preview, keep the ledger and deny provider access to older workers. No allocation, runtime credential or store is seeded by this migration.

An authorized operator using the owner role provisions one bounded allocation per store. Use bound parameters for the UUID, approved integer cap and finite UTC interval. Retire an allocation explicitly before issuing another. Restarting a worker never rotates the allocation. The sum of active store caps must fit the separately approved provider account limit.

```sql
INSERT INTO fv.preview_budget(store_id,cap,valid_from,valid_until)
VALUES ($1,$2,$3,$4) RETURNING id;
UPDATE fv.preview_budget SET retired_at=clock_timestamp()
WHERE store_id=$1 AND id=$2 AND retired_at IS NULL RETURNING id;
SELECT * FROM fv.preview_accounting WHERE store_id=$1;
```

The queued-to-unknown update locks that store's allocation. It reserves one potential single-output submission and an opaque ticket atomically with the lease. Missing, retired, future, expired or exhausted authority returns no lease. Polling never consumes a second slot. Committed reservations stay consumed across crashes, cancellations, process-limit failures and blocked results. Retirement affects future reservations. It cannot retract an already committed dispatch. Provider acceptance is recorded separately from display authorization. Duplicate prediction IDs are refused. No raw image or provider identifier is written to the accounting ledger.

For reconciliation, use the authorized statement and compare the SHA-256 of each exact ASCII prediction ID with the stored digest. An unknown outcome without a unique match remains outstanding. For an independently resolved ticket, bind the ticket, `charged` or `no_charge`, and a 32-byte digest of the external evidence to `SELECT fv.settle_preview($1,$2,$3)` as owner. A second settlement returns false. Preserve supporting evidence under separate access controls. Watch outstanding age, uncertain attempts, remaining units, and p95 acknowledgment time. The latter includes dispatch overhead and excludes generation time. A reservation is an upper bound on attempts, never a bill or a quality metric.

## Image and job lifetime

[Media preparation](fashion_api/preview_media.py) accepts bounded single-frame RGB JPEG or PNG for trusted preparation before still approval. Unsupported profiles are refused. Orientation is applied before metadata removal. The dispatch path accepts prepared PNG only and re-encodes reviewed pixels. The service rejects exact pixel echoes of either input even under different compression. Review binds to the exact cleaned PNG delivered to the phone. A changed encoding policy invalidates earlier grant bindings.

The existing per-store expiry worker clears expired binding, ticket, raw prediction ID and dispatch cutoff in batches of up to 100, skipping locked rows. A terminal job prevents replay until the display closes. A positive `previews_scrubbed` count appears on the maintenance event. The 60-second delivery deadline applies even if maintenance is delayed. Monitor worker liveness. Local metadata cleanup cannot establish removal from upstream systems or deletion of an original still.

## Release still blocked

Implement and approve the real consent and protected media source, independent visual assessment, retention and removal, provider statement matching and operational monitoring before rollout. Compare authorized pairs including print scale and refusal cases. Measure latency, quality and actual cost. Test on target hardware only when live work resumes. The optional route does not implement private browser preview, customer uploads, full outfits or other garment categories. [Production checklist](../PROJECT_MEMORY/work/2026-12-25-730-preview-controls.md).
