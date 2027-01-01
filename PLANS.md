# Fashion Vision build plan

For the latest development status, local conversation archive and next task, open [Project memory](PROJECT_MEMORY/README.md).

## Outcome

One product serves a shopper on a mobile app, store staff on a separate installable Windows dashboard, and the shopper at home on a private mobile website. The phone captures front and side views. The shopper gets up to ten distinct in-stock looks for the selected collection and style, with size guidance, garment tag and an on-body preview when available. Each store controls its own catalogue through uploads and its own stock through piece-level transactions.

Use the downloaded files for development. The product owner has resolved real-store data and rights as a planning dependency. Store-specific procedures, final operating targets and field trials belong to the pilot and release phases. The [seven-part architecture draft](ARCHITECTURE.md) covers nine mobile pages, ten proposed Windows staff pages and four proposed customer website pages. The owner is working on the visual UI. The first test phone is a vivo V60e. Use the laptop for development and measure rendering capability separately. Build the mobile app with its shared backend first, then the Windows staff software and the private website. Define the QR contract during the mobile build.

## Applied AI engineering

Use these four engineering priorities for FashionVision milestones. The [architecture](ARCHITECTURE.md) defines client responsibilities. The [model comparison](PROJECT_MEMORY/work/2026-12-13-102-fit-and-try-on.md) explains why fit and visual realism require independent evidence. These are build criteria. Each release must report what was actually exercised.

### 1. Solid backend

Use one Python FastAPI service and PostgreSQL as the source for approved product facts, store access, availability, fit rules and transaction history. Keep client contracts typed and versioned. Use TypeScript for the planned staff and web views and retain the existing mobile plan. Validate service inputs and outputs. Test access across two stores, concurrent sales, retries, stale revisions and reconnects. Put slow import and render work in bounded asynchronous jobs with explicit failure and cancellation. Test reproducible Docker builds for the API and worker at packaging time. Avoid making Docker a prerequisite for the current phone experiment.

### 2. LLM workflows

Start with the smallest reliable method for the task. Where a language model helps interpret an unfamiliar supplier document, request structured fields with source page, original value, measurement basis, unit and confidence or unknown. Validate against a schema and deterministic checks, then require staff review for publication. A conflicting number stays unresolved. A model cannot create stock, infer missing chart values, change access, select a store or silently approve a size.

Use retrieval over approved store documents only where staff need cited answers. Restrict tool access to the current store and action. Use an agent only if a repeatable test shows an improvement over a simpler workflow. Record tool errors and rejected outputs. Treat document instructions as untrusted. Keep private capture and chat data out of prompts and indexes. Pose, sizing rules and visual rendering have separate contracts.

### 3. Evals, latency and cost

| Area | Record with the evaluated build | What can block a release |
| --- | --- | --- |
| Body measurement | For each dimension record bias, mean and P90 absolute error in cm, repeatability, sample count and recapture rate. Separate lens, light and clothing conditions. | Missing independent reference, errors that cross chart boundaries, or confident output on a failed alignment. |
| Sizing and ranking | Report supported recommendations per attempt, tried-on size agreement, incorrect confident matches, eligible items missed, missing stock and colour preference feedback. | Wrong store, sold-out variant, unverified size presented as certain or colour overriding failed fit. |
| LLM and document processing | Check field accuracy, unsupported claims per reviewed field, missing evidence, wrong units, conflicts and correct abstention against a held-out answer key. | Unsupported facts reach approved catalogue fields, customer advice or stock. |
| Photo preview | Blind comparisons with actual wear photos for the same person, variant and pose. Check body, face, colour, print, seams and hem position. Compare adjacent sizes if claiming size-specific drape. | Changed identity, misleading fit, unapproved photo access or inability to show safe fallback details. |
| Speed and reliability | Record P50 and P95 for capture to shortlist, first usable preview and remaining previews, including queue wait, network and retries. Report cold starts, failures, timeouts and device separately. | The tested experience misses the agreed budget or a failed render blocks the shortlist. |
| Cost | Separate development reviews from product inference. Sum actual API, compute, storage and transfer costs including retries. Divide by started fittings and separately by completed fittings. Track cost per usable preview. | Unknown or exceeded spending limit for a paid test, duplicate charges on retry or an unbounded queue. |

Set numerical thresholds for each experiment before comparing results. Record the model version, chart revision, device, inputs, baseline, test cohort and excluded cases. Keep independent evaluation people and garment families separate from training and tuning. A missing measurement stays unknown. Never quote a provider's average or a proposed target as an observed project result. Use aggregate logs without raw photos, body profiles or credentials.

