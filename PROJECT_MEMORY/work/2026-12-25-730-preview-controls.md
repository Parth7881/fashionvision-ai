# 730 · Part 3 · Virtual try-on production controls

25 December 2026 · Part 3 session 6 · Project session 85 · [Landscape](../s3-prod-01-board.png) · [Board](../SESSION_BOARD.html) · [Service operating procedure](../../backend/PREVIEW.md)

## TUMHARA KAAM

Nothing now. [Live work stays paused](2026-12-25-705-live-hold.md). No customer image, hardware purchase, provider key, phone or operator action needed. Engineering owns the next step.

## Scope and previous gap

The [previous pilot](2026-12-25-706-preview-service.md) tested a supervised Flutter client, real API, disposable PostgreSQL and synthetic photos. Its injected resolver, reviewer and provider responses established control flow only. A local process limit could reset on restart or be duplicated on each worker. The first failing test observed a pending dispatch where a store without an allocation should have received unavailable. One failing case in 14 before the fix. The production switch remains off. Earlier progress counts track work sessions and are unsuitable as a launch estimate.

[Part 2 session 73](2026-12-25-727-store-depth.md) integrated a registered depth protocol with the opt-in store app. A real instrument driver, registration, visit binding, shared timing and cancellation are open. Qualification requires access to compatible independently calibrated equipment. The existing phone and wall reference do not establish the hidden surface. Prior reported 2.2 still stands. The four deferred comparisons are scale and depth, live privacy, body accuracy and blind garment fit. No Part 2 changes here.

## Stable Part 3 acceptance list

The initial scope is one reviewed upper garment. Wider garment support needs its own evidence. Count P6 once for the earlier group 08. Six groups remain including P2. A group can span sessions or share a session. No release percentage is inferred.

| Group | State | Exit evidence |
| --- | --- | --- |
| P1 · Dispatch and image controls | Implemented locally | One store allocation survives worker changes. No submission without a lease. Unknown spend is held. Expired job references are cleared. Only cleaned and independently approved result pixels reach the caller. |
| P2 · Consent and protected assets | Next · engineering | Bind the current authorized still and exact edition to a real revocable server source with short-lived access, approved rights, controlled storage and deletion. Demonstrate that cross-store, revoked, replaced, multiple-person or occluded sources cannot dispatch. |
| P3 · Visual review | Open · engineering | Replace simulated approvals with independent output review. Evaluate identity, limbs, shirt, colour, text, scale and background. Block uncertain output. Compare automation with blinded labels before promotion. |
| P4 · Provider operations | Open · engineering | Connect approved provider configuration, account-wide limits, statement matching, retention, deletion evidence, health and latency alerts. Exercise provider failure and kill switch. |
| P5 · Store and private access | Open · engineering | Connect opted-in capture, display and withdrawal to the real source. Ensure private mode cannot leak to shared displays. Coordinate private browser access with Part 7. |
| P6 · Pilot 08 | Hold · joint | Authorized comparison with real pairs, catalogue control, target hardware, unsupported cases, wait, deletion and cost. |
| P7 · Release | Pending | Verified release build, monitoring, controlled rollout and rehearsed rollback under Part 8. |

## Change and review

- [Migration 024](../../database/migrations/024_preview_budget.sql) locks one store budget before testing its time window and remaining capacity. A denied update returns no row even to an older worker. The [API](../../backend/fashion_api/preview.py) records an opaque attempt with the lease before network I/O. An acknowledgement commits separately from permission to release an image. Duplicate provider identifiers fail closed across stores. A lost response, expired lease or local emergency limit can consume a slot without a charge. No retry can spend it again. Owner settlement is one-time, evidence-bound and never refills a slot.
- [Expiry worker](../../backend/fashion_api/expiry.py) clears old bindings, raw provider IDs, ticket links and cutoff in store-scoped batches. The terminal job still prevents replay. The ledger retains no visit ID or image. The accounting view gives usage, outstanding age, uncertainty and p95 time to provider acknowledgment. These measures cannot establish generation latency or actual billing. Apply 024 before the worker upgrade. No live database was migrated.
- [Media](../../backend/fashion_api/preview_media.py) prepares eligible single-frame RGB stills, handles EXIF rotation and rejects unsupported profiles. [Engine](../../backend/fashion_api/preview_engine.py) rebuilds prepared input and output PNGs from pixels, rejects byte-different pixel echoes and binds review to the exact cleaned result. The intake utility is available for P2. It does not grant permission or establish garment fidelity.
- Independent checks used two separate service instances, two device sessions and one final unit. Expect exactly one POST. Verify the database count separately. Recheck a suppressed display after submission, a pending outcome after timeout and a duplicated provider ID. Check that scrubbing the wrong branch changes nothing and that scrubbing twice is harmless. A changed PNG compression level must not bypass the echo guard. No quality threshold or live permission was relaxed.

