# 07 · Delivery, verification and recovery

**13 December 2026.** This plan separates tests of the current server, examples of the proposed design and a future deployed release. [System](01-system.md) · [Interface contracts](06-contracts.md) · [Development gaps](../PROJECT_MEMORY/PROGRESS.md)

## Evidence available today

| Check | Expected behaviour | Observed locally | Remaining uncertainty |
| --- | --- | --- | --- |
| G1 PostgreSQL | Two synthetic stores isolated. Duplicate receipt suppressed. One winner on the last piece. | 15 tests passed including protocol isolation. [Suite](../database/test_database.py) | Live identity, real inventory and restoration |
| G2 FastAPI | Authorized roles, manual fitting, retired revisions, explicit one-time claim, retry and stock refresh | 23 tests passed including v2 display and retry. [Suite](../backend/test_api.py) | Temporary identities. No v2 approval or media. |
| G3 Python experiments | Reject unreliable observations without automatic sizing | [Prior 77 tests](../PROJECT_MEMORY/work/2026-12-13-131-station.md) passed. The stricter study rejected 140/200 correctly placed synthetic controls. | Independent depth, human error, lens behaviour, clothing, device data handling |
| G8 proposal | Model expiry, wrong scanner, originating device approval, revision, Finish, guest reads, opt-in auto-save, account binding and removal | [14 deterministic examples](test_handoff_design.py) in memory | One fitting and serialized events only. No production v2, browser, real OTP, database locking or media. |

