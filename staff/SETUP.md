# 5.02 · First branch and staff invitations

[API](../backend/openapi-staff-setup.json) · [Schema](../database/migrations/028_staff_setup.sql) · [Evidence](../PROJECT_MEMORY/work/2026-12-25-734-setup.md)

## Preparing a branch

Apply the ordered migrations through 029 before updating any API replicas, including instances with setup disabled. The shared proof check also protects ordinary staff sign-in and device enrolment. Use a dedicated staff issuer with verified accounts and the [server configuration](../backend/README.md#staff-sign-in-and-branch-selection). Account registration and identity verification belong to the provider. Use a dedicated issuer per environment. Never transfer an issuer's outstanding invitations to another issuer. Restrict network access to managed staff clients and set request limits at the trusted ingress and provider. Use synchronized clocks.

Enable FV_STAFF_DESKTOP=1 and FV_STAFF_SETUP=1 with complete issuer configuration. Set VITE_FV_STAFF_SETUP=1 in the [desktop build](README.md). Leave the optional review flags independent. The six additional routes default off. An unlinked authenticated staff identity can check its inbox without receiving any store data beyond its own invitations. Sign-in shows a staff ID. The operator must independently check the identity and branch authorization against the approved store record before granting first ownership.

## Provisioning desk

Only a dedicated audited login may assume fv_setup. Never grant this role to the application login. Use a protected parameterized PostgreSQL client with a separate service profile. Allocate a durable approval UUID before sending. Bind the exact issuer, the verified subject UUID and the approved branch name. Keep the approval ID in the operator's record. Do not reuse an approval for a different store.

```sql
BEGIN;
SET LOCAL ROLE fv_setup;
SELECT fv.approve_branch($1::uuid, $2::text, $3::uuid, $4::text);
COMMIT;
```

The placeholders above are bound by the database driver. To withdraw a pending owner invitation, call `SELECT fv.withdraw_branch($1::uuid)` under the same role. False means no pending approval was withdrawn. Inspect the audit record before issuing a replacement. A repeat of a still-pending identical approval returns its original ID. A consumed or withdrawn ID cannot be reissued. Use a fresh ID only for a separately authorized action.

1. Sign in and refresh invitations. Check name, role and expiry. Creating the branch as owner commits a new store, link if needed, first membership and receipt in a single transaction. After a lost response refresh the directory before doing anything else. Select the branch to obtain a short-lived session.
2. For employee access, the owner opens Invite staff and confirms the exact staff ID and branch role. Cashier and catalogue editor are the only choices. Pending invites appear in the recipient's inbox. No email invitation is sent. Invites expire after 24 hours. Cancel at the issuing branch. Cancellation after acceptance cannot remove membership. Owner authority and recipient identity are checked during acceptance. Role changes and reactivation require separate administration.
3. Historical accepted and cancelled offers stay private in PostgreSQL. Audit by approval ID, author or operator login, subject, timestamp and accepted account. Restrict retention and reporting to authorized administrators. Never copy identity claims or codes into logs.

## Password recovery

Configure the issuer's recovery email template with the numeric `{{ .Token }}` value, provider limits, SMTP and expiry. Support 6–10 digit codes and passwords of at least 12 characters. The app requests and verifies the recovery code and updates the password directly at the configured provider. Use existing code after returning to a hidden window. Passwords and codes never enter the store API. A recovery response does not open a branch. After verification the app attempts global provider sign-out and revocation of this account's store grants, including when the password change fails. The server rejects earlier proofs by issuance time even after the setup flag is turned off. A fresh sign-in in the same timestamp second may need to wait until the following second.

Provider and local revocation are separate operations. On interruption or an uncertain result, verify both before reopening access. Provider-side changes outside this client need a separate revocation process. Disable the affected staff link and invalidate provider sessions during investigation. Already enrolled store devices have their own lifecycle. Roll back by withdrawing the client feature first, then disabling the server flag. Keep the migration and the revocation-aware backend. Review outstanding offers before re-enabling.

## Verification

From the repository root run `python -B backend/test_staff_setup.py` and `python -B staff/test/loopback.py`. The latter simulates the identity provider and uses local PostgreSQL. For an isolated candidate with the backend test dependencies installed, follow the [Linux build procedure](../backend/RELEASE_TRY_ON.md) and run `python -B backend/test_linux_release.py IMAGE --staff-setup` on Docker Desktop Linux. Check real delivery, failed recovery, kiosk privacy, native WebView, installer, device policies, monitoring and operational recovery separately before a rollout.
