# Fashion Vision AI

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

Do not use Git for live database backups, raw conversation history or private keys. Never infer a successful deployment, external replication or live accuracy from passing local tests.