Run from the repository root. The first two commands use isolated test data. The third uses no infrastructure. The optional full G3 procedure is in the [experiment guide](../measurement/README.md#reproduce-the-checks).

```powershell
python .\database\test_database.py
python .\backend\test_api.py
python -B .\architecture\test_handoff_design.py -v
python -B .\architecture\check_contract.py
```

## Build in dependency order

Each row can be demonstrated independently. Keep one active implementation slice. No personal pictures or paid inference are required to prove the first two steps.

| Step | Deliverable | Demonstration required to advance |
| --- | --- | --- |
| 1 · Shared contract | The [manual fitting contract](../backend/MANUAL_V2.md) now implements count, explicit display choice and revision recovery. Recheck the actual Android actions at integration. | A shirt request with an optional trouser, a missing chart and an empty case. A No decision makes no device detail request. A stale response cannot replace the current fitting. |
| 2 · Android first | [Flutter client and coordinator](../mobile/README.md) verified locally with synthetic sessions and manual inputs. An [ARM64 debug APK](../PROJECT_MEMORY/work/2026-12-14-145-android-host.md) builds locally. Native device testing pending. Use fixtures behind a development-only switch. | Show 1 → 9 → 1 → 2 → 3 → 4 → 5 → 6 → 7 or 8, then Finish. Test process death, denial and lost connection. Reconcile without exposing the previous shopper. Use a local stub for pending private flow. |
| 3 · Device and intelligence | Prove independent standing-line evidence and SDK data handling first. Then, if appropriate, run a supervised device comparison. Keep manual mode independent. | Compare tape results by dimension and chart. Report false accepts, correct-position retries and fit errors. Validate a preview separately on authorized inputs. Disable any unqualified feature. |
| 4 · Staff software | Replace fixture receipts with S01–S10, reviewed import, publication, checkout and recovery. | A real installation can switch branches safely. Correct an unseen supplier file and change inventory without changing app code. Last-piece loss and inspected return reach all clients. |
| 5 · Private site | Implement v2 approval and owner-scoped history, W01–W04. Disable legacy bypasses before exposure. | Two browsers race one link. Wrong scan rejected. Reissue succeeds. Reopen from another network with store devices off. Delete and test a late worker result. |
| 6 · Pilot rehearsal | Signed phone and Windows builds plus independently hosted website, API, PostgreSQL and worker. | Run a full journey, reverse a failed release and restore isolated data. Document consent, operator permissions, retention and service limits before real data. |

These are feature dependencies, not a requirement to solve every experimental model before implementing unaffected clients. [Deferred tools](../PROJECT_MEMORY/MILESTONES.md) activate at actual setup, provider evaluation and browser testing. Architecture research starts none of those trials.

## Cross-client acceptance cases

Use generated identifiers in a test tenant. Preserve expected state on every side, especially when a response is lost.

| ID | Inject | Expected outcome and evidence to retain |
| --- | --- | --- |
| A01 | Staff change branch with pending phone enrolment | Installation remains scoped to the selected authorized branch. Old responses cannot repopulate the new view. Revocation locks the affected phone. |
| A02 | User enters 32 as a label, then skips in a new fitting | First request matches the appropriate size system. Second has no inherited input. Missing evidence yields no confident recommendation. |
| A03 | Camera denied, moved or covered. Later callback arrives after Back | Manual path remains usable. Stale frames destroyed. No late height, preview or charge. Check both lenses independently. |
| A04 | Staff publish a corrected size chart during ranking | A list has exactly one coherent snapshot. Reopening preserves its explanation while reporting current stock. New revision evaluates the corrected edition. |
| A05 | Two tills sell the final piece, then a response drops | One sale, one conflict and one ledger change. Retry recovers that sale. Reopen preserves order with sold-out status. Inspected return refreshes it. |
| A06 | Requested shirt lacks a compatible bottom, then shopper tries Full set | Show the eligible shirt alone. Do not manufacture an incomplete set. Repeat with a women's single-piece dress and a multi-piece kurta set. |
| A07 | Shopper declines shared display or every item is excluded | No look details on Page 8. No empty handoff. QR screen never shows photos, item codes or measurements. |
| A08 | Link preview, scan at 59 s vs 60 s, two browsers, wrong device approval | GET changes nothing. Only one valid reservation wins. Wrong origin device fails. Reject and reissue with a new binding. Test [isolated contexts](https://playwright.dev/docs/browser-contexts) plus physical phones. |
| A09 | Approve then Finish, reverse the order, revise, switch accounts | Only an approved unexpired binding may outlive normal Finish. Unsaved grants die on revision. Authentication alone cannot transfer the grant. |
| A10 | Worker times out after external acceptance. User deletes the visit before retry | Zero duplicate paid submissions while status is unknown. Access stops on deletion, no republished asset. Verify cleanup receipt and tombstone after restore. |
| A11 | Browser goes offline, account signs out, then Back and reconnect | No cached private response or previous-account image. Require a fresh authorized read. Service outage must never imply live availability. |
| A12 | New session after an app or API crash | Device keeps enrolment only. Unreconciled prior fitting blocks new data. The enrolled phone reconciles closure by ID or the server times it out. Staff see no shopper content. |

These cases are a release test plan. A passing local unit test does not certify a row end to end.

## Operational boundaries

**Environments.** Laptop runs local services and fixtures only, no always-on GPU requirement. Staging uses separate identity tenants, private storage, signing keys, network rules and disposable stock. Production uses TLS ingress, a hosted API independent of store power, private database access, encrypted private objects and a separately permissioned worker. Keep keys in server-side secret storage. Set an allowlist for provider destinations, use bounded upload sizes and job concurrency, and separate parser access from render access. Build from pinned dependencies, record revisions and check redistribution rights. Exclude private archives, fixtures, raw photos and model caches from build contexts.

**Release procedure.** Run schema and contract checks, synthetic API tests, client tests and critical journeys against an isolated service. Add backwards-compatible storage first. Verify migrated counts, grants and stock totals before switching reads. Ship the server before client switches. Enable by test branch and capability. Keep a minimum client version for private access. A rollback may disable media or sharing but must never restore a weaker claim rule. Roll back code with compatible schema in place, then remove obsolete support only after the rollback window. Avoid destructive rollback of sales.

**Observability.** Route template, random trace ID, build and rule version, result code, elapsed time and queue age suffice for most support. No raw values, credentials, photos, stable personal identifiers or URLs. Record started, completed, rejected and abandoned counts separately. Measure p50/p95 by stage, age of pending writes, stale inventory observations, worker retry and cleanup backlog, unsupported model outputs and actual provider costs including retries. The 30-second first-image objective is a proposed benchmark. Report timeouts as failures. Release blockers include any cross-store disclosure, unapproved private read, duplicate sale, resurrected deleted result or unsupported confident size.

**Incidents.** Disable a failing renderer while preserving catalogue results. Disable an unreliable estimator while preserving manual input. A privacy incident disables claims and private reads, revokes affected grants and starts a scoped investigation. A ledger inconsistency freezes branch writes until staff reconcile physical pieces and committed events. Record operator, timestamp and outcome without copying personal payloads.

**Recovery drill.** Use encrypted database backups and write-ahead logs for [point-in-time recovery](https://www.postgresql.org/docs/current/continuous-archiving.html). Keep object manifests and deletion records available independently of a restored snapshot. Restore to an isolated network with outbound jobs paused. Replay revocations and deletions, invalidate pre-restore sessions, reconcile the ledger against external receipts, compare stock totals, check sample account isolation and missing assets, then permit reads and finally writes. Measure actual data loss and time to recovery. Agree acceptable loss and downtime with the owner before a live store relies on the service.

**Pending decisions.** Before any live rollout, confirm the intended-browser interaction with the owner, per-purpose retention and consent text, acceptable outage and data loss, provider terms and operating cost. Before a size or preview claim, obtain representative independent evidence. No owner decision is needed now to develop the manual path.