## Selection and access

G4, same milestone. Reviewed [register](../REPOSITORIES.md), [milestones](../MILESTONES.md), [tool choices](../TOOL_CHOICES.md), [workflow](../AI_WORKFLOW.md) and [Impeccable](../../tools/design/IMPECCABLE.md) for the status board. Codex implemented, reviewed and checked directly. GPT-6 High recommended for transaction and privacy review. No Claude, live provider, user media, model download or new repository dependency. Register lookup used the approved local shell after a sandbox pipe restriction. Public web and GitHub raw source were readable. No private repository input was sent.

- [FASHN v1.6](https://docs.fashn.ai/api-reference/tryon-v1-6) documents the per-output unit, prediction ID, status and base64 result. [Google Virtual Try-On](https://docs.cloud.google.com/gemini/platform/models/capabilities/generate-virtual-try-on-images) also exposes output count. The controls deliberately cover the fixed one-output profile only. Two alternative status-document URLs were inaccessible. Provider billing, service availability and retention are unverified.
- [FASHN pipeline](https://github.com/fashn-AI/fashn-vton-1.5/blob/main/src/fashn_vton/pipeline.py) separates person and garment inputs. Use that distinction for independent echo checks. Keep the local model on hold. No weights or code imported.
- [PostgreSQL UPDATE](https://www.postgresql.org/docs/current/sql-update.html) and [function privileges](https://www.postgresql.org/docs/current/sql-createfunction.html) informed conditional reservation, fixed search paths and narrow grants. A process counter alone cannot protect the last slot. A transaction held across provider I/O would interfere with cancellation.
- [Pillow orientation](https://pillow.readthedocs.io/en/stable/reference/ImageOps.html) and [PNG text chunks](https://pillow.readthedocs.io/en/stable/handbook/image-file-formats.html) informed fresh encoding instead of passing through a verified container. Test examples include a hidden suffix and comment.
 
## Verification

Local timing on the existing fictional person and shirt fixtures, read into memory before timing. One warm-up took 269.5 ms. Five consecutive pairs through clean_png took 264.8, 267.9, 281.2, 265.6 and 259.7 ms. Median 265.6 ms per pair while other local tests were running. Independent NumPy comparisons confirmed exact equality of the decoded source and cleaned pixels for both images. No network, queue, review or rendering time is included. This observation is specific to this laptop and fixture size.

Three schema exports remained byte-identical. The contract check matched 34 operations and 23 pages. Ruff passed on the API and associated test scripts. Repository check verified 66 entries offline. The board rendered at 1366 × 800. Local links, all nine control targets and 105 distinct history records were checked. The private chat export included request 730 before this reply.

167 local test executions passed on the final regression. [Service tests](../../backend/test_preview_service.py) 22, [image tests](../../backend/test_preview_media.py) 4, [API](../../backend/test_api.py) 94, [database](../../database/test_database.py) 21, [Dart loopback](../../mobile/tool/test_loopback.py) 2 and architecture 24. The two independent workers produced one outbound mock POST. A duplicate prediction ID yielded no result. The controlled timeout remained held through settlement. No live inference, spend or deployment. Model accuracy, wait, actual cost, real refusal rate and upstream erasure remain unmeasured.
