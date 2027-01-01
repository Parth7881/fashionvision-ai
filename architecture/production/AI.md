# AI and computer vision lifecycle
[Master](README.md) · [Synthetic preview checks](../../preview_lab/README.md) · [Earlier algorithms](../05-ai.md) · [Fit service](../../backend/fashion_api/camera.py) · [Trial evidence](../../PROJECT_MEMORY/work/2026-12-25-688-software.md)

## 2 · Preserve measurement authority

CameraX rear stream in the supervised flavour → rotate and crop exactly once using sensor metadata → bounded latest-frame analyzer → on-device pose and silhouette → independent quality checks → two stable front and two stable side observations → integer transport → approved station and range matching. Always close ImageProxy, clear temporary buffers and ignore obsolete attempt IDs. Keep the actual Java bridge compatible with Flutter. A general front camera remains a separate capability requiring its own validation. Never add a gallery or preview upload to this channel.

| Decision | Inputs and controls | Unsupported outcome |
|---|---|---|
| Capture | One consenting adult, fixed portrait mount, light and contrast, full body, arms clear, fresh side alignment, 60 s limit | Stop, explain pose or quality issue, no partial rank |
| Scale | Reference plane, known separation, supported lens profile and uncertainty. Assess torso plane independently at chest and waist across both views | No metric output for unsupported station. The paired rail stays lab-only |
| Sections | Cross-view site agreement, intact silhouette, no merged arms, repeated widths within the existing 6 mm stability rule | Reject inconsistent pairs. A landmark fraction alone cannot prove anatomical placement |
| Transport | source two_view_v1, revision, station, front and side each two [chest, waist] pairs in 0.1 mm units | Reject unknown keys, partial or unstable samples. No client size, confidence override or inferred station approval |
| Geometry | For parallel planes corrected span = apparent span × lens-to-body distance / lens-to-reference distance. Compute ellipse circumference for all four pairings with bounded survey and rounding error | No correction from a guessed body gap. A changing side distance invalidates a fixed profile |
| Fit | Backend verifies body chart, exact source units, review scope, complete interval containment, unique eligible size and current stock | Omit unsupported camera advice. Keep label match separate from measured chart match |

Current 1% survey bound, 10 mm scale limit and experimental 10 mm allowance are internal filters. They do not establish overall accuracy. A valid station string proves neither location nor subject alignment. The optional [instrumented service](../../backend/STATION.md) checks an installation revision, lens, build, expiry and independent registered surface pairs. Its hardware driver and calibration are unverified. Keep unattended operation blocked. A wall-only setup lacks the independent observations required by this contract. The release owner must independently verify reference uncertainty. No extrapolation from synthetic error or “Both views detected”.

## 3 · Virtual try-on

**First supported unit** is one authorized frontal still and one fully visible exact upper garment. Expand to bottoms, layered garments, dresses, complex patterns and full sets independently. Until validated, a full set shows separate original images and explicitly identifies any unrendered item. Never silently substitute a similar colour, SKU or garment. Preserve fitted clothing and allow declining photography.

1. Accept a new preview consent and an opt-in still. Enforce declared decode bounds before processing, verify bytes, strip metadata, normalize orientation and colour profile, reject extra people, large occlusions, unsupported categories or absent asset rights. Do not retain face embeddings.
2. Resolve ranked edition and garment asset server-side. Record a manifest of digest, asset version, pose/crop transform, model and parser revisions, adapter version, parameters, seed when supported and policy version. No raw content in logs. Private requests enqueue through the service without exposing IDs to Android.
3. Adapter input is an opaque job identity, approved person and garment handles, category, output bounds and deadline. Operations submit, reconcile, retrieve and erase. Model endpoints and parameters are server allowlisted. Provider sees minimum bytes and no names, store codes, credentials or body profile.
4. Result can be pending, ready, rejected, unknown provider outcome or unavailable. Decode in quarantine. Check expected dimensions, body and garment coverage, wrong person, extra limbs, conspicuous colour, logo or text alteration and changes outside the intended region. Automated scores require calibration against blinded human labels. Critical uncertainty falls back to originals. Label every generated image as an illustrative preview.
5. Render one current look first. Require an explicit authorized viewer request for every additional look within quota and lifetime. Do not render on prefetch. Use [the A.1 colour and structure checks](ADDENDUM.md). Show catalogue results independently. A hidden, removed or superseded item cannot start a fresh job. At delivery check current viewer, edition, permission and stock. Mark changed availability without regenerating prior history.

### Fenced worker protocol

```mermaid
stateDiagram-v2
 [*] --> Queued
 Queued --> Leased: claim and increment fence
 Leased --> Submitted: approved intent recorded
 Submitted --> Unknown: acknowledgement lost
 Unknown --> Submitted: reconcile same request
 Unknown --> Failed: deadline or no reconciliation
 Submitted --> Review: bytes quarantined
 Review --> Ready: current authority and fence
 Review --> Failed: quality rejection
 Leased --> Retry: transient failure before submission
 Retry --> Queued: attempt budget remains
 Ready --> Revoked: withdraw
 Revoked --> Purged: cleanup confirmed
```

