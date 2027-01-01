# 706 · Virtual try-on pilot · 25 December 2026

Part 3, session 5 combines groups 05–07. [Board](../SESSION_BOARD.html) · [Landscape](../s3-07-board.png) · [Runbook](../../backend/PREVIEW.md) · [Follow-up verification](2026-12-25-707-carryover.md).

## TUMHARA KAAM

Nothing now. All [live checks](2026-12-25-705-live-hold.md) remain deferred until explicitly resumed. No camera, device, uploads, account or purchases required.

## Implementation

- 05 · [PostgreSQL](../../database/migrations/020_preview_jobs.sql) and [API](../../backend/fashion_api/preview.py) support opt-in per-look jobs scoped to current display and fitting. The client advances the queue on reads. Recheck stock, role, device, edition and consent epoch. One uncertain dispatch cannot automatically issue a second submission for that intent. A stale reply cannot override cancellation.
- 06 · Reuse the [flat shirt screen](../../backend/fashion_api/preview_assets.py) and [request format](../../backend/fashion_api/preview_shapes.py) in the lab and API. The [output gate](../../backend/fashion_api/preview_engine.py) requires an exact output and input binding plus independent approval. The six semantic checks are supplied decisions, simulated in this experiment. They do not measure image quality. Missing approval including scale blocks delivery.
- 07 · [Flutter](../../mobile/lib/src/preview_panel.dart) displays on explicit opt-in in shared mode, falls back on failure and disposes the decoded image on stop. Feature off by default. No changes to fit scoring. [Optional API](../../backend/openapi-preview.json) adds one POST. Matched all 32 default path definitions with the optional version.

## Selection and independent checks

G4 already announced. Checked repository register, tool choices, milestones, workflow and local Impeccable guidance. Codex implemented and reviewed locally. No Claude, private media, new external code or weight downloads. Suggested model for multi-layer review is GPT-6 High. Primary public sources via web. The GitHub connector was not needed. Local Windows test execution used temporary databases and the existing Flutter SDK. Sandbox restrictions required reviewed local execution for those tools.

- [FASHN pipeline](https://github.com/fashn-AI/fashn-vton-1.5/blob/main/src/fashn_vton/pipeline.py) from the prior G4 review informed person and garment ordering. [API flow](https://docs.fashn.ai/api-overview/api-fundamentals) and [v1.6](https://docs.fashn.ai/api-reference/tryon-v1-6) informed [fixed-origin transport](../../backend/fashion_api/preview_transport.py), status reads and single-sample PNG. Rejected following a returned image link. A mock redirect is refused. No external inference, production token or vendor approval.
- [FastAPI examples](https://github.com/fastapi/fastapi/blob/master/docs_src/testing/tutorial001.py) and [HTTPX transports](https://www.python-httpx.org/advanced/transports/) informed ASGI testing, mock outbound requests and a separate real local HTTP boundary. [PostgreSQL locking](https://www.postgresql.org/docs/current/sql-select.html) informed job fencing. Holding a transaction during rendering would delay cancellation. The test cancels and hides while the simulated provider is responding.
- [Google Shopping](https://blog.google/products-and-platforms/products/shopping/how-to-use-google-shopping-try-it-on/) informed user-initiated previews. Compared [Flutter memory images](https://api.flutter.dev/flutter/widgets/Image/memory.html) with direct codec decoding. Chose a bounded, disposable RawImage for generated content. No generation on page prefetch. Private-mode tests check absence of a control and requests.

## Outcome

The server locally delivered the exact generated fixture to the real Dart client, then refused unavailable stock. Widget tests exercise the Flutter display separately. 13 service cases and two loopback scenarios passed. [Evidence and remaining work](2026-12-25-707-carryover.md) include regression totals. Provider latency, unsupported rate, production cost and quality are unmeasured. No paid calls. No real media intake, automatic semantic evaluator, deployment or live trial.

77 completed delivery sessions. Seven local pilot groups done. One live group deferred in Part 3. Five later parts including Part 4 remain. Codex next compares offline outfit rankings against the existing deterministic baseline.
