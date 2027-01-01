# 01 · System boundaries and one fitting

**Design review draft · 13 December 2026.** The store wants to show a shopper outfits the branch actually has, explain the size evidence and let that shopper reopen the visit privately. The smallest useful release can do this with manual input and approved catalogue images. Automatic measurements and a rendered likeness each need separate evidence.

[Architecture index](../ARCHITECTURE.md) · [Current API and proposed changes](06-contracts.md) · [Verification and rollout](07-verification.md)

## Who uses what

| Actor | Authority | Boundary |
| --- | --- | --- |
| Staff member | Act within explicit branch grants. Enrol a phone if permitted. | [Windows S01–S10](03-windows.md). Same staff identity can set up Android. Store login never owns a shopper's visit. |
| In-store shopper | Choose garments, inputs, photography and where results are shown. | [Android 1–9](02-android.md). Borrow a restricted store device for exactly one fitting. Finish ends shopper access while keeping the device enrolled. |
| Personal account holder | Claim an approved visit and reopen or delete their own results. | [Website W01–W04](04-website.md). Works with both store clients closed. A link alone gives no read access. |
| Operations | Monitor service health and recover failed work. | No routine access to photo or measurement data. Separate service permissions, audited exceptional access and redacted support references. |

## Runtime and trust boundaries

