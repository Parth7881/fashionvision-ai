# 749 · Dependencies before testing · 26 December 2026

## TUMHARA KAAM

No action or physical setup now. The delivery count remains 97. Codex owns 6.04 next. GPT-6 High recommended for cross-client review. Codex inspected the workspace directly.

## Evidence and order

[Scope](2026-12-26-748-software-scope.md) · [Full status](../production-97.html) · [Sessions](../SESSIONS.md) · [Decisions](../DECISIONS.md). Compared the [target](../../architecture/production/README.md), [contracts](../../architecture/production/CONTRACTS.md) and [operations](../../architecture/production/OPERATIONS.md) against code. Found 71 distinct exported paths across API variants. Development sharing uses v1. Transient preview pairing and staff stock version reads are separate. No matching feature negotiation, cursor change feed or v3 production handoff found in these contracts and clients. Those are gaps against the proposed design. No change to the current API or architecture. Labels except 6.04 and 6.05 are suggestions, not fixed sessions.

| Group | Independent software scope | Dependency |
| --- | --- | --- |
| 6.04 | Branch change feed and last processed position for catch-up. Reuse login, polling and server-side pending receipts. | No physical prerequisite. |
| 6.05 | Consistent stock snapshot, gap recovery, duplicate handling and reconciliation against the ledger. | Use 6.04 revision rules. |
| 1.A | Server capability and version check with Android fallback. | Can combine with 7.01. |
| 7.01 | Production QR issue, browser reservation, approval on original device, rejection, expiry and legacy isolation. | Existing enrolled phone and fitting. |
| 7.02 | W01 and W03 guest claim and results with fresh availability. | 7.01 plus reliable stock reads. |
| 7.03 | W02 account access, verification adapter and explicit save. | Approved guest access for saving. |
| 7.04 | W04 history, notes, reopen, revocation and deletion recovery. | Account ownership. |
| 8.01 | Connect builds and compatibility checks into one local pipeline with component inventory and artifact checks. | Start independently. |
| 8.02 | Integrated staging templates, service health and alert rules. | Use local configuration. |
| 8.03 | Backup and restore automation, deletion replay and release rollback safeguards. | Final integration needs 7.04 rules. |

Reviewed [Android](../../mobile/lib/store_phone.dart), [screens](../../mobile/lib/store_screens.dart), [stock](../../staff/src/stockWatch.ts), [receipt evidence](2026-12-26-747-counter-replay.md), [sharing](../../backend/fashion_api/sharing.py), [website](../../architecture/04-website.md), [staff packaging](../../staff/REPORTS.md) and [preview release](../../backend/RELEASE_TRY_ON.md). The [depth integration](2026-12-25-727-store-depth.md) gates verified automatic sizing. [Try-on](../../backend/TRY_ON.md) and [ranking](../../backend/OUTFITS.md) can use eligible existing inputs. Missing dimensions stay unknown. Cross-product release work counted once under 8. No identified dependency requires physical trials before 6.04. Local review only. No runtime tests, new tool evaluation or deployment.
