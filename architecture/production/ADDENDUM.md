# Baseline A.1 · Preview admission and evidence
25 December 2026 · [Master design](README.md) · Extends Baseline A without changing existing wire formats. This review covers the supplied 13-page Production Architecture & Engineering Blueprint, not a new release approval.

## Decisions after failure review

| Source pages | Failure case | Adopted rule and test |
|---|---|---|
| 5–6, 9–10 | A swipe carousel prefetches all ten looks, or a second tap repeats a paid call | With separate processing consent, only the first eligible look may start automatically. Additional looks require explicit viewer action. No charge for prefetch. In private mode that action belongs to the authorized browser. A retry reconciles an existing intent. Preserve ordered asset roles and version IDs, not a sorted bag of IDs. |
| 6–7 | A plausible result silently changes a garment's colour or swaps a logo | Record CIEDE2000 differences on corresponding, colour-managed garment patches. Keep a separate structure and print check. Missing comparable regions mean unknown. Never compare raw whole-frame averages. Synthetic patch limits only validate the harness. Calibrate real thresholds on blinded pairs across light and material before using them as a release criterion. |
| 7–8 | A parser processes hostile supplier content and directly mutates published stock | Run document parsing without network, database privileges, model credentials or a writable application filesystem. A separate trusted importer validates bounded structured output and evidence locations, then writes drafts only. Test a forged stock count and an unreviewed chart. Neither can publish or receive a piece. |
| 4, 8, 13 | A public crawler indexes a guest shell, or expected denied reads page operators as incidents | Set X-Robots-Tag noindex, nofollow on private pages and media in addition to access checks, no-store and no-referrer. Test unauthenticated requests for empty protected content. Count denials separately. Page on confirmed leakage or ledger corruption, investigate denial spikes against a measured baseline. |

## What stays unchanged

- A 60-person trial, ±5 degree pose limit, 12-week schedule, 500-store limit, GPU prices and sales uplift are not accepted targets. Define slice coverage, confidence, rights, demand and actual costs before committing. One concurrent job slot is not necessarily one GPU. Unknown pricing leaves spend disabled.
- A camera calibration target can help estimate intrinsics, but cannot determine torso depth independently. Preserve P-256 installation enrolment, existing numerical ellipse integration and the reviewed station contract. Keep Part 2 live checks last.
- The PDF's counts for production approval cannot be derived from the registered CSV status field. Its cited schema.sql and synthetic_vton_adapter.py were not delivered as verified companions. Keep the existing migration history. The preview experiment is a fresh local implementation.
- PostgreSQL remains the transaction and job authority. Do not introduce Redis, Celery, FAISS or offline sales without measured need and reconciliation evidence. Losing the renderer permits catalogue fallback. Losing the authoritative stock service blocks final sale.
- A model repository licence is insufficient evidence for its weights and dependencies. No automatic provider selection, download of weights or face embeddings. The named G4 comparison remains pending.

## Evaluation references

[Registered FASHN pipeline](https://github.com/fashn-AI/fashn-vton-1.5/blob/main/src/fashn_vton/pipeline.py) and [dependency list](https://github.com/fashn-AI/fashn-vton-1.5#license) inform input and dependency boundaries. [Google Shopping](https://blog.google/products-and-platforms/products/shopping/how-to-use-google-shopping-try-it-on/) informs user-triggered selection. [FASHN](https://docs.fashn.ai/api-reference/tryon-max) and [Google](https://docs.cloud.google.com/gemini/platform/models/capabilities/generate-virtual-try-on-images) are candidates only. [Sharma et al.](https://hajim.rochester.edu/ece/sites/gsharma/ciede2000/ciede2000noteCRNA.pdf) and [numerical examples](https://hajim.rochester.edu/ece/sites/gsharma/ciede2000/dataNprograms/ciede2000testdata.txt) support a colour diagnostic. [Indexing guidance](https://developers.google.com/search/docs/crawling-indexing/block-indexing) applies only to indexing.
