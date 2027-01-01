# Fashion Vision AI · Production architecture
**Baseline A · 25 December 2026 · 8 product parts · target design · release HOLD**

**25 December · [A.1 decisions](ADDENDUM.md)** govern on-demand preview admission, colour QA, importer permissions and private indexing. Release remains on hold.

A shopper should be able to find a garment the branch can actually sell, know what evidence supports its size, and take the result home privately. The store can keep selling if every generative model is disabled. A private shopper can reopen a saved visit while both store clients are off.

This is the decision layer over [the product map](../../ARCHITECTURE.md) and the seven subsystem documents. For the current executable API use [OpenAPI](../../backend/openapi.json). For future behaviour use this baseline and the linked detail designs. Future routes, thresholds, infrastructure and tests below are specifications unless [evidence](EVIDENCE.md) says otherwise. No production data, weights, account changes or live deployment.

**Read by responsibility** · [Failure review](REVIEW.md) · [Interface and data contracts](CONTRACTS.md) · [Measurement, rendering and ranking](AI.md) · [Security, scale and deployment](OPERATIONS.md) · [Release matrix](GATES.md) · [Source selection](SOURCES.md) · [Reproducible analysis](EVIDENCE.md)

## Ownership and cut lines

| # | Product boundary | What exists | Target owner and next deliverable | Safe degradation |
|---|---|---|---|---|
| 1 | [Android 1–9](../02-android.md) | Enrolled Flutter pilot, manual path, opt-in camera trial | Mobile engineering. Add capability negotiation and purpose-specific preview UX behind a flag | No camera by default. Clear on interruption, locked Home on lost authority |
| 2 | [Measurement and fit](../05-ai.md) | Local spans, supervised endpoint and manual chart rules. Pose success reported | CV and fit owners. Preserve station separation. Validate depth and garment evidence last | Give an honest unknown, or let the shopper choose the existing manual path |
| 3 | Virtual try-on | [Supervised service and Flutter replay](../../backend/PREVIEW.md) local only | [Offline model review](../../preview_lab/MODEL_REVIEW.md). [Flat tee checks](../../preview_lab/GARMENTS.md). Production inputs and independent review still required. External evaluation on hold | Approved catalogue image, or unavailable |
| 4 | Outfit ranking | [Opt-in API and Flutter pilot](../../backend/OUTFITS.md) with reviewed pairs | Verify held-out shopper relevance before rollout | Baseline or fewer looks, including zero |
| 5 | [Windows S01–S10](../03-windows.md) | [Existing staff flow](../../staff/README.md) in local Chromium with a simulated issuer, native build open | Store tools. Signed Tauri client, evidence review, checkout and recovery | Read-only stale banner, draft retained, no offline sale |
| 6 | Inventory sync | Local PostgreSQL receipt, sale, return and chart checks | Data platform. Add transactional changes, cursors, reconciliation and POS adapter | Refresh from ledger, deny unverified availability |
| 7 | [Private website W01–W04](../04-website.md) | Development claim contract and design tests | Web and identity. Approved guest flow, optional account and deletion | Deny access, offer replacement from live device |
| 8 | [Verification and release](../07-verification.md) | Local verification, proposed rollout | Release owner. Staging, observability, field evaluation, recovery drill and sign-off | Disable feature or roll back compatible binaries |

## C4 container view

```mermaid
flowchart LR
 subgraph Store
  A[1 Android Flutter + native camera]
  S[5 Windows Tauri + React]
 end
 B[7 Personal browser]
 A -. one use QR .-> B
 A --> E[HTTPS ingress]
 S --> E
 B --> E
 E --> API[FastAPI modular service]
 API --> ID[Identity issuer verification]
 API --> FIT[2 Fit policy]
 FIT --> R[4 Deterministic ranker]
 API --> DB[(6 PostgreSQL primary)]
 API --> O[(Private assets)]
 W[Worker pools] -->|lease and commit| DB
 W --> O
 W --> V[3 Isolated preview adapter]
 W --> I[Isolated import parser]
 W --> D[Cleanup and change relay]
 API --> M[8 Redacted observability]
 W --> M
```

The API owns the request transaction. Fit and ranking are in-process modules using one consistent stock and chart snapshot. Workers use narrowly granted database functions. No store client talks to SQL, runs arbitrary server commands or selects the renderer endpoint. Browser uses same-origin API. Public ingress exposes no database, dashboards, worker ports or object listing.

