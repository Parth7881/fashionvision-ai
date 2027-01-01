# Fashion Vision AI

[Ongoing private backups](backups/HANDOFF.md) cover reviewed commits and changed text conversations. Restore the full workspace separately with the [recovery guide](BACKUP.md).

A store fitting assistant for Android, a Windows staff desk and a private customer website. The backend controls fit evidence, stock, permissions and sharing.

**Start with the [eight-part project map](PROJECT_MAP.md)** to trace a fitting. For the most recent result, open the first entry in [progress](PROJECT_MEMORY/PROGRESS.md). The [Claude guide](CLAUDE.md) explains what to read, what to verify and when to stop.

| If you need to… | Open |
| --- | --- |
| Understand a change | [Decisions](PROJECT_MEMORY/DECISIONS.md) and [dated evidence](PROJECT_MEMORY/work) |
| Check the last engineering audit | [Scope](PROJECT_MEMORY/work/2026-12-30-784-audit.md) and [recovery results](PROJECT_MEMORY/work/2027-01-01-792-recovery.md) |
| Recover project files | [Backup and recovery](BACKUP.md) and [verified encrypted backup 796](https://github.com/Parth7881/fashionvision-ai/releases/tag/fv-backup-796) |

**Release status**  Local verification is recorded per task. The physical depth setup, garment fit evidence and deployment still require separate decisions. No camera, live test or release is authorized by opening this repository.

## Component guides

Start at [current status and handoffs](PROJECT_MEMORY/PROGRESS.md), [design decisions](PROJECT_MEMORY/DECISIONS.md) and [architecture](ARCHITECTURE.md). The [build plan](PLANS.md) and [production contracts](architecture/production/README.md) describe responsibilities across the eight parts.

| Area | Runbook |
| --- | --- |
| Storage and API | [PostgreSQL](database/README.md) and [backend](backend/README.md) |
| Measurement and preview | [Capture](measurement/README.md) and [preview lab](preview_lab/README.md) |
| Clients | [Mobile](mobile/README.md) and [staff](staff/README.md) |
| Operations | [Release](release/README.md), [continuity](release/CONTINUITY.md) and [incident recovery](release/INCIDENT.md) |

## What the repository preserves

The first commit imports the existing local working tree through request 791. Earlier work is represented by dated project notes and file contents. It has no reconstructed commit history. Later commits record explicit checkpoints. Git does not continuously save edits or push changes on its own.

The repository contains source, migrations, contracts, tests, selected application assets, historical prototype code, project notes and selected verification summaries. Keep it private. The [exclusions](.gitignore) separate private conversation exports, input media, raw trial data, downloaded catalogues, model weights, credentials, local databases, dependency environments and generated builds. Some historical links and media fixtures refer to local-only assets. Recreate environments from component runbooks and provision authorized assets separately. Do not infer that a checkout is a working deployment.

## Recovery of the source tree

For a complete offline Git bundle, use an empty destination on a trusted system. Verify the resulting commit and compare the original release input fingerprint after restoring dependencies. A bundle on the same disk does not protect against device loss.

```text
git clone --branch main PATH_TO_BUNDLE NEW_WORKSPACE
git -C NEW_WORKSPACE fsck --full
git -C NEW_WORKSPACE log -1 --oneline
```

Keep live database backups, plaintext chat and private keys out of the Git tree. The encrypted workspace recovery volumes are separate release assets. Never infer a successful deployment, external replication or live accuracy from passing local tests.
