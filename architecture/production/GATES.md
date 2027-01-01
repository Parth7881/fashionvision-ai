# Release decision matrix
[Master](README.md) · [Operational targets](OPERATIONS.md) · [Owner decisions](../../PROJECT_MEMORY/DECISIONS.md)

**HOLD for customer production.** A design test exercises an expected rule. A local software test exercises an implementation. A live trial measures actual equipment and users. A deployment record proves which build was released. Keep these four evidence classes distinct.

| ID | Accountable lead | Before enabling | Required failure exercise and pass condition | Current evidence |
|---|---|---|---|---|
| 1 | Mobile | Signed Android app on supported lens and OS matrix | Deny permission, background, expire, disconnect during consent, replace shopper. No stale result or unintended camera start | Local tests and prior limited pilot only |
| 2 | Fit and CV | Independent station survey, actual site accuracy and wear reference | Change lighting, stance and distance. Unsupported setup must abstain. Each declared slice meets pre-agreed error and coverage limits | Experimental. Four joint checks deferred |
| 3 | ML serving | Rights, explicit purpose, paired comparison, cost and erasure | Wrong identity, invented logo, ambiguous dispatch, delete during inference. No unsafe delivery or second paid submit | Design only. No approved provider |
| 4 | Ranking | Frozen eligible candidates, deterministic baseline and blinded comparison | Withdraw one size, sell last unit, inject unavailable favourite. No unsupported size or newly recommended unavailable item | Rule subset exists. Learned benefit unmeasured |
| 5 | Store tools | Signed install, update and rollback with actual branch roles | Duplicate import, malformed sheet, forbidden publish, revoked staff and lost receipt. No inventory from import or double commit | Contract subset only |
| 6 | Stock | Concurrent integration, snapshot replay, authoritative POS cutover | Race two tills for one tag, replay return, duplicate event, lost cursor. One winner, no negative or unexplained quantity | Local database evidence only |
| 7 | Web identity | Isolated browser tests and authorised real phone handoff | Bot open, wrong scanner, lost cookie, login swap, expiry, Finish, save retry and delete. No wrong recipient or revived grant | Abstract handoff tests only |
| 8 | Release | Staging rehearsal and approved operating budget | Load, worker death, network partition, restore before deletion, key rotation, old client rollback. Reconciled receipts, restored denials and measured recovery objectives | No production rollout |

**Stop conditions.** Any cross-tenant access, unauthorized media exposure, double sale, revoked result resurrection or silent loss of an acknowledged operation stops rollout. Missing quality, privacy, rights, recovery or cost evidence keeps the relevant feature disabled. No averaging across gates. Core pilot can run only with its own approvals and unsupported features disabled.

## Part 2 joint checks at the end

1. **2.1** Before capture revisit [depth reminder](../../PROJECT_MEMORY/work/2026-12-25-687-reminder.md). Independently verify the station, both views and marker-to-torso alignment at chest and waist. Do not substitute a wall-only ruler for body-plane evidence.
2. **2.3** Verify consent, timeout, background, permission loss, actual camera release, private display and next shopper cleanup on the integrated signed build.
3. **2.4** Lock the estimate before reference disclosure. Compare against independently repeated tape readings with the same landmark definitions. Include refusals and reference uncertainty. Prior 2.2 pose detection does not establish centimetres.
4. **2.5** Lock the size before an unseen exact garment trial. Record brand, edition, chart scope and independent wearer verdict under consent. Known-shirt replay stays a development example.

## Evidence record for every release

Record build hashes, migration head, contract digest, client versions, device matrix, feature flags, model manifest, policy versions, test plan ID, owner, planned attempts, evaluated count, refusals, failures, p50/p95, cost basis, fallback observations, independent sign-off, rollback artefact and expiry. Store only authorised aggregate results in shared project records. Keep incident and participant records separately access-controlled. Unobserved is unknown.

## Reproduce this architecture review

Run from the project root with Python. No phone, production credentials, provider calls or paid jobs.

```powershell
python -B architecture/check_contract.py
python -B architecture/production/analyze.py
python -B -m unittest discover -s architecture -v
python -B PROJECT_MEMORY/repo_for_task.py --check
```

The suite checks local route shape, page IDs, evidence drift, document links and illustrative state machines. It cannot prove actual endpoint authorization, concurrency, accuracy or throughput. For a release, separately run the [backend](../../backend/README.md), [database](../../database/README.md), [mobile](../../mobile/README.md) and [measurement](../../measurement/README.md) suites on the exact candidate. Approval requires the evidence above.
