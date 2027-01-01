# Production operations and security

**Session 101 · 26 December 2026.** [Local release implementation](../../release/README.md) and [evidence](../../PROJECT_MEMORY/work/2026-12-26-755-release.md). The isolated logical restore, local release pointer and synthetic paging conditions cover a subset of the launch requirements below. Signing, independently replicated history, physical point-in-time recovery and real traffic remain gated.
[Master](README.md) · [Verification plan](../07-verification.md)

## Deployment units and identity

| Unit | Network and credentials | Failure policy |
|---|---|---|
| TLS ingress and static site | Only public entry. Per-origin policies, request limits, strict CSP, no third-party scripts on private pages. Cache public assets only | Deny unknown host, stale scheme, unapproved version or invalid request size |
| Stateless API | Private subnet, dedicated DB role and secret manager, allowlisted identity egress. At least two replicas in different zones for release target | Readiness checks schema compatibility and DB availability. Renderer health never blocks a sale |
| PostgreSQL | Encrypted primary, failover standby, private endpoints. One write authority. Migration role separate from runtime | Stop mutation on uncertain leadership. Fence old writer before resuming. No replica for consent, stock decisions or grants |
| Private object store | Separate quarantine, approved product, person, generated and backup namespaces. Separate keys and service principals | No public listing, short-lived single-write grant, mediated private reads. Never include personal media in CDN caches |
| Workers | Independent import, inference, outbox, expiry and cleanup identities. Parser sandbox without network. Renderer egress allowlist with spend cap | CPU, memory, decode and time limits. Fair scheduling per branch. Reserve deletion and checkout capacity under load |
| Operations | Separate audit sink and recovery account with restricted break-glass approval | Record access and expiry. No routine staff or operator reads of images or measurements |

Use separate development, staging and production accounts, keys, issuers, stores, queues and storage. Staff and personal audiences differ. Validate issuer, intended audience, pinned algorithms, key rotation, expiry and active grant. Supabase Auth is a target issuer integration pending environment tests. Never embed service keys in clients. Store installations use OS-protected keys and server revocation. Require stronger reauthentication for owner membership changes, exports and exceptional access. Enforce rate limits per subject, installation, network and branch. Audit membership, publishing, stock correction, consent and deletion transitions.

## Privacy and deletion

| Data | Purpose and lifetime | Removal evidence |
|---|---|---|
| Guidance frames | Memory during capture only | Release on success, pause, cancellation, timeout and error. Verify hardware close separately |
| Manual values and spans | Existing fit service only. Camera inputs do not enter manual observations | Check expiry and cleanup across retries. No raw values in traces, job payloads or analytics |
| Preview inputs | Separate purpose, shortest job lifetime. Delete when unnecessary. Prototype maximum 24 h only with approved retry permission | Deny immediately on withdrawal, enqueue physical deletion for each version and provider copy |
| Guest session and unsaved outputs | Fixed claim deadline, never sliding. Preserve only approved use | Expire cookie binding, revoke grants, purge temporary assets and orphan uploads |
| Saved visit | Explicit owner scope, no body profile by default | Hide at delete commit. Process derived media, indexes, replicas and provider receipts. Return pending until confirmed |
| Ledger, audit and backups | Separate schedules by business and legal purpose. No image payloads in audit | Approve schedules before rollout. Retain minimal tombstones through longest restore window |

Rights owner must approve purpose text, geography, vendors, age policy, retention and response process before a real customer pilot. Default supervised adult-only. No assumed compliance certification. Never log secrets, raw URLs, invitation codes, shopper identifiers, prompt content or model inputs. Restrict log fields to allowlisted route template, pseudonymous request correlation, version, duration, state and reason. Disable body logging at gateway, crash reporter and worker. Suppress small cohorts in reports.

Deletion order is deny → epoch increment and tombstone → durable cleanup outbox → invalidate derived access → erase exact object generations and provider copies → verify → receipt. Maintain an independently replicated append-only revocation journal outside the database rollback domain. Do not acknowledge irreversible erasure while copies remain. If journal watermark cannot be reconciled after failure, keep affected scopes sealed until an authorized reconciliation resolves them.

## Capacity, cost and service levels

Planning assumptions for staging tests, **not** measured throughput, contractual commitments or provider quotes.

