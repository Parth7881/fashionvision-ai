# Fashion Vision AI · Product 001

**25 December 2026 · [Master production architecture](architecture/production/README.md) · [Landscape map](architecture/production/map.html) · [Release gates](architecture/production/GATES.md)**

All eight delivery parts share this target baseline. Existing local behaviour remains governed by the actual API and implementation. Release is on hold. The seven chapters below are subsystem references.

**Earlier review · 13 December 2026.** The target design now spans the three clients, shared service, AI and release checks. The verified baseline is a local database, first fitting API and [Flutter client logic](mobile/README.md), plus separate camera experiments. Production clients, live identity, protected sharing, automatic measurements and a renderer still require implementation or evidence.

## Read the design in seven parts

Pehle [ek fitting ka poora flow](architecture/01-system.md) dekho. Phir jis product par kaam hai, uska section padho. Existing API aur proposed changes ka difference Part 06 mein hai.

**Ek example.** Store mein M size ki ek hi shirt bachi hai. Windows software se staff uska tag receive karta hai. App mein shopper shirt chunta hai aur measurement deta hai. Backend brand ke chart aur available stock ko check karta hai. Matching trouser mile toh app use suggestion batati hai. Size confirm na ho toh uski wajah dikhti hai.

Agar shopper private QR chunta hai, proposed design mein store phone par photos ya item details nahi aati. Dono phones par code match karne ke baad shopper apne account mein visit save karta hai. Shirt bik jaaye toh ghar par wahi look kholne par sold out dikhega. Windows software ko khula rakhne ki zaroorat nahi hogi.

| Part | Question it answers |
| --- | --- |
| [01 · System and one fitting](architecture/01-system.md) | How do the three installations share stock, a fitting, a result and a visit? |
| [02 · Android](architecture/02-android.md) | What does each of the nine pages do, including interruption and recovery? |
| [03 · Windows](architecture/03-windows.md) | Who can import, approve, receive, sell or return a piece across the ten proposed pages? |
| [04 · Private website and QR](architecture/04-website.md) | Which of the four proposed pages handles claiming, approval, expiry, saving and deletion? |
| [05 · AI and fit](architecture/05-ai.md) | Which inputs support a size and how will we test measurements, ranking and try-on independently? |
| [06 · Contracts and data](architecture/06-contracts.md) | Which 32 local operations exist and what changes are proposed for service boundaries, privacy and recovery? |
| [07 · Release checks](architecture/07-verification.md) | What to implement first, how to detect regressions and how to restore the service? |

The sections below give the product overview. For local behaviour use the [local OpenAPI contract](backend/openapi.json) and implementation. [Manual fitting v2](backend/MANUAL_V2.md) covers nine local device operations. For proposed private sharing and session lifetimes use Parts 04 and 06. Targets remain reviewable. Test results apply only to their stated scope.

## 1. What we are building

A shopper should be able to answer three questions on a store phone: **What could I wear, which available size should I try, and how do I find this exact garment?** The store supplies the garments. The shopper sees them on their own photo when a try-on is ready. They can keep the shortlist private and reopen it at home. Store staff manage stock separately on Windows.

**Pehla milestone:** Ek store ek shirt publish karta hai aur stock receive karta hai. Shopper phone par Formal → Shirt choose karta hai. System us shirt ka suitable size aur available matching trouser dikhata hai. Agar fit unclear ho, app batati hai ki kaunsi measurement chahiye. Ye journey fictitious stock se laptop par test ho sakti hai. Asli fit ko tape aur actual try-on se check karna hoga.

**Product decisions** come from the [build plan](PLANS.md), [store and shopper rules](catalog/design-decisions.yaml) and [category vocabulary](catalog/categories.yaml). Android first, the nine mobile pages, two capture views, private QR and connected store account are the design inputs. Visual theme and detailed UI composition remain with the owner. Framework choices, endpoints, job scheduling and internal expiry defaults below are engineering proposals.

### Ready for design and development

The proposed count is **23 reusable pages** across three clients. One page can contain multiple steps, such as entering and verifying an OTP. Changing the category, account branch, garment or loading state reuses a page. The backend has no separate customer UI.

| Client | Page map | First integration to prove |
|---|---|---|
| Android app | 9 pages in section 3 | On the owner's **vivo V60e**, a single enrolled device can start and finish two independent fittings. |
| Staff Windows software | 10 proposed pages in section 7 | Publishing a variant and receiving a physical piece makes it eligible on the enrolled phone. Selling the last piece removes it from the next recommendation. |
| Personal QR website | 4 proposed pages in section 7 | A shopper claims a list and opens it again from home after the store device has ended the fitting. |

These maps cover user journeys and responsibility boundaries. [The database foundation](database/README.md) and [the first API implementation](backend/README.md) passed [local integration tests](backend/TEST_RESULTS.md). Remaining work includes live sign-in and device enrolment, later feature migrations and client testing. Prototype screens in the output folder are historical examples.