**Topology decision.** Start with one region, managed PostgreSQL primary and standby across failure zones, private object storage, stateless API replicas and separately scalable CPU, cleanup and optional GPU workers. Separate processes for imports and photo processing. Start with Postgres jobs and outbox. Avoid distributed transactions, a mandatory broker, vector database or Kubernetes until measured pressure warrants their operating cost. If sustained worker polling harms checkout after indexing and batching, relay the same outbox to a broker and preserve the consumer deduplication contract. No active-active stock writers. [Deployment detail](OPERATIONS.md).

## A complete fitting

```mermaid
sequenceDiagram
 participant S as Staff
 participant A as Android
 participant P as API and ledger
 participant W as Preview worker
 participant B as Personal browser
 S->>P: Review edition, publish, receive tagged pieces
 A->>P: Enrolled device starts branch visit
 A->>P: Manual observations OR supervised spans
 P->>P: Fit policy, eligible stock, rank and snapshot
 P-->>A: Count and versions only
 opt Separate preview consent and approved upload
 P->>W: Lease for the first eligible look
 W->>P: Fenced result or failure
 end
 A->>P: Set display choice for this revision
 alt Shared
 P-->>A: Rechecked details, optional approved preview
 else Private
 P-->>A: Handoff surface only
 end
 A-->>B: Opaque QR
 B->>P: Explicit reserve
 A->>P: Approve matching challenge
 B->>P: Temporary view, optionally authenticate and save
 A->>P: Finish and clear
 S->>P: Sell actual scanned tags once
 B->>P: Reopen saved history with refreshed stock or delete
```

The QR also works from shared results. Approval can precede finishing even when account save happens later. If no looks exist, skip rendering and handoff. A sale needs no QR. Payment processing and a smart mirror are outside this release.

## Critical paths

1. **Start.** Verify staff identity and owner membership at enrolment. Device holds installation-bound credentials in OS storage. Device renewal does not revive revoked access. One active fitting per device. On restart reconcile the previous visit before accepting another shopper. Browser, staff and device credentials are not interchangeable.
2. **Select.** Men or Women → category → optional style → garment, Full set last. Use current branch availability. Distinguish measured waist and label. No personal login on the store phone. Idle deadline 120 seconds since deliberate activity, hard limit 900 seconds, server-enforced. Polling and workers never extend it.
3. **Measure.** No signal from an unsupported lens, invalid station or failed measurement becomes a numeric size. Manual and automatic channels stay separate. Shared display is a second decision after ranking. The preview still requires separate permission and a new capture or approved input. It cannot be reconstructed from spans.
4. **Present.** Up to ten distinct looks. One main look, thumbnails and accessible navigation. Details separate codes, chart evidence and availability from imagery. Label a companion “This is suggested for you”. No invented progress. On No, hide media, product details, handles and thumbnails before any asynchronous transition. Denied permission or back navigation must leave a usable route.
5. **Recover.** After a lost response retry one command identity. After a revision change discard late work. On pause immediately blank visible data, cancel capture and invalidate callback generation. On Finish close guest-unapproved state and clear caches even if the server is temporarily unreachable. Lock next fitting until reconciled. Staff logout separately revokes store access.
6. **Close the loop.** Record impressions only on actual display, physical try-on only when recorded with authority, purchase only from a linked sale. Distinguish unlinked sales and unseen looks. Do not train on these events without a separate approved purpose.

## Adoption order and compatibility

| Slice | Implement together | Exit condition before widening |
|---|---|---|
| A · Protect the baseline | Freeze current routes, codecs, stock policies and pilot tests. Add disabled flags, telemetry policy and schema expansion. | Old client + expanded server and old binary rollback both pass in isolation |
| B · Part 3 first | Synthetic still adapter, media permissions, job state machine, no external credentials. Work against existing ranked fixtures. | Simulate expiry, queue overload, wrong subject, lost acceptance and late success |
| C · Parts 4 and 5 | Shadow ranking and Windows draft/publish. No live model authority. | Reproduce every choice, review source evidence, prove imported stock stays zero |
| D · Parts 6 and 7 | Reconciliation and live refresh, approved guest path, optional save and erasure | Concurrent sale, offline catch-up, two-browser race and restore rehearsal pass |
| E · Part 8 last | Staging integration, independent physical checks, authorised device and store trials, sign-off | Meet [gates](GATES.md) per enabled capability. No automatic promotion |

Keep deployed compatibility additive. Never change the meaning of a v1/v2 field, a reviewed edition or a camera algorithm version in place. No deletion of historical migrations. A client without an approved capability receives its existing behaviour. Version skew tests include one older supported build per client. A post-release defect opens a new evidence record, not an edit of historical results.