Cancellation applies from **every** live state. Use a unique keyed fingerprint over branch, visit, revision, ordered assets, look, purpose, epoch and model settings. Acquire a due row with FOR UPDATE SKIP LOCKED. Persist lease owner, attempt, fence and expiry, commit, then perform I/O. Recheck consent, budget and lease immediately before dispatch. Persist intent before calling the provider. On crash after intent, reconcile even if no provider ID returned. Never blindly pay again. Renew only matching unexpired fences. Retry pre-submit failures at most twice within the original deadline. An expired submission cannot be treated as unsubmitted.

Commit output pointer, charge reconciliation and completion event atomically only if fence, lease, epoch, approved grant, active revision or saved scope, and tombstone checks still hold. Delete losing objects by exact generation. A stale worker may submit cleanup evidence but never publish. Require authenticated callbacks, deduplicated by provider event ID, or use polling. Cleanup has independent priority and retry policy.

### Model selection and rights

[Offline comparison](../../preview_lab/MODEL_REVIEW.md) adds stable FASHN v1.6 as the first trial candidate. Recheck Google retirement before testing. No live model metrics or release approval.

Compare [FASHN Try-On Max](https://docs.fashn.ai/api-reference/tryon-max) and [Google Virtual Try-On](https://docs.cloud.google.com/gemini/platform/models/capabilities/generate-virtual-try-on-images) with the same approved pairs and a catalogue-only control. Verify current availability, price, region, retention, deletion and acceptable use first. A self-hosted FASHN pipeline is a study alternative only. Review upstream weights, parsing, segmentation, training provenance, output rights and dependency licences separately. No active provider or unapproved network fallback. Prefer catalogue-only if any hard gate is unknown.

## 4 · Reproducible outfit selection

The [local pilot](../../backend/OUTFITS.md) now supports manual and camera requests behind independent client and server flags. Keep the fit version unchanged and record the ranking version separately. Store exclusions apply to both orders. Active reads recheck the review version. Saved reads guard against subsequent exclusions. Compare against held-out shopper choices before activation.

Read one branch snapshot. Hard filter collection, category, allowed style, exact requested type, compatible editions and availability. For each style and colour resolve sizes before scoring. A camera suggestion needs supported evidence. Preserve manual missing-evidence semantics. Full set needs both eligible members. Compose independently scored companions with shirt or trousers. Never promote a suggested piece into a requested one. Deduplicate by ordered role and edition identities.

Initial target order is lexicographic, highest first for supported fit, explicit preferences, approved compatibility, then opted-in colour preference. Break ties by ascending stable variant IDs. Missing preference is neutral. No skin or demographic inference. Return at most ten looks, no padding. Preserve rule version, snapshot digest, label basis, excluded reasons and tie keys for reproducibility without storing raw measurements. A learned reranker may reorder eligible results only, in shadow first. Compare to current deterministic cycling on the same frozen candidates. Do not use a generative model for prices, counts or sizes.

## Data and ML operations

- Maintain a rights ledger for each source and permitted purpose. No production captures, conversations, supplier PDFs or personal feedback enter training by default. Public does not imply licensed. Dataset manifests bind content hashes, annotation definitions, reviewer disagreement, consent scope and expiry. Reject missing lineage and near-duplicates crossing splits.
- Split by connected groups of participant, garment family and capture sequence before augmenting. Hold out stores and time windows for transfer. Preserve a locked evaluation set. Stratify by device, lighting, occlusion, garment category, pattern and size range. Record missing slices. Random row splitting leaks repeated people or products.
- Compare simple baselines first. Train only after permission, sufficient examples and a defined improvement target. Registry entry includes data and code versions, environment lock, weights digest, preprocessing, metrics by slice, licence record, intended use, failures and rollback artefact. Validate converted mobile models against reference outputs on supported chips. Pin compatible app, model, preprocessing and rules together.
- For measurement report signed bias, MAE, p95 absolute error and coverage separately per site. For fit report correct, too tight, too loose, no advice and unmatched. For preview use independent assessment of identity, colour, shape, print and defects plus failure rate, p95 wait and billed cost per accepted output including failures. For ranking track first-choice acceptance and Recall@K among eligible items, unavailable rate and comparisons against baseline. Never count a generated result as a purchase.
- Evaluate first attempts separately, record all refusals and use participant-level uncertainty intervals. Approve slice-specific thresholds and sample plan before unlocking labels. Monitor input quality, refusal and disagreement drift by build. Pause a drifting capability, investigate and replay the locked suite. No automatic retraining or promotion from production clicks.
