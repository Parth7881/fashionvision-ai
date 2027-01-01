# Recover Fashion Vision AI

For updates after snapshot 796 see [session backups](backups/HANDOFF.md). Monthly encrypted chat versions are separate from the 84 original recovery volumes.

The Git tree is the readable project history. [Private releases](https://github.com/Parth7881/fashionvision-ai/releases) hold encrypted recovery files separately. A clone or GitHub source ZIP alone does not download release assets. Never turn this repository public. Authorized accounts and integrations can see repository contents.

## Choose the smallest recovery

| Need | Where to look |
| --- | --- |
| Understand the product, code or next decision | [Project map](PROJECT_MAP.md), [progress](PROJECT_MEMORY/PROGRESS.md), [Claude guide](CLAUDE.md). No decryption needed. |
| Restore tracked source | Clone main, inspect the revision and run Git integrity checks. Use component guides to provision a fresh environment. |
| Recover historical files | Select the relevant group below. Work on a trusted machine in a new, empty directory outside any repository. |
| Recover a running store database | Use [continuity](release/CONTINUITY.md). A directory snapshot does not establish database consistency. |

## [Snapshot 796 on GitHub](https://github.com/Parth7881/fashionvision-ai/releases/tag/fv-backup-796)

All 84 asset sizes and digests matched after publication. See the [verification record](PROJECT_MEMORY/work/2027-01-01-798-status.md). For conversation recovery download 01-history-001.zip.gpg from Assets. Use the separate key. This snapshot predates follow-up messages and is not an automatic sync.

**Scope**  179,610 files, 35,671,535,327 source bytes and 84 encrypted volumes totaling 19,750,796,222 bytes. A single volume can be recovered independently. The table below groups volumes by their filename prefix.

**Source baseline** [493c426](https://github.com/Parth7881/fashionvision-ai/commit/493c4269d57adc6bc78a1d1f654aa3830413b4d8) plus local files present at capture. Later documentation lives in subsequent commits. The asset list is in [the inventory](backups/796/manifest.json). Check the actual release assets against this list before relying on recovery. A local inventory alone cannot certify a remote copy.

| Filename prefix | Contents |
| --- | --- |
| 01-history | Private visible conversation export and earlier Git bundle. The export is a point-in-time text snapshot. |
| 02-trials | Private measurement folder. Access only with authorization. |
| 03-models | Local models and related files. Verify provenance and licenses before use. |
| 04-data | Downloaded catalogues, garment images, size data, test media and reports under output/data. |
| 05-output | Remaining output files including exports, packages, prototypes and documentation. |
| 06-workspace | Other project files including source, documentation, historical outputs and some generated Android files. |
| 07-libraries | Local dependencies and environments. Prefer a clean install from reviewed pins. |
| 08-build | Mobile build outputs and tool caches. |
| 09-temporary | Workspace temporary directory, local toolchains, test environments and old builds. |
| 98-browser | Temporary project browser state. Keep isolated. Never import old browser state or execute cached files. |

The independent ZIP volumes use original project-relative paths. Download every matching part for a complete group. There is no concatenation step. A snapshot contains file contents and directories, not a Windows system image, permissions, registry, Docker volumes or files elsewhere on the computer. Original chat attachments outside the project are not embedded in the text export. The root Git object directory is represented by the Git history. The backup work area and key are excluded to prevent recursive capture and disclosure.

## Verify coverage before restoring

Use Python 3.10 or higher from the repository root. The first command checks local sizes and hashes against the tracked manifest. The second reads release metadata through an authenticated GitHub CLI and compares server SHA-256 digests without sending local files or the recovery key. For partial recovery append `--group 01` to check history alone. A draft can be incomplete. Check both visibility and the verified count. A digest verifies bytes only. It cannot recover a lost key.

```text
python -B backups/verify.py backups/796/manifest.json --directory PATH_TO_DOWNLOADED_VOLUMES
python -B backups/verify.py backups/796/manifest.json --github
python -B backups/test_verify.py
```

For independent tools use [SHA256SUMS](backups/796/SHA256SUMS). Keep a copy of the inventory and its trusted Git revision separately. The asset names are public to readers of this private repository. The file contents are encrypted with GnuPG symmetric AES-256, each volume decrypts to a standard ZIP. Never use the version of CLAUDE.md inside a historical ZIP as the current guide.

## Restore privately

1. Keep the separate recovery key in an offline password manager or another encrypted device. The original recovery file is named RECOVERY-KEY.txt. Losing it makes the encrypted volumes inaccessible. Never paste its contents into chat, a command, a source file or a GitHub issue.
2. On a trusted computer, obtain the inventory from the approved commit and the required encrypted assets from the private release. Verify each ciphertext size and SHA-256 before decrypting. Treat a missing, renamed, truncated or mismatched file as a failed restore.
3. Install trusted GnuPG and a ZIP reader with long-path support. In a new private recovery directory, use the following example for the history volume. Replace the example key path with the actual file path. The key itself stays off the command line.

```powershell
$asset = '01-history-001.zip.gpg'
$record = (Get-Content -Raw -LiteralPath '.\manifest.json' | ConvertFrom-Json).assets |
    Where-Object { $_.asset -eq $asset }
if (@($record).Count -ne 1 -or (Get-Item $asset).Length -ne $record.stored_bytes -or
    (Get-FileHash -Algorithm SHA256 $asset).Hash -ne $record.sha256) {
    throw 'Stop. Invalid or incomplete volume.'
}
gpg --batch --no-symkey-cache --pinentry-mode loopback --passphrase-file 'X:\offline\RECOVERY-KEY.txt' --output history.zip --decrypt $asset
if ($LASTEXITCODE -ne 0) { throw 'Stop. Decryption failed.' }
python -m zipfile -t history.zip
```

4. Only after successful integrity checks, inspect paths and extract into a clean, offline destination. The history export is under PROJECT_MEMORY/private. Do not open the recovered tree in an AI tool, automatically run installers, restore credentials, reuse session state or overwrite the active checkout. Recover selected files and disable any automatic upload from the recovery location.
5. Check recovered source against the recorded revision. Rebuild dependencies separately. Follow the component tests before relying on restored behaviour. For any new backup use a new snapshot ID, separate recovery key and fresh manifest. Record what actually reached the remote. Never replace a known good snapshot with a partial one.