## 2. System and deployment

```mermaid
flowchart LR
    Phone["Store phone · Flutter + native Android capture"]
    Staff["Staff Windows app · Tauri + React"]
    Web["Personal phone · React website"]
    Auth["Verified sign-in"]
    API["FastAPI · store access, catalogue, fit, ranking, private sharing"]
    DB[("PostgreSQL · inventory, sessions, shortlist, jobs")]
    Files[("Private object storage · documents and approved media")]
    Worker["Python worker · imports and preview jobs"]
    Phone -->|Scoped device session| API
    Staff -->|Staff session| API
    Web -->|Claim then personal account| API
    Auth -->|Verified identity| API
    API --> DB
    API --> Files
    Worker --> DB
    Worker --> Files
    Phone -. One-time QR .-> Web
```

| Choice | Where it runs and why |
|---|---|
| Flutter/Dart with a Kotlin camera module | Android shopper app. One native CameraX session owns the preview, image analysis and still capture. Flutter displays the preview and receives pose status, quality and capture events through a platform bridge. The native module handles frames in memory and drops stale analysis frames. Keep the capture provider replaceable for a future integrated mirror. [Flutter platform channels](https://docs.flutter.dev/platform-integration/platform-channels) · [CameraX image analysis](https://developer.android.com/media/camera/camerax/analyze) |
| Python, FastAPI and one separate worker process | A single backend codebase owns identity checks, product rules and transactions. Lightweight recommendation queries run in the API. Durable document imports and try-on jobs run in a worker. Start with a PostgreSQL job table to avoid an additional queue service. Additional GPU workers can use the same job interface. [FastAPI background-work guidance](https://fastapi.tiangolo.com/tutorial/background-tasks/) |
| PostgreSQL, Supabase Auth and private object storage | PostgreSQL stores scoped records and inventory history. Files live in private buckets. Supabase is proposed for verified email sign-in. The API authorizes each private file read. Keep sensitive tables behind the API and apply grants and row-level policies to exposed data. Privileged credentials stay on the server. [Email OTP](https://supabase.com/docs/guides/auth/auth-email-passwordless) · [Row-level security](https://supabase.com/docs/guides/database/postgres/row-level-security) · [Private buckets](https://supabase.com/docs/guides/storage/buckets/fundamentals) |
| TypeScript + React for the personal site and staff views, Tauri for Windows | Separate builds and permissions. The customer opens an HTTPS link in their browser. Staff install a Windows package. Reuse API types and validation where appropriate. Test the signed installer and its WebView prerequisite on a clean PC, including update and uninstall. [Tauri Windows installers](https://v2.tauri.app/distribute/windows-installer/) |

**Why this arrangement.** A laptop-only server would make the customer's saved website depend on the store laptop being awake and reachable. Sending every live camera frame to a cloud service would make positioning depend on the network and expose more images. Choose local pose guidance, a reachable backend for shared state, and asynchronous rendering. During development a single laptop can run the minimal API, database and a simulated worker, or use a remote development database. Use a physical Android phone for camera tests rather than relying on an emulator. Hosting, mail delivery, signing and GPU costs need measurement before deployment. The local pose and size-rule path needs no paid AI API key.

## 3. The nine mobile pages

Page IDs define behaviour for future UI work. Page 9 is entered from Page 1. Men, Women, the six categories and Western reuse Pages 2 and 3. Countdown, rotation, loading failures, permission requests, OTP entry and an empty shortlist are states within these pages.

| # | Page | Behaviour, transitions and recovery |
|---|---|---|
| 1 | Home | Show Men and Women. Before device enrolment both are disabled and Login opens 9. A valid enrolled device enables both and shows the small Logout action. Staff confirmation protects logout and branch changes. Finish a shopper session to return here with store access intact. |
| 2 | Category | Use the chosen collection. Offer Casual & Outing, Formal Wear, Traditional & Festive, Party & Wedding, Sports & Activewear, Home & Nightwear and the Western style shortcut. A garment may be both formal and Western with one stock identity. Back returns to 1. |
| 3 | Garment | Resolve the chosen collection, category/style and catalogue types. **Full set is last** in every category. Selecting a new category clears stale garment and fit selections. Show an empty-category state when stock has no eligible items. Back returns to 2. |
| 4 | Capture | Offer optional waist input for a sized bottom, including one in a set or an optional companion. Explain photo use before capture. Choose front or rear camera and press Start once. For preview only, take one checked front still after 3–2–1 and continue. A separately consented measurement trial follows this sequence. Red outline → reliable framing and scale → green → 3–2–1 → front still → turn in place → green side outline → automatic side still. Loss of alignment pauses/resets the countdown or side trigger. Permission denied, multiple people, unreadable tape or lost pose get actionable guidance. A lens switch invalidates the capture pair. |
| 5 | Analysis | Full-screen garment animation while fit and catalogue ranking run. Ordinary navigation waits during active processing. Transition when the shortlist job actually completes. Use a reduced-motion equivalent. Timeout, lost connection or job failure ends the wait and offers retry or exit. A slow preview can continue independently. |
| 6 | Display choice | After ranking, ask whether to show results on the store phone. Yes opens 7. No opens 8. An empty shortlist offers category change or finish without issuing an empty QR. |
| 7 | On-screen results | Up to ten distinct eligible looks, swipeable, with a small QR. Show the shopper wearing the chosen garments when ready. Keep item numbers off the photo. Put the requested item's name and size guidance beside it. Below, show each piece, role, size, item code, availability and approved supplier details. Point to an added companion with **“This is suggested for you”**. Maintain a text label for that arrow. |
| 8 | Private QR | Show a larger QR and Fashion Vision background. Keep photos, sizes and product details off the shared screen. Offer reissue on expiry while the fitting is active. Finish clears the shared device. |
| 9 | Store login and setup | Staff sign up or sign in with their verified account, also usable in Software 2. Resolve membership server-side. Auto-select a single store or ask for an authorised branch. Enrol this phone, exchange staff access for a restricted device session, then return to 1. Permission failure leaves the entry choices locked. |

**Privacy meanings.** Agreeing to capture, showing the image on a shared screen and saving a shortlist to a personal account are three separate actions. Pressing No on Page 6 still permits the private QR flow. Present capture and preview use before Start, including whether images leave the phone. Let a shopper who declines photography leave or browse the catalogue with manual sizing, with on-body preview unavailable.

**Client state and camera recovery.** Keep device enrolment separate from a short-lived fitting. Flutter owns route, selection, fit input and the current fitting revision. Kotlin owns the CameraX session and emits camera, pose and capture events for that revision. Reject a late callback from an old revision after Back, Finish, lens change or a new shopper. Release the camera on backgrounding. On resume, check permission and alignment again. Fetch a completed recommendation only for the same verified active fitting after affirmative display consent. Backgrounding results or losing continuity requires closure before reuse. An interrupted capture with uncertain camera position restarts both views.

**First phone check.** Use the vivo V60e as the initial test device. With a fixed stand, check preview orientation, front-camera mirroring, tape legibility, autofocus, lighting, both lenses and repeated front/side pairs. Calibrate the active lens separately. Compare manual and photographic inputs through the same size rules. Record the actual image resolution, timing, memory and temperature behaviour across repeated fittings. A green outline indicates capture readiness. Fit accuracy needs its own evidence.

## 4. Catalogue, measurements and inventory

| Data input | Development evidence | How it enters the product |
|---|---|---|
| Store catalogue and brand charts | [Current import pack](output/data/open-garment-catalogue/README.md) has 5 shirt styles/colours with 20 variants and 13 trouser styles/colours with 89 variants. All 109 variant keys are distinct. The [independent variant map](output/data/development-variant-map.csv) supplies no real store quantity. | Staff upload supplier files. A store receives or creates piece tags separately. A new upload changes the store catalogue without retraining a model. |
| Document extraction references | [Five supplier reference PDFs and expected measurements](output/data/garment-pdf-references/SOURCES.md). [Brand-size and colour workbook](output/data/FashionVision-brand-size-and-colour.xlsx). | Use expected values outside the parser. Hold out whole supplier layouts. Add a scanned page and an authorised women's garment with matching full photo and chart. Mark synthetic free-size, sold-out and paired examples as test fixtures. |
| Capture and fit validation | Needed during the build: consenting front/side pairs, a station and lens profile, independent tape measurements with defined landmarks, brand/style/size tried, preference and actual fit. Record repeat captures, clothing looseness and lighting. | Keep evaluation people and images separate from shoppers' operational data. One owner trial verifies the path. Use held-out people, styles and brands to measure generalisation. BodyM provides paired silhouettes and measurements under CC BY-NC 4.0. Treat it as a published research reference pending applicable rights for the intended use. [BodyM registry](https://registry.opendata.aws/bodym/) · [Research paper](https://arxiv.org/abs/2210.05667) |
| Ranking, colour and previews | Start with store-approved labels, visible garment colours, category combinations, fitter review and explicit colour preferences. Obtain authorised example pairs showing person, exact garment and expected appearance for preview evaluation. | Later log impressions with rank, saves, try-ons, sales and returns separately. Include explicit feedback and unanswered feedback as separate states. Use fresh, permissioned outcomes for any future learning-to-rank training. |

**Import pipeline.** Upload → hash and stage → read digital PDF text, tables and page regions → OCR scanned pages → match the record text to the target garment and its chart → normalise units → staff review → atomically publish a catalogue revision. Use Python CSV and openpyxl for structured sheets. Start with pdfplumber for digital PDFs and Tesseract for scans. Compare Docling on difficult tables using the same answer key. Retain page/sheet, source cell or crop, original label, units, measurement basis, chart revision and uncertainties. Unsupported files retain their original for review. OCR output, model guesses and supplier content are untrusted data. [Docling supported documents](https://docling-project.github.io/docling/usage/supported_formats/)

For a supplier-model photo with both a shirt and trousers, the text of the supplier record identifies the sale item. Save the original and the reviewed visible garment region. Use clean product images directly. For a worn garment, begin with staff-selected boxes or masks. Meta SAM 2 is a candidate for box/point-assisted segmentation. An operator can correct the result. A hidden hem, folded item, uncertain variant or mixed-up table stays in review until resolved. A size chart on its own creates a reference chart. [SAM 2 repository and checkpoints](https://github.com/facebookresearch/sam2)

**Worked example.** In the local OWND! record `ownd-7756109873265`, label **32** has **81.5 cm fit-to body waist**, **80 cm garment inseam** and **108 cm garment outseam**. Store those as three different dimensions. An import produces a draft variant. Once approved and received into inventory, it can participate in ranking. Printing another copy of the same supplier PDF cannot create a second pair of trousers. [Source rows](output/data/open-garment-catalogue/variants.csv)

## 5. Measurement, colour and recommendation decisions

**13 December 2026 · Target flow.** Build a body profile before assigning any brand size. Query eligible variants in the selected store and compare each style's compatible measurements. Separate fit-supported variants from ambiguous ones before colour and outfit ranking. Map inventory units to variants, then to distinct style and colour choices. Render only shortlisted looks. Record reasons for exclusions and keep a failed preview independent of the recommendation. See the [evidence and proposed tests](PROJECT_MEMORY/work/2026-12-13-102-fit-and-try-on.md). The local API implements only the first manual shirt and trouser case.

For tops compare chest or bust girth, shoulder width, relevant sleeve and torso lengths. Bottoms require compatible waist level, hip or seat, thigh and leg measurements. Keep rise, stretch and intended hem position with the cut. A neck-to-waist observation needs a documented relationship to the intended garment hem. Match the same anatomical landmarks. Keep uncertainty per dimension. Do not silently convert an unsupported landmark into a match.

| Task | Initial method and limits |
|---|---|
| Pose and capture quality | Start with pretrained MediaPipe Pose Landmarker Lite on Android. Benchmark Full if Lite loses critical landmarks. Use head/feet framing, landmark visibility and pose stability, and a separate check for multiple people. Use a person mask where supported. Distinguish front and side orientation. Use the unmirrored, correctly oriented camera coordinates for measurement. The 33 landmarks are a posture signal. [Google Pose Landmarker](https://developers.google.com/edge/mediapipe/solutions/vision/pose_landmarker) |
| Height and circumference | OpenCV handles lens correction, tape-region geometry and silhouettes. Calibrate each physical lens with fixed zoom, camera height, station floor line and two identifiable marks at a known distance. Recheck the vertical tape and scale in both captures. Reject mismatched lens/position or obscured head/feet. Estimate head-to-floor height in the calibrated standing plane. As a candidate for chest/waist, compare front width and side depth at matched anatomical levels and evaluate an elliptical cross-section baseline. Clothing, body shape and depth offset introduce error. Enable a photo-derived size only where held-out measurement and fit tests support it. [OpenCV camera model](https://docs.opencv.org/4.x/d9/d0c/group__calib3d.html) |
| Brand and size | Start with deterministic chart rules. Preserve label system, units, landmark endpoints, flat width versus circumference, garment versus body and wearing ease. A body chart can directly supply a fit range. A finished garment dimension needs a compatible body measurement and an approved fit allowance. If chart endpoints or ease are unknown, mark fit uncertain or request one measurement. Preserve competing adjacent sizes where data cannot distinguish them. |
| Colour | Use approved catalogue labels and calibrated garment regions, convert to Lab and cluster the visible pixels for main and accent colours. Preserve both colours and pattern when useful. Optional shopper colour sampling needs diffuse neutral light, a neutral reference, usable exposure and permission. If the colour sample fails, use stated preferences. Evaluate which colours the shopper likes with explicit feedback. Skin tone alone cannot establish preference. [OpenCV colour conversions](https://docs.opencv.org/4.x/de/d25/imgproc_color_conversions.html) |
| Suggestion model | Use a reproducible rules baseline in Python. Filter by current store, approved publication, confirmed stock, selected collection/category/style and garment role. Within eligible items, order by supported fit, explicit preferences, outfit compatibility and colour preferences. Use a stable variant key for ties and deduplicate by requested style/colour. Keep fit uncertainty visible. Allow fewer than ten and explain no matches. Store the rules version and per-item reasons. Future learned ranking must improve held-out relevance against this baseline. [Google's Rules of ML](https://developers.google.com/machine-learning/guides/rules-of-ml/) |
| Virtual try-on | Queue a preview for the exact shortlisted variant(s) on the shopper. FASHN VTON v1.5 is an evaluation candidate for tops, bottoms and one-pieces. Its published VTON weights have an Apache-2.0 label. The default pipeline loads a separate human parser with upstream research/evaluation-only terms. A customer-facing renderer needs a permitted complete dependency chain or a contracted alternative. Full outfits, layered traditional garments, identity, hue and pattern fidelity need separate checks. A photorealistic image cannot verify fit. [Model card](https://huggingface.co/fashn-ai/fashn-vton-1.5) · [Actual pipeline](https://github.com/fashn-AI/fashn-vton-1.5/blob/main/src/fashn_vton/pipeline.py) · [Parser](https://huggingface.co/fashn-ai/fashn-human-parser) · [Upstream terms](https://raw.githubusercontent.com/NVlabs/SegFormer/master/LICENSE) |

**Waist priority.** “Pant size on your label” = 32 requests that label in its applicable sizing system. If all matching pieces are sold, report unavailable. “Measured waist” accepts inches or cm and uses the compatible chart for each brand. A shopper entry takes precedence over any photo. Skip may attempt a calibrated estimate and label it estimated. While that estimator is unvalidated or when evidence is weak, offer manual entry or fit unconfirmed. A supplier-declared one-size piece can appear without input. Exclude a known waist outside its published range from fit matches. When the range or waist is unknown show fit unconfirmed. Stretch fabric sold in several sizes follows the sized-item rule.

**Outfit composition.** If the shopper asks for a shirt, rank shirts first and add a compatible trouser from the same store when available. Reverse the roles for trousers. Optional companions can use existing waist input or a labelled estimate, or show fit unconfirmed. Missing companion or unknown companion size cannot suppress an otherwise eligible primary shirt. A Full set result requires all necessary pieces to be available and is identified as a packaged SKU or separate pieces. One-piece outfits have their own category rules. A supplier-model photograph can never create an invented companion SKU. Persist `requested`, `suggested` or `set` on each displayed piece. Preserve those roles on the website.

**When the chart cannot pick one size.** Each look piece stores a style/colour ID, eligible variant IDs with labels and fit evidence, a fit status, and an optional resolved variant ID. Resolve that ID for a supported single match or an explicit shopper selection. Keep adjacent sizes as candidates and preserve how the choice was made. The results table and QR record carry the same candidates. Refresh stock per candidate and attach each item code to the size it actually identifies. A stable sort orders the choices without picking a size for the shopper. A same-style/colour thumbnail or appearance preview may use a documented representative image while the label says “size unconfirmed”. A size-specific preview requires a resolved variant.

**Appearance and accuracy evidence.** Flickd publicly describes a two-photo, store-catalogue try-on journey. It informs the shopper flow. Its public description does not establish the private model, training data or tape-measure accuracy for this setup. Made With ML's evaluation code supplies a useful holdout/slice pattern. Use clothing looseness, phone/lens, garment, lighting and fit range as our slices. Its text-classification dataset is unrelated to garment fitting. [Flickd's retail product](https://www.flickd.in/products/smart-mirror) · [Made With ML evaluation code](https://github.com/GokuMohandas/Made-With-ML/blob/main/madewithml/evaluate.py)

## 6. Data ownership, APIs and recovery

**Implementation checkpoint, 12 December 2026.** [OpenAPI v1](backend/openapi.json) covers the first 14 paths, including the manual fitting, stock operations and private shortlist. The table below also describes later routes. Device enrolment, account issuance, imports, feedback, image jobs and account deletion have no live v1 endpoint yet. The local API uses server-issued test sessions. The first fitting uses a hash of the relevant published variant revisions for the catalogue version.

| Stored records | Identity and invariants |
|---|---|
| Store, membership, device | Account ID ↔ authorised store IDs and roles. Mobile installation has its own revocable credential in OS-secure storage. Staff and shoppers have separate access scopes. Validate store membership/device status server-side on each sensitive operation. |
| Source document, import, style/colour, variant, measurement, asset | Scope every record by store. Record supplier and external identifiers with provenance. A variant has a stable internal ID and can have a supplier SKU, shopper-facing item code and several approved measurements. Missing or conflicting identifiers go to review. Catalogue publication is versioned. |
| Stock piece and inventory event | Each physical item has a unique store piece tag and a variant. Receiving makes it available. A checkout changes an available piece to sold once. A return references the sale and can restore availability after inspection. A repeated request returns its original outcome. An item code in the details table identifies the product/variant, while a piece tag identifies the physical item at checkout. |
| Fitting session, measurement observation, shortlist, look, look item | A fitting belongs to a device/store. Record input source (shopper label, manual cm, photo estimate), uncertainty, station/lens profile and algorithm version. A shortlist records stable ordered look IDs and the catalogue revision, size guidance, roles and reasons used at ranking time. Current stock is resolved again on display and later visits. |
| QR claim, account shortlist, preview job and feedback | A high-entropy single-use token identifies a shortlist. Only its digest is stored. Each claim has an expiry and personal-browser binding. A saved shortlist belongs to its verified shopper account. A preview belongs to a specific fitting, look, garment versions and model revision. Feedback is optional and carries its own event type. |

| API contract, proposed | Caller and outcome |
|---|---|
| `POST /devices/challenge`, `POST /devices/enrol`, `POST /devices/{id}/revoke` | [Local v2 setup](backend/README.md#android-installation-proof) requires the active branch owner and a signed challenge. Matching live retries within the challenge window return the same grant. An owner uses a branch session to revoke. Phones can browse and fit. Catalogue or stock writes require staff permissions. |
| `POST /devices/renew/challenge`, `POST /devices/renew` | [Device renewal](backend/README.md#device-session-renewal) rotates the current bearer with the same installation key inside a fixed deadline. Fitting clocks remain independent. |
| `POST /imports`, `GET /imports/{id}`, `POST /imports/{id}/publish` | Staff upload, review and publish. Deduplicate file ingestion per store and supplier. A corrected document creates a revision. Publish and its catalogue-version increment commit together. Staff clients can poll job progress. |
| `POST /stock/receipts`, `POST /sales`, `POST /returns` | Staff transactions require an idempotency key. Bind it to operation, store and payload. Lock or conditionally change the piece in one database transaction, append the ledger event and persist the result. Two checkouts of the last piece yield exactly one sale. [PostgreSQL locking](https://www.postgresql.org/docs/current/explicit-locking.html) |
| `GET /catalogue`, `POST /fittings`, `POST /fittings/{id}/recommendations`, `GET /fittings/{id}/shortlist` | Derive the store from device credentials. Validate selection and session ownership. Return a consistent stock and catalogue snapshot, ordered pieces, fit reasons and preview status. Reusing the same request and capture version returns the same operation. A changed selection creates a new revision. |
| `POST /shortlists/{id}/handoff`, `POST /claims`, `POST /claims/complete`, `GET /me/shortlists/{id}` | Issue QR on Yes or No. Opening the link or browser prefetch does not consume it. Explicit claim compares server time and atomically reserves once within 60 seconds. In v2, the approved browser can view temporarily without an account. A verified account and save consent are required for durable history. Enforce exactly one owner. Reissue revokes an old unclaimed token. Previously saved results remain accessible after QR expiry. |
| `POST /fittings/{id}/finish`, `POST /feedback` | End fitting, revoke unclaimed handoffs, clear device-local customer state. In v2, cancel unapproved reservations. Preserve only approved unexpired reservations and completed saves. Record explicit feedback separately from purchases. Store staff can view permitted aggregates. |

**Capture-to-preview handoff.** The device sends selection, manual input, quality flags and source-labelled measurement observations with a capture revision. If the shopper agreed to preview generation, request short-lived, write-only upload targets only for the necessary view. Start with one authorized front image. Keep the measurement pair local by default. Verify the uploaded type, size and ownership before scheduling a render. Pose guidance stays local. The ranker can run with measurements alone. The backend resolves the ordered variant IDs for the shortlist when queuing jobs. Private-only display never needs device access to look details. Make the first look available as soon as its image is ready. A rejected upload, unsupported garment or unavailable renderer leaves the verified product data readable. Never display an unrelated catalogue model as the shopper.

**First-store setup and logout.** A verified account with no membership can explicitly create its first workspace. Save workspace creation and installation enrolment idempotently. Another account joins an existing store through an authorised invitation. On shop-phone logout, staff reauthenticate, outstanding local captures are cleared and the installation credential is revoked. Revocation and store changes take effect before the next authenticated operation. Personal shoppers never need the store password.

**Worked response for resolved sizes.** A formal shirt look carries the requested shirt's variant ID, its size and customer-facing code, plus the available suggested trouser's variant ID and its own fit status. Unresolved pieces carry the candidates defined in section 5. The same look ID drives the on-body render, the details table and the QR website. If that trouser sells before the shopper opens the link at home, keep the historical look and mark the trouser sold out. A new fitting reads the latest stock. Preserve the shopper's chosen colour and SKU.

**Jobs, sync and offline behaviour.** Queue import and preview jobs transactionally, with a unique work key, attempt count, lease expiry and bounded retries. Workers acknowledge success only after the output is stored. Reclaim expired leases and deduplicate outputs. Prioritise the first look over later looks. Report pending, ready, unavailable and retryable errors. Set an operational timeout after measuring real devices. Reconnect by fetching the current store revision and outstanding jobs. Offline catalogue browsing or a staff draft may use labelled cached data. Require an online authoritative transaction for checkout, fresh availability or QR issuance. Unavailable preview rendering leaves product details and private handoff usable.

**Privacy and operations.** Restrict raw captures to the fitting and any authorised preview job. Avoid saving live camera frames or writing them to the phone gallery. Use random private object keys and a gateway that checks each media read. Protect the claim landing page from token leakage through logs, analytics and referrers. Keep sensitive values and photos out of telemetry. Proposed prototype defaults are 10 minutes for an already-reserved browser claim and at most 24 hours of retry storage for consented raw captures, with earlier deletion when jobs finish or a session is abandoned and has no valid claim. Store only the chosen previews and shortlist for an account. Provide deletion and job cancellation. Final retention, operator access and pilot consent wording are owner decisions before real use. Check cross-store/customer isolation, revoked devices, backups, restoration and stock-event reconciliation.

## 7. Staff software and customer website

### Windows staff software · 10 proposed pages

Use Tauri to package a React and TypeScript application. Staff sign in once per authorised session. A branch change clears the old branch's data and refreshes access. API permissions apply independently of which controls are visible. A single owner can perform all roles at the development store. Proposed permission groups are owner, catalogue editor and cashier. Keep staff assignment and publication privileges configurable.

| ID | Page | Entry, actions and outcome |
|---|---|---|
| S01 | Sign in and store setup | Verify staff, create or select an authorised workspace and open S02. Handle invitation and account recovery here. |
| S02 | Store overview | Show branch, recently published stock, pending reviews and sales totals. Open the relevant workflow from each status. |
| S03 | Import documents | Upload PDF, CSV or XLSX. Show processing and retry state for each import. A duplicate opens the existing batch. Open S04 for review. |
| S04 | Review and publish | Compare source text, selected garment image, measurements and units. Correct draft errors, flag incomplete records or publish an approved revision to S05. |
| S05 | Catalogue and size charts | Find a style, colour or SKU. Inspect its size chart and source revision. Send corrections through review. Open S06 to receive physical stock. |
| S06 | Stock and piece tags | Receive, identify and count pieces by variant. Reprint an existing tag without increasing quantity. Confirm live stock after the server accepts the transaction. |
| S07 | Checkout | Scan piece tags, optionally link an identified fitting, then confirm a sale. On a network interruption, retrieve the previous transaction result before retrying. |
| S08 | Sales and returns | Find the original sale and specific piece. Record the return once. Restock after inspection or keep the piece unavailable. |
| S09 | Analytics | Filter by store and period. Report sessions, impressions, observed try-ons, linked purchases, returns and explicit ratings with sample counts. |
| S10 | Staff, devices and store settings | Owner manages authorised roles, linked phones and branch settings. Revoke lost phones, replace devices and review important changes. |

First stock flows through S01 → S02 → S03 → S04 → S05 → S06. After that, the store phone can recommend confirmed available variants. S07 and S08 update the same stock ledger. S09 reads committed events. Checkout here means recording the sale and inventory change. Payment processing, invoicing and integration with an existing store POS require a separate scope decision before checkout implementation.

### Customer website · 4 proposed pages

Use an independent mobile-first React and TypeScript build served over HTTPS. Supabase Auth is the proposed email verification provider. FastAPI owns claim state, shortlist access, live availability and private media authorization. The personal customer account stays independent of the staff role.

| ID | Page | Entry, actions and outcome |
|---|---|---|
| W01 | Open and claim | Scan the QR and explicitly claim within 60 seconds. Show expired, reissued and already-claimed states here. Link preview requests cannot consume a claim. |
| W02 | Sign in or create account | Optionally verify the email OTP. Resume the reserved claim after sign-in. A signed-in shopper confirms the account before saving and may opt into auto-save. An ordinary returning login opens W04. |
| W03 | Guest or saved looks | Show Register and Login at the bottom for guests. Open one authorized visit in a single column. Display the shopper's preview when ready, garment roles, size evidence, item codes and current stock. Pending previews, retries and sold-out garments remain states of the same visit. |
| W04 | My visits and account | List the verified shopper's saved visits. Open a visit in W03, edit notes, manage auto-save, delete a saved list, sign out or resume account access through W02. |

First visit follows W01 → W03 after phone approval. W02 is optional for saving. Home access follows W02 → W04 → W03, skipping authentication when a verified session is valid. Persist only after verified completion with consent. Clear cached private responses on sign-out. A second browser or account must never inherit a previous shopper's images. v1 already lists saved visits for the signed-in shopper. Add owner-scoped deletion in v2. Deletion must revoke access and cancel outstanding image jobs before removing stored assets.

**Intended-shopper protection.** A first scanner could be a bystander. The [v2 handoff proposal](architecture/04-website.md) requires explicit approval on the originating store phone after the shopper compares the displayed code on both devices. This applies to every private visit. Reserve within 60 seconds. Approval precedes Finish. Verified personal sign-in and explicit confirmation can follow Finish within the reservation deadline. Validate usability and confirm this interaction with the owner before pilot. Local v1 does not enforce it.

**Availability at home.** The website must work from home on mobile data while the store phone and Windows app are closed. A saved shortlist preserves the choices made during a visit. The API rechecks current stock whenever the shopper reopens it.

**What creates an analytics event.** Record a shared-screen impression only when Page 7 actually displays a look, and a private impression only when that account views it. Record a physical try-on when staff mark the piece as tried during an identified fitting. Keep render completion as a separate event. For purchase attribution, staff can attach a sale to the still-active fitting with shopper agreement, or the shopper can present a fresh, purpose-bound checkout reference from their saved list. The server validates the store and matches actual sold variants to look items. A sale without an explicit link still counts in total sales. An unobserved try-on is unknown. Aggregate the two display channels separately and use the same event ID on retries.

## 8. Delivery order and remaining engineering work

Start with the smallest backend needed by the mobile app. The first runnable journey uses an external catalogue and simulated inventory, then a real phone. Define the QR handoff contract alongside the app so the other two clients can integrate independently.

| Build order | Deliverable and verification |
|---|---|
| 1 · Laptop first | Implement the external catalogue reader, explicit development stock receipts, fit rule and pairing rule. Exercise one available requested formal shirt with a companion, the reverse request, Full set, a sold-out companion, one-size and zero results. Check the OWND! row above, 32 label versus body waist, manual priority and missing chart units. Fixture inventory must stay isolated from production. |
| 2 · Real Android capture | Build the nine-page flow against a development backend. Start with manual measurements, add real camera/lens calibration and the two-view estimator behind a switch. Verify red/green transitions, a single Start, denial/retry, skip, baggy clothes and no second shopper inheriting local data. |
| 3 · Staff app | Replace fixture import/receipts with reviewed publication and physical stock transactions. Test a previously unseen PDF layout, duplicate and corrected uploads, current-store updates, cross-branch isolation, an interrupted sale, double scan, return and installer on a clean PC. |
| 4 · Private website | Issue and claim from a second phone. Test both display choices, two simultaneous claims, expiry, refresh, OTP after the 60 seconds, reissue, finish and reopening on another network through the personal account. |
| Parallel feasibility work · After representative captures exist | Compare measurement estimates with independent tape and try-ons, and benchmark one licensed renderer on target hardware. Promote supported categories only after evidence. Run a first-look and ten-look queue test, capture latency and memory, and review face, body, pattern, colour and garment integrity. |

**First test with a known answer.** The real Dennison shirts in the pack supply graded garment dimensions. Without a compatible body range or approved wearing ease, expect fit unconfirmed even for a shopper with a manually measured chest. For a positive software test, use a separate, explicitly synthetic store and shirt with invented body-chest bands S = 90–95 cm and M = 96–101 cm. Receive one M and one suitable trouser, enter 98 cm and expect the shirt M first, with the trouser marked suggested. Sell the last M and repeat: the same shopper must no longer receive that M. These example bands belong only to the test data. A real brand's fit remains a physical validation question.

**What can count as evidence.** For fit, record absolute centimetre error by dimension, repeated-scan variability, recommendation coverage, rate of uncertain sizes and agreement with the shopper's tried-on size, reported by slice with sample counts. Compare the same chart rules using hand versus photo measurements. For ranking, measure valid in-stock results, role correctness and relevance from independent judgement. For operational tests, cross-store disclosures, duplicate sales or duplicate claims are failures. A preview image can pass visual review while the size estimate fails. Label those outcomes separately. Numerical fit/latency release targets should follow the baseline and the owner’s tolerance for a wrong confident size.

Track the previously discussed first-look target of 30 seconds separately from time to a ranked shortlist and time to all previews. Measure each from the last accepted capture, with cold and warm runs. Record the median, 95th percentile and failure count on named hardware. Treat the target as a design goal until measured. The proposed commercial release needs an approved on-body renderer for the garment types marketed as supporting try-on. Development fixtures can exercise integration while that decision is open.

**Who does what next.** Codex can build and test milestone 1 with the existing files, record actual versus expected results and document unresolved chart fields. When capture is ready, the owner supplies a phone, stable stand, visible tape and an actual try-on for the first supervised comparison. Confirm the replacement laptop's dedicated GPU model/VRAM separately from system RAM before choosing a renderer. New store stock, a paid model account and a final UI theme are unnecessary for the first laptop test. Developer-only GitHub and Hugging Face tools can check source and model revisions. They run outside the shopper's app. [GitHub MCP](https://github.com/github/github-mcp-server) · [Hugging Face MCP](https://huggingface.co/docs/hub/agents-mcp)
