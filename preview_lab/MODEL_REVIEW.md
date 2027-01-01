# Part 3.03 · Which still preview should we evaluate first?

25 December 2026 · [Lab](README.md) · [Production boundaries](../architecture/production/AI.md) · [Evidence](../PROJECT_MEMORY/work/2026-12-25-703-model-review.md)

**Decision.** Keep original catalogue images available. First candidate for a later approved tops benchmark is FASHN v1.6 balanced, with Try-On Max balanced 1k as challenger. No production provider selected. Neither stability nor a price advantage demonstrates detail preservation. Avoid a new production dependency on the retiring Google version. Re-check its support before any trial, exclude it after retirement and qualify a successor separately.

| Candidate and configuration | USD per successful output at list rate | Public evidence and constraint |
|---|---:|---|
| [FASHN v1.6](https://docs.fashn.ai/api-reference/tryon-v1-6), balanced, tops, flat-lay | 0.075 | Stable, explicit garment type and one credit. Vendor estimates about 8 seconds for balanced. Processing at 864 × 1296 may lose small prints. |
| [FASHN Max](https://docs.fashn.ai/api-reference/tryon-max), balanced, 1k | 0.075 | Preview, one credit for that profile. Quality 1k costs two. Pin the mode. No measured latency. Do not borrow a fast 1k or balanced 2k timing for this profile. |
| [Google virtual-try-on-001](https://docs.cloud.google.com/gemini/platform/models/vto/virtual-try-on-001), one output | [0.060](https://cloud.google.com/model-garden/pricing) | Model card lists deprecation on 14 September 2026 and retirement on 15 March 2027. Current listed APAC regions omit India. No region assumption. |
| Original catalogue | 0 generation spend | Control and fallback. Does not simulate appearance on a shopper. |

[FASHN on-demand](https://fashn.ai/pricing) starts at $7.50 for 100 credits. Two outputs per model project to $0.15 + $0.15 + $0.12 = $0.42 of usage at listed rates, excluding minimum purchases, infrastructure, tax, repeats and rejected renders. No spend. Recheck [lifecycle](https://docs.fashn.ai/api-overview/model-lifecycle) and effective rates before activation.

## Why sending data remains disabled

- [FASHN retention](https://docs.fashn.ai/api-overview/data-retention-privacy) distinguishes temporary input processing, base64 output availability for 60 minutes and request records without automatic deletion. No record deletion endpoint is documented. No personal URL or identifier in requests. [Terms](https://fashn.ai/legal/terms-of-service) require relevant permissions and plan review. Confirm deletion commitments, processing geography and contractual terms for this use first. Local revocation cannot promise provider erasure.
- [Google retention](https://docs.cloud.google.com/gemini/platform/resources/zero-data-retention) depends on settings and terms. Verify project eligibility, processing region, abuse logging and output storage. [REST example](https://docs.cloud.google.com/gemini/platform/models/capabilities/generate-virtual-try-on-images) distinguishes raw base64 from FASHN data URIs. This experiment omits storage destinations. No live API acceptance verified.
- [Self-hosted FASHN](https://github.com/fashn-AI/fashn-vton-1.5) is a separate route. Its [human parser](https://github.com/fashn-AI/fashn-human-parser#license) points to [NVIDIA terms](https://github.com/NVlabs/SegFormer/blob/master/LICENSE). Commercial clearance unresolved. No model files downloaded. This assessment does not transfer self-hosting restrictions to a hosted API.
- [Google Shopping](https://blog.google/products-and-platforms/products/shopping/how-to-use-google-shopping-try-it-on/) informs the user-initiated photo and item choice. Keep separate preview consent. A visual result must never change a size recommendation.

## Offline evidence and next benchmark

Run from project root with the existing Python environment.

~~~powershell
& .\measurement\.venv\Scripts\python.exe -B preview_lab/comparison.py
& .\measurement\.venv\Scripts\python.exe -B -m unittest discover -s preview_lab -p test_comparison.py -v
~~~

Two geometric input pairs × three profiles. Compare decoded bytes by role. Max uses product_image and num_images, v1.6 uses garment_image and num_samples, Google uses personImage and productImages with sampleCount. No transport exists. A supplier could reject these drawings. A matching request shape measures no image quality. All six vendor outcomes are missing.

For a later authorized trial freeze consent, rights, model configuration, budget and pair IDs first. Use an unfolded exact upper garment and one adult frontal still. Hold back people and product families. Cover plain, fine print, lettering, patterned and long-sleeve cases. Use the same normalized files for each eligible candidate. Randomize presentation for two independent reviewers, hide model IDs and compare to the original person and garment. Record disagreement as unresolved. Require separate identity and garment judgements including neckline, sleeves, print, colour, occlusion and extra anatomy. Assess the original catalogue separately as a control.

Per profile record one final outcome per predeclared pair, including failures and timeouts. Measure elapsed time through display or terminal failure, reconcile all billable attempts and include them in the accepted-output cost. The offline scorer rejects duplicate or unexpected rows, suppresses acceptance for missing reviews and suppresses cost when billing is unknown. Validate end-to-end p95 on representative devices and report sample counts by slice before promotion. A changed identity or invented product detail disqualifies the affected image. No sample size or release threshold inferred from these fixtures.