- Proposed monthly availability for core fitting and ledger commands 99.9%. In 30 days that allows 43.2 minutes. Track real user timeouts, server errors and unserved attempts. Count intentional safety refusals separately. Initial p95 targets at gateway under nominated load are 500 ms for core reads, 1 s for stock writes and 2 s for ranking, excluding capture. Measure phone-to-screen separately.
- Provisional preview budget 30 s to first usable image. Offer originals immediately and stop scheduling when the remaining deadline cannot accommodate the queue. Time out the wait independently of reconciliation. Never bill an unapproved fallback.
- [Analysis](EVIDENCE.md) uses explicit scenario inputs. Arrival rate = stores × fittings per minute × preview opt-in × renders per visit / 60. Required parallel slots = ceil(rate × occupied seconds / target utilisation). Slots are concurrent jobs, not GPUs. Measure cold start, tails, retries, quota and per-device load before assigning hardware. Cap in-flight database pools across all replicas below the connection allocation after maintenance reserve.
- Total spend = hosting + storage + transfer + provider billable attempts + compute + monitoring + backups. Reserve worst-case charge atomically before enqueue. On unknown acceptance keep the reservation until reconciled. Per-visit, branch and global daily hard caps default to zero for external inference. Measure cost per completed visit and accepted image. At cap, serve catalogue only.

**Dashboards.** Separate core latency/error rate, fit refusal by station, rank coverage, stale stock age, acknowledgement ambiguity, lease age, worker saturation, unknown charges, failed provider deletion, cleanup age, QR conflict and restore health. Page immediately on any confirmed unauthorized disclosure, duplicate sale, inconsistent ledger or revived deletion. Investigate sustained budget burn and stalled queues. Prefer bounded reason enums over identifying metric labels. Trace worker causality through random operation IDs.

## CI, delivery and rollback

1. Pull request verifies lockfiles, dependency and licence inventory, secrets, signed build provenance, generated OpenAPI diff, architecture checks, database migrations, branch isolation, API, mobile, desktop, web, synthetic ML and accessibility. Run platform suites on their actual target OS. Dependency exceptions require owner, reason and expiry. Never publish development catalogues, debug flags, private fixtures or chat archives.
2. Build immutable OCI images, signed Android release, signed Windows installer and updater, versioned browser assets and model manifests. Produce SBOM and digests. Promote the exact same artefacts between environments. Validate minimum supported client and old schema readers.
3. Expand schema additively → idempotent bounded backfill → reconcile counts and record parity → shadow read → switch one feature at one authorised store → observe each gate → widen by explicit cohort. Remove old fields only after the rollback window and client retirement. A single supported branch failure blocks wider release for that feature.
4. On regression disable affected capability, drain and fence jobs, restore previously signed compatible binaries and model policy. Roll forward with corrective ledger entries. Never reverse committed sales via application rollback. A migration requiring incompatible restoration needs an isolated cutover and separate recovery rehearsal.

## Incident and recovery playbook

| Incident | Immediate containment | Evidence before reopen |
|---|---|---|
| Wrong shopper or store sees data | Disable sharing and media, revoke affected sessions, preserve minimal audit, notify incident owner | Reproduce negative access matrix, verify scope and fulfil approved incident obligations |
| Duplicate sale or unexplained stock | Freeze affected branch writes. Reconcile receipt identities, projections and source ledger | Owner signs compensating entries and physical reconciliation |
| Model drift or provider outage | Stop queue admission, switch to originals or manual fit, reconcile uncertain charges | Pinned baseline replay, independent quality slice and clean queue |
| Database loss | Isolate traffic and old writer. Restore encrypted base backup plus archived WAL in a clean network | No traffic until the following drill passes |

**Drill.** Proposed staging recovery objective within 60 min, database recovery point within 5 min and **zero unexplained acknowledged sales or deletions**. A five-minute restore gap is not permission to lose an accepted transaction. Require independent durable receipt evidence or synchronous coverage before acknowledging critical writes. If missing, freeze until reconciled. Test zone failure and point-in-time recovery separately. Restore roles, keys and schema, pause outbox and queues, replay revocation journal and purge tombstoned objects, invalidate old sessions and job leases, match receipts to external references, compare totals and asset generations, test two-store denial, enable reads then writes with new fencing generation. Record actual loss and elapsed times. Rehearse before launch and quarterly. Unmet recovery evidence keeps launch blocked.