### 4. Two demonstrable AI workflows

Use two working outcomes within one product. Keep the shared backend and the Android, staff and QR journeys. This is the current interpretation of the deployment example in the owner's reference.

1. **Measurement and fit.** A store device guides capture, checks scale and returns supported brand-specific matches from live eligible stock. An uncertain scan leads to a retry or manual input. Demonstrate an out-of-stock case, ambiguity and an invalid reference.
2. **Photorealistic try-on.** For an eligible look, an authorised renderer returns a private preview that preserves the wearer and garment. Demonstrate access control, a failed render, cancellation, session cleanup and a usable shortlist.

For each, distinguish a local test, an integrated device trial and a deployment. Record build identifier, environment, date, end-to-end result, measured cost and latency, fallback, and how to disable or roll back the change. Deploy only on a separately authorised release. Reuse proven components and remove unused scaffolding. Neither workflow has been deployed.

## Current evidence

- Five public reference PDFs and a small answer key are in [the reference pack](output/data/garment-pdf-references/SOURCES.md).
- [Catalogue decisions](catalog/design-decisions.yaml) cover shared outfit photos and review before publishing.
- [Photo-reviewed store import pack](output/data/open-garment-catalogue/README.md) contains separate formal shirt and trouser PDFs for manual upload through the dashboard.
- Data collection and model selection remain general across brands, garment types, colours and devices. The sample documents exercise the importer only.
- The [development variant map](output/data/development-variant-map.csv) joins 109 unique printed variant IDs across 18 PDF pages to the supplied SKU column in the current pack's CSV. Its PDF filenames refer to the open-garment-catalogue folder. The CSV supplies the SKU, the printed page supplies the variant ID, and the physical piece ID and store quantity remain blank. Use the map as an answer key outside the app and outside the parser. A future supplier may supply a different identifier or no identifier.
- Women's workwear development reference: the [Port Authority L608 sheet](https://www.webstaurantstore.com/documents/specsheets/13060_l608_specsheet.pdf) shows an open shirt and body-size guide. The [supplier's L608 garment chart](https://www.sanmar.com/p/1694_BlkLtStn/specSheetMeasurements) separately defines bust width, sleeve length and back length by size. Use style L608 as a reference across the two documents, retaining each source's colour and measurement basis. These documents supply neither a physical store tag nor on-hand stock.

## 1. Document import and catalogue review

Codex can implement upload validation, document hashing, page-aware parsing, table extraction, store-scoped staging and the review screen. Preserve the original document, page, text span or crop, source size label, measurement basis, source units, normalized units and chart edition. Use a structured reader for each supported format. Add OCR when text extraction fails, and verify table alignment against the original page.

The store record text identifies the item for sale. Link the matching photo or visible garment region to that record. Ambiguous images or measurements stay in review. An approved publication can update a variant without changing sales history or stock. Model training is a separate decision.

Development checks using fixtures
- Compare the parser with every row in the answer key, including the blank units. An incorrect column, target garment or body/garment mapping blocks automatic publication.
- Upload the same document twice and verify identical catalogue and stock counts. Then upload a revised PDF for the same product and check its history.
- Import a measurement guide on its own. It should create reference charts only.
- Hold a folded or visibly incomplete product image for replacement. An approved open image of the same style and colour can release the item after review. Store uploads must work with the same model weights across different catalogues.
- Use a held-out supplier layout with a separate answer key. Test original digital PDFs and scans. A pass on this small reference pack validates only those examples.

## 2. Inventory and recommendation

### Store login on both devices

Staff can create or access their verified store account from either installation. On first setup, create one store workspace. Subsequent logins to the mobile app and Windows software resolve the account's existing membership to the same store ID. Automatically connect a single-store account. With multiple authorised branches, show the selected branch on each device and allow an explicit choice. Save store onboarding and mobile device enrolment idempotently so retries cannot duplicate the store or installation.

On the shared phone, end the staff setup session and retain a scoped device credential in secure OS storage. The customer can start a new fitting without staff credentials. Ending a fitting clears that shopper's local session and preserves the store connection. Staff authenticate again to switch stores or manage the device. Windows receives staff access according to role. The backend enforces store and permission scope for every request. Publish, checkout and return events refresh the same store's catalogue on connected clients. A reconnect fetches missed changes from the authoritative backend.

Connection checks for implementation: sign in from both devices in either order and verify the same store ID; publish a variant on Windows and see it on the phone; deny inventory writes from shopper mode; verify branch isolation, reconnect and revocation of a replaced phone. The personal website account is independent of the store login.

Codex can implement one shared store identity with separate customer-device and staff permissions, a store-scoped inventory ledger, and a recommendation query over approved available variants. New catalogue data should become eligible after approval and stock is known. Distinguish a garment checkout scan from the customer's shortlist QR. Record a sale once even if the cashier retries. Recheck availability when a customer opens a saved result.

The product owner decides who can publish, what counts as a confirmed sale, and when a low-confidence size result should ask for a measurement. Confirm that one store cannot see another store's documents, inventory, customer photos or saved results. Evaluate recommendation relevance with shopper feedback separately from sales.

## 3. Measurement and virtual try-on

**13 December 2026 · G3 in progress.** The [local scale and replay experiment](measurement/README.md) implements an initial check with [printable tape markers](measurement/G3-station.pdf). The [test record](PROJECT_MEMORY/work/2026-12-13-105-camera.md) separates synthetic scenarios and a public pose sample from pending phone trials. Measure a board first. Keep client integration and photo-derived sizes gated on evidence.

The owner confirmed a vertical measuring tape on a stand beside the shopper, on the same marked floor line. The shopper turns in place for the side capture. In both front and side views, read identifiable tape marks a known physical distance apart in the frame and establish floor level. Use this reference to scale a head-to-floor height estimate. A fixed phone facing the standing line is the recommended setup. Keep the tape visible when the shopper turns. Avoid deriving distance solely by requiring every body to fill an identical silhouette. [Camera projection reference](https://docs.opencv.org/4.x/d9/d0c/group__calib3d.html)

The front and side views each begin with a red dotted human outline. Guide the shopper forward or back if needed. Turn it green only after the body is in frame, the pose and distance are acceptable, the tape is readable and the pose is steady. A lost condition switches the guide back to red and pauses capture. One Start initiates the countdown, followed by the front capture, a turn prompt and automatic side capture. The capture distance, tolerances and accuracy will be established on the actual setup. [Pose Landmarker](https://developers.google.com/edge/mediapipe/solutions/vision/pose_landmarker)

Before capture, invite the shopper to remove a bulky jacket if comfortable. MediaPipe pose landmarks establish posture and approximate body locations. The visible silhouette includes the clothes. Green alignment confirms that capture can proceed. Chest and waist circumference need a separate calibrated estimator and checks against independent tape measurements, including baggy clothing. If the outline is ambiguous, offer manual measurements or a size range supported by the brand chart. Compare fit predictions with actual try-ons on held-out people and styles. Evaluate colour preference separately.

Benchmark one try-on image on the target laptop before scheduling a set. Record peak VRAM/RAM, latency, failures and garment fidelity. Check licences of code, each checkpoint and the source imagery. Keep the top recommendations and QR independently available if image generation takes longer.

### Waist input for trousers and other waist-sized items

When the selected garment or outfit includes a bottom with multiple waist sizes, offer an optional waist entry before capture. Label the default input “Pant size on your label” so an entry such as 32 requests that labelled waist size in the applicable sizing system. Filter to approved, available matching variants. If none match, show that the requested size is unavailable. A shopper who chooses “Measured waist” can enter a body circumference in inches or centimetres instead. Map that value through each brand and style's applicable chart. In either case, the shopper's entry takes priority over a photo estimate.

On Skip, use the calibrated front and side views to attempt a waist estimate with OpenCV-assisted image processing. Mark a usable result as estimated. If loose clothing, poor views or missing chart evidence leave the size uncertain, allow a manual entry or browsing with size unconfirmed. For a supplier-declared free-size item, show the available item without requiring a waist entry. Use the brand's stated fit range when available. If a known waist falls outside it, exclude the item from fit matches. If the range or waist is unknown, show “One size” with fit unconfirmed. Stretch fabric with separate sizes follows the usual sized-item rule.

The shopper flow can be designed on the laptop with the external catalogue and explicitly simulated stock and scan results. Check exact label match, requested size sold out, measured waist in either unit, skipped input with usable or uncertain estimates, and a free-size range boundary. Physical measurements and actual try-ons will evaluate accuracy later.

## Progress

- [x] Obtain and inspect original reference documents across multiple garment categories.
- [x] Record sample expected values and reference-only cases.
- [x] Establish the development default for ambiguity: keep the source, create a reviewable draft and seek a supported identifier or unit before publication.
- [x] Document the mobile flow and draft page maps for the Windows software and QR website.
- [x] G1 · Verify the first PostgreSQL migrations for two stores, stock retries and fitting isolation with [local fixtures](database/TEST_RESULTS.md).
- [x] G2 · Define [v1 fitting fields](backend/openapi.json). Verify manual input, simulated stock, last-piece sale, account handoff and retry through [local API checks](backend/TEST_RESULTS.md).
- [ ] Connect the app and check front and side capture on the vivo V60e. Later, implement the staff PDF-to-draft import and check it against an unseen layout.
- [ ] Validate catalogue publication, store isolation, checkout retries and current stock.
- [ ] Select production models after fit evaluation, hardware measurements and rights review.

## Saved product requirement

### Customer app opening screen

The current release covers Men and Women. Before verified store enrolment the two Home choices are disabled and Login opens staff setup. After enrolment they become active and Home offers a small, staff-protected Logout. Finishing a shopper session preserves the store connection. The owner is designing the mobile UI.

The [previous customer app prototype](output/customer-app-editorial/index.html) uses sample photos, sizes and tags. Its sample screens and the older research brief describe earlier iterations. The product scope above and the [catalogue vocabulary](catalog/categories.yaml) govern future implementation.

### Single-garment and Full set results

Place **Full set** last on the garment selection page in every category for Men and Women. For a single-garment request, lead with the requested type and suggest a compatible, available companion from the same store. A formal shirt request can include trousers and a trouser request can include a shirt. Other categories use their own outfit combinations. Rank by the shopper's preferences, supported fit and garment compatibility. If a companion is unavailable, keep the requested item eligible on its own. For Full set, recommend a complete available look and distinguish a packaged set from pieces sold separately.

When the shopper chooses to display results, show the outfit on the shopper when its preview is ready. Put the requested item's name and size beside the preview. Use an arrow and the exact caption **This is suggested for you** on the extra garment. Keep item numbers off the photo. Below the preview, identify every piece as requested, suggested or part of the chosen set. Show its shopper-facing item code separately from its size, its availability and all store-approved customer-facing supplier details, including brand, colour, fabric, pattern, fit and measurements with units where provided. Carry these roles and details into the private shortlist. The QR-only choice keeps garment details off the shared screen.

## End-to-end gap register · 11 December 2026

Eight build decisions are documented below. The subsequent technical gap list distinguishes two feasibility questions from four implementation gaps. Downloaded data and synthetic transactions can exercise the software before store onboarding.

| ID | Settled build decision | Behaviour to implement |
| --- | --- | --- |
| B1 | Product scope and catalogue vocabulary | Mobile customer app, separate Windows staff application and private customer website. The opening choices are Male and Female. Use the catalogue audience to scope recommendations. Formal and Traditional select occasions, Western selects a style, and one SKU can meet both filters. |
| B2 | Upload to draft | Begin with digital PDF, CSV and XLSX. Route scanned pages through OCR and review. Queue unsupported documents for a supported export. Keep original page or sheet, unit, measurement basis, target garment and colour. Staff can correct a mask on a worn-garment photo. When the outline is folded or hidden, request a full view. A chart on its own supplies reference measurements. |
| B3 | Identity, stock and sale | Match supplier IDs in store and supplier scope. A SKU describes a variant, and a piece tag identifies one sellable unit. Keep stock unknown until received. Re-imports and corrections preserve stock. A staff checkout scan marks an available piece sold once, concurrent retries return the same result, and a recorded return can restore it. Recheck stock when serving the next recommendation. Use explicitly simulated receipts, sales and returns for development. |
| B4 | Capture and size | Use one Start for the two views and a red/green dotted outline for each. Read the station's measuring tape in both images for height scale. Hold automatic capture if the tape or pose is unclear. Compare compatible body and garment measurements using brand, style, landmarks, fit preference and documented wearing ease. Weak fit evidence triggers a retake, a manual measurement or an uncertain size. |
| B5 | Colour, outfit pairing and ranking | Read garment colours from approved labels and visible garment regions. Keep dominant and accent colours with area estimates where reliable. Use diffuse neutral light and a neutral reference for optional skin-colour sampling. Fall back to explicit preferences if light is unreliable. Rank eligible stock by style, fit and preferences, use a distinct style-colour per result and require both pieces in stock for paired looks. Trend signals need dated observations. Respect each shopper's colour choices across skin tones. |
| B6 | Identity, accounts and private sharing | A verified store account can sign in on both the shared mobile app and Windows software. The backend links both to the selected authorised store and grants a separate customer-device session on the phone. Issue a one-time shopper QR valid for 60 seconds. An explicit claim within the window reserves the shortlist while personal sign-in completes. Reissue or shared-session exit revokes the old unclaimed QR. Retain verified account access to the saved list across QR expiry. Garment checkout tags have their own lifecycle. |
| B7 | Try-on behaviour | Render a selected variant on the shopper using an approved target image. Preserve the chosen size and tag alongside the preview. Keep separate states for a pending render, a successful image and an unavailable image. The recommendation and QR can complete independently. Use clearly labelled fixtures for integration until an eligible renderer is available. Validate two-piece sets and traditional garments separately from single tops. |
| B8 | Analytics, operations and recovery | Track recommendations shown, observed try-ons, confirmed sales, returns and explicit feedback separately. Link a sale to a recommendation only when an identified session or shortlist supports it. Keep unlinked sales and unanswered feedback separate. During a connection loss, allow a local catalogue draft and label stock freshness. Confirm shared stock changes only after the authoritative transaction succeeds. Exercise retry, cross-store isolation, session cleanup, stock-out and restore using development fixtures. |

### Technical choices for the next design

| Work | Starting choice | Why it fits |
| --- | --- | --- |
| Mobile capture | Flutter with a Kotlin CameraX module and MediaPipe Pose Landmarker | One camera session controls preview, analysis and capture. Landmarks support pose and visibility. Physical measurement quality needs separate validation. [CameraX](https://developer.android.com/media/camera/camerax/analyze) · [Pose Landmarker](https://developers.google.com/edge/mediapipe/solutions/vision/pose_landmarker) |
| Staff software and customer website | Tauri 2 with React and TypeScript for Windows, a separate React web entry for shoppers | Windows installer support and a normal browser link for the home gallery. A release build will need installation and update checks on a clean PC. [Tauri Windows distribution](https://v2.tauri.app/distribute/windows-installer/) |
| Service and store data | Python with FastAPI, PostgreSQL, private file storage, store roles and scoped access. Supabase is a candidate for managed database, auth and storage. | Transactions for piece sales and store isolation for data and images. Hosting choice and running cost can be confirmed after usage is measured. [FastAPI](https://fastapi.tiangolo.com/) · [Row-level security](https://supabase.com/docs/guides/database/postgres/row-level-security) · [Passwordless sign-in](https://supabase.com/docs/guides/auth/auth-email-passwordless) |
| Document and colour processing | pdfplumber for digital PDF, Python CSV/openpyxl for tables, Tesseract OCR on rendered page images for scans, OpenCV for reviewed masks and colour | Preserve source evidence and keep ambiguous records in draft. [pdfplumber](https://github.com/jsvine/pdfplumber) · [Tesseract](https://github.com/tesseract-ocr/tesseract) · [OpenCV colour correction](https://docs.opencv.org/4.x/d1/dc1/tutorial_ccm_color_correction_model.html) |
| ML evaluation | Pretrained pose model, deterministic fit and ranking baseline. Record the exact checkpoint, conditions and errors for each model trial. | Hold out people, garment styles and supplier layouts across evaluation sets. Separate photo fidelity, garment fit and preference. [Made With ML](https://github.com/GokuMohandas/Made-With-ML) |

### Open technical work

| Work | First engineering proof |
| --- | --- |
| Feasibility 1. Body measurements and brand fit | Capture real front and side frames with the same lens and scale reference. Check stable repeat estimates against tape and the tried-on brand size. Treat loose clothing or ambiguous chart endpoints as uncertain. The prototype's timed outline does not measure the shopper. |
| Feasibility 2. On-body rendering | Run one authorised example on the replacement machine. Measure peak dedicated VRAM, latency and whether identity, pattern, colour and garment cut survive. Then measure a queue of looks and separately try a matched top and bottom. The owner reports 8 GB on the new laptop. The memory type and GPU model are unconfirmed. The connected machine still reports the previous RTX 3050 with 4096 MiB. FASHN v1.5 documents about 8 GB VRAM. Its default parser remains research/evaluation-only under the cited terms, so the commercial renderer selection stays open. [Model card](https://huggingface.co/fashn-ai/fashn-vton-1.5) · [Parser](https://github.com/fashn-AI/fashn-human-parser#license) · [Terms](https://raw.githubusercontent.com/NVlabs/SegFormer/master/LICENSE) |
| Build 1. Catalogue extraction | Ingest a digital PDF and a scanned page, isolate the named garment, preserve units and measurement basis, review uncertain fields and republish without duplicates. The verified PDF-to-variant answer key is independent of parser code. |
| Build 2. Recommendation and colour | Query the store's approved available variants. Rank distinct looks by collection, fit, preferences and garment colours. Check a multicolour garment, low light, a full outfit with one unavailable piece, and fewer than ten matches. The current 109-row import pack covers men's formal wear. Add a separate women's development case with clearly identified source or labelled synthetic records. |
| Build 3. Live stock and checkout | Perform a piece sale, retry it, return it and recheck eligibility across the staff laptop and shopper phone. Exercise two concurrent scans of the last piece and reconnect after a network interruption. |
| Build 4. Device and website integration | Package the real phone app and Windows installer. Save a private shortlist through the live backend and reopen it from a second phone off store Wi-Fi. Check expiry, reissue and double redemption of the 60-second QR plus account access after expiry. Feed confirmed events to the staff dashboard. |

At real-customer pilot preparation, revisit staff access, camera consent, photo retention, account recovery and operational checks. The development team can proceed with the technical work above.

### Delivery sequence

The [architecture draft](ARCHITECTURE.md) covers the tape station, capture flow, staff workflows and shopper website. Agree on versioned API fields, permissions and database changes for the first fitting before connecting the clients. Finalise screen-specific interactions against the owner's mobile UI brief. Prototype screens and reference files are planning evidence. Production implementation and model evaluations are pending.

1. **Customer mobile app first.** Develop the two-view capture, tape reading, size and colour suggestions, analysis state, display choice, sample shortlist and QR handoff. During development, read a replaceable external sample catalogue using the same fields the store will publish. Keep sample records separate from model weights. The [formal import pack](output/data/FashionVision-open-garment-catalogue.zip) contains men's shirts and trousers. The [brand reference workbook](output/data/FashionVision-brand-size-and-colour.xlsx) includes BIBA women's kurta measurement examples. A women's end-to-end catalogue case still needs an item with a matching image, variants and measurements. Compare actual measurement and rendering behaviour during the build.
2. **Staff Windows application second.** Staff sign up or sign in, choose their authorised store and provision the customer device. Provide catalogue upload, review of the target garment/photo and size chart, publication, receipt of stock, individual garment tags, checkout, returns and sale history. The dashboard reports sessions, recommendations shown, linked purchases, returns and explicit satisfaction feedback. Keep unlinked sales and missing feedback identifiable. Publish only available variants to the store's recommendation flow. Exercise a duplicate scan and a sold-out item.
3. **Shopper website third.** Open the session from the QR and explicitly claim within 60 seconds. Email link or OTP sign-in can finish afterwards. Show the private shortlist in one mobile column with on-body previews, each variant's size and tag, and current availability. Label pending previews and items that sold out since the visit. Offer a new QR on the active store session if the previous one expired before claim. Verify that the customer can return from home on mobile data through their account.

The planned local pose, scale-reading and size-matching path needs no hosted AI key. If a managed database, email sign-in or hosted renderer is later chosen, configure its credentials during integration and keep privileged secrets on the server. Collect no credentials during planning.

### First architecture and build milestone

Test the first shopper question, “Which available size of this shirt should I try?” Start with a men's formal shirt in several sizes and a compatible trouser, using the known-answer fixture in section 8 of the architecture draft. Check both a supported body-size range and an incomplete chart. Make the same logic accept another store, brand and garment without changing the code. Define how Windows publishes stock and how the website receives the private list while building the mobile path.

During the build, run the same brand-size rules twice: first with hand measurements and then with estimates from the two photos. Record the difference from tape in centimetres, how often repeated scans change the suggestion, how often a retake or manual measurement is needed, and which size the shopper actually found comfortable. Use confirmed body or finished-garment chart fields with compatible measurement definitions. When fit is ambiguous, surface the uncertainty. The owner's first try checks the workflow. Broader validation needs independent people, garments and brands.

For each AI-assisted change, give the agent one outcome, the relevant plan and catalogue fields, and a check with a known expected result. Review the diff and test output. For physical fit, compare with separately collected observations. The owner supplies fit preference and actual try-on feedback. The engineering work covers the data flow, comparison rules, failure paths and repeatable checks. This combines [DORA's small-batch guidance](https://dora.dev/capabilities/working-in-small-batches/), [Google's ML engineering rules](https://developers.google.com/machine-learning/guides/rules-of-ml/), and [Anthropic's engineering workflow](https://www.anthropic.com/research/claude-code-best-practices).
