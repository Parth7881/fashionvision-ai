# P8 · Offline approval of a managed release

The [controller](approval.py) binds one [managed native pair](NATIVE.md) to the exact API image, its approved build context, a reviewed inventory and a previous controller state. The default [rehearsal](README.md) has no authority here. Approval only records release eligibility. A production rollout must reconcile actual installed versions, running image, service health and backup status before changing traffic. This command never installs packages or starts a deployment.

## Trust boundary

Use a dedicated Windows verifier, trusted Python and project dependencies, a protected checkout, immutable copied artifacts and a local, access-controlled, single-writer controller directory. Require a trusted clock. The independently approved policy digest is the trust root. Do not accept that digest, the keys, or controller history from a candidate. Keep the reviewed policy, approval evidence and successive states in independent storage. Restoring a stale state and stale trust input together defeats local replay protection. Stop after loss of history or an abandoned writer lock and reconcile the authoritative record.

The builder and independent release reviewer must use distinct authorized Ed25519 signing identities on separate systems. Only raw public keys reach this tool. Operators must establish who controls them and how revocation is enforced. Require the protected builder to verify its immutable source revision, target configuration, test evidence and actual build outputs before signing. This workspace has no Git history. The local check verifies the pinned revision claim, matching signature and rebuilt backend context. It cannot prove what an external worker actually checked out, its isolation, or the independence of two human operators. Never sign a proposal automatically.

## Inspect artifacts

