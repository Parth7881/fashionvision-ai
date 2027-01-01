# P1 and P5 Ã‚Â· managed store clients

After native verification, use the [P8 approval procedure](APPROVAL.md) for the exact pair and backend image. A native manifest alone does not authorize delivery.

## Release boundary

The default [pipeline](pipeline.py) continues to build a local-only rehearsal. The explicit [native commands](native.py) have a distinct profile and no deployment action. Use the managed ARM64 APK only for the existing ai.fashionvision.store distribution channel. The Android app reuses the branch login adapter, requires approved configuration and keeps camera and registered depth out of the ordinary profile. The opt-in [managed station](SERVICES.md) binds the camera build and service to a separate approved plan. Paired preview and outfit flags require matching server capabilities and their own approvals. Production station hardware remains separate. Never substitute the pilot AAB for this APK. Windows targets x64, NSIS current-user installation and ai.fashionvision.staff. Keep the customer origin separate from the store API.

Use the normal release tests on the same reviewed, immutable source and isolated Windows builder before requesting signed artifacts. There is no automatic promotion. The Android device key remains with its signing authority. The Windows command requires an authorized Authenticode code signing identity accessible by thumbprint to Tauri and a trusted HTTPS RFC3161 service. Do not export keys into the workspace. No default credentials, test publisher or fallback local signature.

## Inputs

Start a dedicated Windows shell and load [the project Android environment](android-env.ps1). The [launcher](clients.ps1) configures Rust only in the Windows subprocess. Check the generated Flutter version name and code against pubspec before a direct Gradle build. Run the normal Flutter rehearsal after version changes to refresh local properties. Install dependencies from reviewed locks. Use a clean builder, dedicated writable scratch, current CA roots, independent production approvals and trusted PATH. No unreviewed Gradle init scripts, developer overrides, Vite files or concurrent builds. Keep Tauri, the Windows SDK and NSIS tools available on that builder. The [SDK extractor](windows_sdk.py) requires the exact official [Microsoft build tools package](https://www.nuget.org/packages/Microsoft.Windows.SDK.BuildTools/10.0.26100.9457) at FV_SDK_NUGET. The file can have a .zip or .nupkg extension. It is checked by digest, a fixed set of x64 files is read and SignTool verifies its own Microsoft timestamped binary before use. Do not replace the digest without independently checking publisher and version. Use Windows SDK licensing and distribution review before packaging or redistribution. The SDK is not shipped in the native output.

Set FV_NSIS_ARCHIVE to the official [Tauri NSIS 3.13 ZIP](https://github.com/tauri-apps/binary-releases/releases/tag/nsis-3.13). The [cache preparer](nsis_cache.py) checks the archive digest, stages only into an empty target and reads the files back. Use a new target after interruption. Do not rely on a partial makensis installation. The Tauri utilities plugin and WebView2 bootstrapper still need access to their approved distribution sources.

Supply a reviewed UTF-8 JSON object outside the build checkout. No duplicate or unknown keys. Never include passwords, customer identifiers, signing credentials or provider secrets. Approve the file SHA-256 through an independent release record. Reconfirm the version history against the deployed fleet before every build and promotion.

| Key | Requirement |
| --- | --- |
| api, identity | Distinct canonical public HTTPS origins for store API and staff authentication. Lowercase DNS names only. |
| publishable | Approved public staff project key, identical across the two clients. |
| paired, outfits | Explicit JSON booleans. Confirm corresponding service and branch readiness. |
| androidSigner | Expected app signing certificate SHA-256 in lower-case hex. Preserve the installed app identity. |
| androidCode, previousAndroid | Integer code from the mobile project and highest installed code. Require an increase. Use zero only for a first installation. |
| windowsPublisher | Upper-case certificate thumbprint, 40 hex characters. Both binaries must have a trusted publisher and timestamp. |
| windowsVersion, previousWindows | Three-component version strings. Require an increase and exact project agreement. Use 0.0.0 only for an initial package. |
| timestamp | Approved HTTPS timestamp authority origin. Use a reviewed provider supporting its root endpoint. |

## Commands

Run from the repository root with Python 3.10 or later. Supply the independently trusted digests, never values read back from a candidate as proof of approval. Use one scratch directory per build. Use the exact checkout at all four steps.

```powershell
. .\release\android-env.ps1
# Supply FV_SDK_NUGET and FV_NSIS_ARCHIVE as absolute paths on the trusted host.
python -B release/pipeline.py native $Plan $PlanDigest preflight
python -B release/pipeline.py native $Plan $PlanDigest build
python -B release/pipeline.py native $Plan $PlanDigest assemble $Scratch $BuildDigest $SignedApk
python -B release/pipeline.py native $Plan $PlanDigest verify $Candidate $ApprovedManifestDigest
```

1. Preflight validates the plan, project, Flutter version settings, SDK and NSIS. Check each exit status and stop on any failure. It does not contact a signing authority or attest possession of a certificate.
2. Build explicitly invokes Windows signing. It produces an unsigned Android APK, a signed Windows app, its signed installer and a record in a new scratch directory. Verify the public identity, flags, compatibility and artifact digests. Protect the resulting build record independently. A partial directory is not release evidence.
3. The signing authority checks the exact unsigned APK digest against the approved record. Sign the aligned APK with the approved certificate using modern APK signatures. No repackaging, changed manifest or code substitution. Return only the signed APK. Assembly rechecks the original inputs, Android signature, version, ABI, privacy flags and uncompressed contents excluding JAR signature metadata. It verifies both Windows files and their independent product versions, signatures, timestamps and hashes. Results receive a manifest in a new tmp/native directory. Only exact expected files are allowed. Failed directories must never be distributed.
4. Independently review the complete manifest and retain its digest outside the candidate. Recheck the signed files from an immutable copy before distribution. The gate checks compatibility with the current schema, contracts and locks. The approved record and trusted builder are essential. Local manifest hashing is not signed provenance. Approval of one client pair does not authorize a backend rollout, a physical test or any device installation.

## Incident or rollback

Stop distribution on drift, stale versions, key rotation, missing timestamps or validation errors. Retain the installed version and reconcile branch stock, pending work and access before resuming. Disable optional features server-side if necessary. Build a compatible higher-version recovery pair with the same trusted identities. Never reduce a previous-version floor or enable installer downgrades. Treat any rotation or store channel change as a separately reviewed migration.

## Local verification

Run `python -B release/test_native.py` and `python -B release/test_release.py` from the root. Use the Flutter and Android environment to run `python -B mobile/tool/release_try_on.py rehearse-store`. This uses a disposable Android key and intentionally locked .invalid inputs. Windows rehearsal uses a different product identity and no trusted signing. A simulated positive assembly exercises control flow only. Real publisher acceptance, timestamp service, deployment, live hardware and recovery on installed devices remain separate.
