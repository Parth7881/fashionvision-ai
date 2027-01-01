# Owner reports and Windows handoff · 5.07

For a combined P1 and P5 build use [managed native release](../release/NATIVE.md). Check the signed installer and app separately, including product name and both embedded versions. A rehearsal cannot establish publisher approval.

[Implementation record](../PROJECT_MEMORY/work/2026-12-26-741-reports-windows.md) · [Branch desk](DESK.md) · [Sales](COUNTER.md) · [Reporting SQL](../database/migrations/033_owner_report.sql) · [UI](src/reports.tsx)

## Report scope

Apply migrations through 033 before enabling the reporting client. Use FV_STAFF_DESKTOP=1 and FV_BRANCH_DESK=1 with VITE_FV_BRANCH_DESK=1. Sign in to the intended branch as owner. Open Reports. Choose Today, 7 days, 30 days or 90 days. The newest row includes activity up to the displayed observation time. Refresh before comparing with another screen. Authorization is checked server-side on every read. The report has no customer identifiers, body measurements, item tags, employee names or images. Its contents stay in memory.

The GET /v2/desk/report?days=7 API uses the current reporting zone and one PostgreSQL statement snapshot. Changing that zone regroups past events. Today is a partial day. The server starts at local midnight on the first day and compares UTC timestamps through its observation time. Missing calendar days are explicitly filled when no activity occurred. A missing, duplicate, unsorted, foreign or invalid response cannot supply the dashboard. Check the branch, network and session if a refresh fails. No automatic export or printing.

| Display | Interpretation |
|---|---|
| Sales and units | One confirmed sale can move multiple piece tags. Cancelled reviews never contribute. |
| Returns and net | Restock and placement on inspection hold each count a returned piece on receipt. Release and write-off are later movements. Net units can be negative when a prior sale comes back. |
| Holds | Placement, release and write-off are period flows. Current held stock is in the inspection queue. |
| Fitting starts | Count each fitting record once by its starting day, including unfinished sessions. This is not a unique person count. |
| Linked fittings | Numerator counts distinct starts in this period that received a linked sale in this period, on or after their start. Multiple receipts for one visit contribute one linked fitting. A later return does not erase the purchase. |
| Sales with a link | Count receipts by their sale date. An older fitting may be linked to a current sale. The counter intentionally records anonymous sales. A low link count cannot establish conversion. |
| Absent evidence | Display impressions, observed physical try-ons, ratings and revenue lack a reliable source on this route. Revisit only after a reviewed event producer and collection policy exist. Never infer these from a generated preview, a shortlist, a fitting start or a sale. |

## Build controls

The [package runner](tools/package.mjs) uses the installed CLI, the Rust lockfile and explicit command-line mode. From staff, use a clean Windows build host and a separate target for each retained package. Restore the exact npm lock, install the pinned build prerequisites, run npm run contract, inspect the diff and run npm test. Use a fresh, trusted build account and a reviewed source checkout. Do not place .env files here. Do not include personal files, device evidence, service secrets, private certificates or a signing password. The staff build enables the matching optional features together. Verify all server flags and the HTTPS origin allowlist first.

- **Local packaging check** — npm run package:rehearse uses two .invalid endpoints and a dedicated app identifier. Its credentials cannot reach a live provider. Do not distribute this artifact or treat it as a signed release.
- **Controlled release** — npm run package:signed requires approved public VITE_FV_API, VITE_FV_IDENTITY and VITE_FV_PUBLISHABLE values, an approved FV_WINDOWS_CERT certificate thumbprint, an HTTPS FV_WINDOWS_TIMESTAMP endpoint and the corresponding publisher identity provisioned on the signing host. No key is accepted through chat. Guard the build host and review the two exact endpoints separately. Structural validation cannot attest to ownership of a domain.
- Both modes target current-user NSIS with downgrades blocked. The bootstrapper needs network access to obtain WebView2 when missing. A successful native build is separate from installation. Do not assume offline installation support.
- Output goes to the release directory under CARGO_TARGET_DIR or src-tauri/target. Keep the executable, installer and staff-signed.json together. The signed mode checks both Authenticode signatures, signer and timestamp. Any failed step quarantines the entire output, including any installer left on disk. Only promote the exact approved bytes. A manifest hash alone does not establish trust.