The diagram shows the intended deployment. Only the first FastAPI and PostgreSQL interactions run locally today. The Android camera work is a separate Python experiment. The diagrams follow the [C4 views](https://c4model.com/diagrams) to distinguish users, deployable units and individual request paths.

```mermaid
flowchart LR
  subgraph Local["Store"]
    P["Android • Flutter and Kotlin"]
    D["Windows • Tauri and React"]
  end
  B["Personal browser • React"]
  subgraph Service["Hosted service"]
    E["HTTPS ingress • website and API"]
    A["FastAPI • one modular application"]
    Q[("PostgreSQL • state, ledger and jobs")]
    O[("Private objects")]
    W["Python worker • leased jobs"]
  end
  I["Verified identity provider"]
  R["Optional renderer"]
  P -->|device session| E
  D -->|staff session| E
  B -->|same origin| E
  P -.->|short lived QR| B
  E --> A
  A -->|verify and exchange| I
  A -->|scoped transaction| Q
  A -->|authorize reads and writes| O
  W -->|lease and commit| Q
  W -->|purpose scoped| O
  W -->|approved inputs only| R
```

No client needs a connection to another installation. Server availability is required for enrolment, live stock, fitting mutations and private claims. Local camera guidance can continue during a drop, subject to privacy and expiry. Keep drafts in memory and require reconciliation before accepting results. A store laptop is a development machine and a staff client. Do not depend on its uptime for at-home visits.

**Deployment choice.** Keep one modular FastAPI service with a separate worker from the same source release. One developer can trace a change across stock, ranking and handoff in one database transaction where required. Start with a single PostgreSQL writer and bounded pools. Isolate expensive document parsing and render waits from HTTP handlers. Split a service only when measured queue isolation, different scaling or access needs justify its operational cost. [Shopify's account of modular boundaries](https://shopify.engineering/shopify-monolith) informs the tradeoff. [FastAPI routers](https://github.com/fastapi/fastapi/blob/master/docs/en/docs/tutorial/bigger-applications.md) provide a practical code boundary.

## Which module can change which data

| Owner | Durable records and invariants | Interface to the rest |
| --- | --- | --- |
| Identity and stores | Store, staff membership and grants, enrolled installation, role-scoped session. Resolve the verified subject on each protected operation. | Supply store and actor context for one transaction. Personal history resolves stores through saved grants. |
| Catalogue | Supplier, import batch, draft evidence, stable variant, immutable editions, approved chart, garment photo and publication counter. | Publish one checked revision. Corrections create history. A document supplies product facts only. |
| Inventory | Physical piece, receipt, sale, inspected return, request receipt and stock counter. A piece has at most one active sale. | Expose eligible counts per variant from current branch stock. The ledger owns mutations. No basket reservation on recommendation. |
| Fittings | One active fitting per enrolled device, revision, source-labelled observations, consent events and short-lived capture references. | Start, revise or finish. Changing input invalidates derived work. Never restore shopper content to an unidentified next user. |
| Fit and ranking | Shortlist per fitting revision, immutable ranks, outfit items, rule versions, chart evidence and eligibility snapshot. | Resolve one answer per input digest and revision. Read current availability separately. See [AI boundaries](05-ai.md). |
| Sharing | One active handoff per list, immutable reservation binding, approval and private grant. | Allow temporary reads by the approved browser. Save to one verified account with consent. Re-evaluate authorization on every read, including media. |
| Media and jobs | Asset version, purpose, grant, expiry, job attempt, lease, provider reference and deletion record. | Report job status by look. Only this module publishes a validated private result. |
| Reporting | Deduplicated impression, physical trial and optional attribution events. | Store-scoped aggregates. No biometric profile or cross-store shopper graph. |

A module reads through named queries and invokes the owner for writes. A single service can compose them within one transaction. Use composite store keys on store data, scoped roles and immutable references for historical facts. The [four SQL migrations](../database/README.md) implement only part of this model. Proposed fields and missing operations are called out in [06](06-contracts.md).

## One fitting, traced across three clients

**Synthetic example.** Staff receive one M formal shirt and one compatible trouser. The test chart maps an underarm chest of 96–101 cm to M. A measured chest of 98 cm can support that shirt. A trouser marked 32 requires the matching label system or other compatible evidence. Neither measurement establishes the other's fit.

```mermaid
sequenceDiagram
  participant S as Staff
  participant P as Store phone
  participant A as API and database
  participant B as Personal browser
  S->>A: Publish edition then receive tagged pieces
  P->>A: Read stock and create fitting F revision 1
  P->>A: Rank manual observations on F revision 1
  A-->>P: List L, count and version metadata
  alt Shopper chooses shared results
    P->>A: Read L with current availability
    A-->>P: Requested shirt and suggested trouser
  else Shopper chooses private only
    Note over P: Keep look details off the shared device
  end
  P->>A: Issue handoff H for L
  B->>A: Explicit reservation before expiry
  A-->>B: Reservation and comparison challenge
  P->>A: Read H and confirm intended browser in person
  P->>A: Finish F and clear device
  B->>A: Read L as approved guest before deadline
  A-->>B: Original ranked visit and permitted previews
  B->>A: Optionally verify account and save with consent
  A-->>B: Private visit L
  S->>A: Sell the final shirt
  B->>A: Reopen L
  A-->>B: Original look with shirt sold out
```

The phone may finish after completion instead. The [handoff state machine](04-website.md) decides the result of a race. If another checkout wins before ranking, exclude the shirt. If it wins afterwards, show the changed availability. The suggested garment keeps its own code and fit status. Full sets require every required item at ranking. If a garment is later withdrawn for safety or rights, suppress its content even in history.

### Revisions answer different questions

* **Fitting revision** tracks shopper intent, selected garments and measurement inputs. An edit invalidates the previous attempt. A saved visit remains the account's historical choice.
* **Edition revision** tracks the approved product facts for a variant. **Publication revision** is a proposed branch-wide change counter. The existing **catalogue_revision** is a digest returned by ranking. It cannot detect every later publication.
* **Stock revision** tells clients when counts changed. Use a consistent ranking snapshot, then expose current availability on reads. One store-wide count cannot reserve individual pieces.
* **Render identity** includes authorized asset versions, exact garment order, fitting revision, shortlist, look and renderer version. A changed look or authorization cannot reuse an old job merely because the person appears similar.

## What to build first

Use the local API to prove one manual fitting against synthetic data. Build the Android path with explicit unavailable states and a fake identity adapter in development only. Agree the protected handoff contract before adding any personal media. Replace fixture stock through the staff application, then deliver the customer browser against the same service. Camera experiments can inform the typed capture boundary without blocking manual integration. Keep automatic sizing, real previews and public sharing disabled until their separate release checks pass.
