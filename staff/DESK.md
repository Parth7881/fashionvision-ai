# Branch overview and owner controls · 5.03

With [5.04 imports](IMPORTS.md) enabled, the unpublished total also counts open supplier rows awaiting approval or publication. Apply migration 030 for this option. The editor grant is enforced by the new edition publication operation.

[API](../backend/openapi-desk.json) · [Migration](../database/migrations/029_branch_desk.sql) · [Local evidence](../PROJECT_MEMORY/work/2026-12-25-735-desk.md)

## Enable in a controlled environment

1. Back up and rehearse the database upgrade through 029 with the migration owner. Allow for table locks, version backfill and index creation. Verify PostgreSQL has the required time zones. Check the active owner can sign in and has a recovery route before allowing changes. Do not give staff the migration role.
2. Use [the trusted issuer and desktop origins](README.md) with FV_STAFF_DESKTOP=1 and FV_BRANCH_DESK=1. [Invitations and recovery](SETUP.md) use the separate FV_STAFF_SETUP flag. Existing role controls work without opening registration. The combined contract includes setup. Pair reviews have their [own switches](../backend/OUTFITS.md).
3. Build with VITE_FV_BRANCH_DESK=1 and the configured public endpoints. Match VITE_FV_STAFF_SETUP and VITE_FV_OUTFIT_REVIEWS to the enabled APIs. Regenerate both contracts before the build. No store data or private keys belong in the bundle. The desktop UI is verified in Chromium. Native packaging is a separate release step.
4. Verify the owner and a restricted account on a disposable branch. Confirm the branch ID and set the reporting time zone in Settings. The initial zone is UTC. Verify a known receipt, sale and return, then check the same accounts after switching branches. A refresh failure must hide the old numbers.

## Read the totals

One server statement produces the branch snapshot. Stock counts unsold pieces of currently published, unretired variants. A never-received variant is a subset of zero-stock variants. A retired edition drops out of availability. The last five publications use edition time and variant ID. The displayed revision is a stock revision, not an audit sequence. Unpublished drafts do not indicate that evidence review is complete.

Owners see all fields. Cashiers do not get drafts. Catalogue editors do not get sales or returns. Only owners receive the roster and can read history or change settings. Transactions count distinct sales, units count associated ledger rows and returns are separate events. Totals begin at branch-local midnight and end at the displayed snapshot. A zone change recalculates the day without changing recorded times. There is no payment total.

Overview refreshes every minute while open. In other panels the app verifies access every minute without replacing unsaved edits. Switching, locking and signing out clear the view. The server checks each call. On network failure check the last change in History before resubmitting. Offline displays and the physical phone may lag a remote revocation.

## Changes and recovery

- Confirm the exact member or device ID and branch before approving a change. Self-editing is blocked. Promote an active linked second owner before that owner disables the former one. Reinstating a disabled linked user and promotion are separate actions. Role changes invalidate the affected branch sessions. The editor grant is stored here. The [publication action](IMPORTS.md) rechecks the grant independently for new items and corrections.
- Shortening access can only move the deadline earlier. A pending renewal cannot escape the cap. Revocation uses the store logout operation. A replacement requires fresh enrolment. Check physical device cleanup separately.
- Review saved, conflicting and denied desk commands by actor, target and time. Use Older changes for the next 25. This log covers the desk change operation. Authentication errors, malformed requests, invitation and stock history are separate. Retrying the same operation with the same key does not duplicate a saved change. Refresh after a conflict. Restrict and monitor database access, request rates, conflicts, verification failures, lock waits and response times. Set retention and alert thresholds before rollout.
- To roll back, withdraw the enabled client and turn off FV_BRANCH_DESK. Keep 029 and the upgraded renewal and session checks. Do not restore old credentials, reverse revocations, disable an expiry cap or drop history. Verify branch access and existing device deadlines. Investigate inconsistent counts against the ledger before restoring service.

## Reproduce locally

From the root with the existing test dependencies run `python -B backend/export_contract.py`, `python -B backend/export_contract.py --desk` and `python -B backend/test_branch_desk.py`. In staff run `npm run contract`, `npm run build`, `npm test` and `python -B test/loopback.py`. The loopback test enables the optional screens with synthetic identities and an isolated PostgreSQL database. Use the release rehearsal in [the Linux guide](../backend/RELEASE_TRY_ON.md) with the local image and the --staff-setup check. Do not point these tests at a real branch.