### Reproducing the local rehearsal

The December rehearsal used the Windows GNU x64 host, Rust and Cargo 1.101.0, the matching WinLibs GCC 16.2.0 POSIX MSVCRT toolchain and the checked-in dependency locks. [Digests and build notes](../PROJECT_MEMORY/work/2026-12-26-741-reports-windows.md) identify the local downloads. The compiler cache and local binaries are transient. Restore the public dependencies independently on a clean builder. Do not treat a project cache as trusted on another host.

The following PowerShell example assumes those reviewed tools and Cargo dependencies are already available in the project-local cache. Run in a fresh process from the project root. Use a new target directory for each retained artifact. The bundler may still need to obtain its own NSIS utilities and WebView2 bootstrapper.

```powershell
$native = Join-Path $PWD 'tmp/staff741'
$env:RUSTUP_HOME = Join-Path $native 'rustup'
$env:CARGO_HOME = Join-Path $native 'cargo'
$env:Path = "$native\mingw64\bin;$env:CARGO_HOME\bin;$env:Path"
$env:CARGO_TARGET_DIR = Join-Path $native ('candidate-' + [guid]::NewGuid().ToString('N'))
$env:CARGO_TARGET_X86_64_PC_WINDOWS_GNU_LINKER = 'gcc.exe'
$env:CARGO_BUILD_JOBS = '3'
$env:CARGO_NET_OFFLINE = 'true'
$env:CARGO_PROFILE_RELEASE_OPT_LEVEL = '1'
$env:CARGO_PROFILE_RELEASE_DEBUG = '0'
$env:CARGO_PROFILE_RELEASE_CODEGEN_UNITS = '32'
$env:CARGO_PROFILE_RELEASE_STRIP = 'symbols'
$env:CARGO_PROFILE_RELEASE_LTO = 'false'
Set-Location staff
node tools/package.mjs rehearse
```

## Update and recovery

There is no automatic background updater or unattended restart. Use supervised, signed full packages. No live host was changed. Before promotion or recovery, verify both files with [verify-release.ps1](tools/verify-release.ps1). Supply the approved manifest SHA256, publisher thumbprint and release version from an independent trusted approval record. The verifier never launches executables. Verify the installed executable against the same hash after installation.

1. Test clean installation and upgrade on controlled Windows machines with and without WebView2. Check keyboard and scanner input, label printing, lock/resume, sign-out and revocation. Challenge invalid signatures, a different publisher and older versions. Retain a known-compatible source revision and the supporting server schema.
2. For each affected store, let staff finish active work. Pause all new writes at ingress and wait for in-flight writes to settle. Run [check-drain.sql](tools/check-drain.sql) using the authorized maintenance connection and stop on any error. It checks all branches. Missing permissions must fail. A read-only query cannot freeze traffic by itself.
3. If the check blocks, keep the current build. Reopen only supervised recovery access. The original staff member signs in to the same branch, confirms or cancels outstanding reviews, reconciles physical receipts and closes acknowledged transactions. Never recreate a transaction under a new ID. Pause writes again and rerun the check.
4. Stage one approved terminal. Verify the branch, current revision, receipt lookup, pending work, stock totals and reporting period. Expand only after approval. On any discrepancy, stop rollout and preserve the ledger. Disable incompatible writers. Rebuild the last known compatible source with a higher release version and validate its signed package through the same gates. Never downgrade stock data, reverse a confirmed sale through an installer, or enable a legacy writer over inspection holds.

## Local checks

From the project root run python -B backend/test_reports.py, python -B database/test_disposable.py, python -B database/test_database.py, python -B backend/test_api.py and python -B staff/test/loopback.py separately. Run the staff Node tests and staff/test/package-denial.ps1. The restart case recreates the API application over the existing database. It does not simulate an OS crash or a Windows update. The simulated issuer and Chromium checks do not establish real hardware behavior.
