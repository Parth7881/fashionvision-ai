# Request 756 · 26 December · production software review

## TUMHARA KAAM

No action. Review only. No delivery session added. Production sign-off, live checks, credentials and possible subsequent fixes are excluded.

Inspected [Session 101](2026-12-26-755-release.md), [scope](2026-12-26-749-dependencies.md), [build lane](../../release/pipeline.py), [native builds](../../release/clients.ps1), [stack](../../release/compose.yaml), [rules](../../release/alerts.yml) and [recovery](../../release/README.md). Local rehearsal completion does not remove these production dependencies.

- 1 and 5. Connect a production-configured Android target and release signing checks, signed staff mode and artifact verification into the release lane. [Windows signed mode](../../staff/tools/package.mjs) exists separately. [Android](../../mobile/lib/pilot.dart) defaults locked without configuration.
- 2.1. [Selected instrument](2026-12-25-727-store-depth.md) needed to finish the actual trigger, synchronized frame association, registration and cancellation driver. The registered server and synthetic interface already exist.
- 3 and 6. [Branch preview checks](../../backend/RELEASE_TRY_ON.md) and [stock audit](../../database/audit_stock.sql) have commands. Scheduled invocation and corresponding alerts are absent from the integrated stack.
- 7. [Guest](../../backend/GUEST.md) and [account](../../backend/CUSTOMER.md) allowlists require the actual restricted HTTPS gateway configuration. 
- 8. Production release approvals, signed provenance, native and OS inventory and policy checks, alerts delivery path, managed offsite WAL recovery and an independent receipt witness plus routing and drain orchestration are beyond the local tools. Some need the target infrastructure choice. No distinct ranking code gap identified for the current rule-based scope in 4.

Local source review. No new third-party tool, implementation, account access or deployment. Codex direct review. GPT-6 High recommended for cross-component work.