Run from the reviewed release root. Use the toolchain and SDK specified by the [managed release procedure](NATIVE.md). The [inventory module](release_inventory.py) pins [Syft v1.58.0](https://github.com/anchore/syft/releases/tag/v1.58.0) Windows amd64 and the LLVM object reader from Android NDK 28.2.13676358. Verify approved upstream artifacts first. Set FV_SYFT and FV_LLVM_READOBJ to their absolute binary paths. Keep the verifier offline except for separately approved certificate validation. Syft scans a local archive in a fresh directory with the update check disabled.

```powershell
. .\release\android-env.ps1
$env:FV_SYFT = (Resolve-Path tmp/syft779/bin/syft.exe).Path
$env:FV_LLVM_READOBJ = (Resolve-Path tmp/android-sdk/ndk/28.2.13676358/toolchains/llvm/prebuilt/windows-x86_64/bin/llvm-readobj.exe).Path
python -B release/pipeline.py approval inventory --linux $Linux --apk $Apk --app $App --setup $Installer --output $Inventory
if ($LASTEXITCODE) { throw 'Inventory failed' }
```

Use a new output path. Linux contains exactly input.tar, image.id and image.tar from [the Linux builder](linux.py). Review the package counts, versions, import sets, architecture, model scope and file hashes against the prior approved release. Inspect any new binary or package before approving its digest. The Debian Bookworm amd64 API has two Python locations, the runtime virtual environment and a separate reader target. The scanner cross-checks those locks, allows bootstrap pip and inventories it. Windows x64 application, NSIS i386 bootstrap and Android ARM64 ELF dependencies are read statically. Dynamic loads, installed WebView2, device OS upgrades, licensing and vulnerability disposition require separate evidence. Lock entries include build-time libraries. They are not all runtime packages. The outer report is a project JSON document with a nested lock inventory.

## Protected inputs

Keep the plan and native folder from the signed native workflow. Authorize a fresh canonical UTF-8 policy object for each change. Use [catalogue.encode](catalogue.py) for policy and controller state, with sorted keys, compact separators, ASCII escaping and one LF. The controller verifies exact bytes. Initially provision a protected state file containing only {"generation":0} plus LF after independent confirmation that this is a new controller. Never reinitialize to force approval.

| Policy keys | Exact meaning |
|---|---|
| builder, reviewer, environment | Stable, distinct role identities and target environment. Use letters, digits, dot, underscore and dash starting with a letter or digit. |
| builderKey, reviewerKey | Different raw public keys as 64 lowercase hexadecimal characters each. |
| revision | Full protected build revision in 40 or 64 lowercase hex characters. |
| notBefore, expires | UTC integer Unix seconds, inclusive start, exclusive end. This profile caps the validity window at 24 hours. |
| operation | pair for initial release or higher native versions, backend for a compatible server change, rollback for the immediate prior compatible backend only. |
| plan, native | SHA-256 of the approved native plan and the approved managed manifest respectively. |
| inventory, compatibility | SHA-256 of the reviewed report and the current canonical contract, schema and lock policy. The inventory command reports both. |
| image, context | OCI image index ID without the sha256 prefix and SHA-256 of input.tar. Require independent build records. |
| previous | SHA-256 of the protected canonical controller state before this decision. |

All SHA-256 values use 64 lowercase hex characters. Approve them independently of the candidate. For backend changes preserve the native pair and its plan byte for byte. Resolve the exact historical backend inputs and toolchain for a rollback. A pair change clears the preceding backend rollback option. Native downgrades are forbidden. Use higher versions for native recovery.

## Mandatory quality evidence

Run prepare on a trusted, clean Windows builder with the [release prerequisites](README.md), isolated PostgreSQL test binaries, working temporary storage, local JavaScript dependencies and the measurement virtual environment. No store data or signing secrets belong on this test host. Budget enough time inside the policy window for all checks and both reviews. Prepare runs the baseline, contracts and [five mandatory suites](quality.py) afresh. It never consumes a local rehearsal manifest, logs or a recheck in place of test execution.

The managed-build v2 statement includes a quality record in its predicate. It binds the canonical policy digest, execution window, reviewed input hashes and exact successful case IDs by suite digest. The statement binds the four artifact digests and the reviewer signs a reference to the exact statement. Missing or older v1 proposals require a new prepare and independent signatures. Preserve the existing controller history. A rollback also requires a fresh policy and passing checks from the protected compatible source. Plan rollback lead time accordingly.

Keep the builder and verifier checkouts byte-identical, including line endings. The verifier recalculates the required suite summaries and input digest. It rejects missing, partial or substituted results and any time outside the policy window. Signers must check the protected build logs, actual revision and artifact custody independently. These are source-level integration tests. Their execution on a trusted builder is an assertion by the signers. Verification cannot establish the honesty of a compromised builder. No real sensor, installed-app test or external service is implied.

For a local end-to-end rehearsal run python -B release/exercise_quality.py from the project root. It runs the actual baseline, contracts, 75 cases and proposal verification. It substitutes disposable signing identities and a stub for the managed binary inspector in an isolated fixture directory. It cannot approve a release.

## Review and consume

```powershell
$inputs = @('--policy',$Policy,'--pin',$IndependentPolicyDigest,'--plan',$Plan,'--linux',$Linux,'--native',$NativeFolder,'--state',$State,'--evidence',$Evidence)
python -B release/pipeline.py approval prepare @inputs
if ($LASTEXITCODE) { throw 'Proposal failed' }
```

Prepare requires an absent evidence directory and successful native and inventory checks. The proposed provenance document uses [in-toto Statement v1](https://github.com/in-toto/attestation/blob/main/spec/v1/statement.md) with a project-specific predicate. Obtain the builder's detached raw 64-byte Ed25519 signature over the exact provenance.json bytes as provenance.json.sig. The reviewer must independently inspect the build and builder signature, policy, environment, recovery plan and test reports. Obtain a separate signature on the exact approval.json bytes as approval.json.sig. Do not change line endings. Those four files are the entire evidence directory. No DSSE, public transparency log or SLSA certification is asserted.

```powershell
python -B release/pipeline.py approval verify @inputs
if ($LASTEXITCODE) { throw 'Review failed' }
```

Verify is read-only with respect to the controller. After explicit release authorization only, run the same command with record in place of verify. It repeats the checks, rechecks the expected state under a writer lock, checks expiry again and atomically replaces the controller file. The new generation invalidates replays. Retain the new digest and signed evidence externally. Do not repeat record after an uncertain write. Reconcile the state first. A release controller must use the exact approved immutable subjects and independently recheck the active state at cutover.

For a managed backend switch the [API traffic controller](CONTINUITY.md) consumes the same verify inputs and only records the approval after the candidate passed the route and drain checks. Do not run record first in this workflow.

## Regression

Run python -B release/test_approval.py and the native and release suites from the project root. [Execution record](../PROJECT_MEMORY/work/2026-12-28-779-approval.md) distinguishes simulated signers, real package scans, local container runs and unverified production authority.
