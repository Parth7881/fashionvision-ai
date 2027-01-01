# Customer accounts and saved visits

Enable the [restricted HTTPS gateway](../release/GATEWAY.md) in account mode only with the matching customer configuration. Keep device approval on the private store service.

[Contract](openapi-customer.json) · [Migration 036](../database/migrations/036_customer_account.sql) · [Adapter](fashion_api/customer.py) · [Browser](../staff/guest/account.tsx) · [Guest prerequisite](GUEST.md)

## Enablement

The deployment remains off until provisioned. No test identity, test email adapter or private key is in the backend image. Roll forward by applying database migrations through 036 first, then upgrading the expiry service, then deploying the matching API and browser assets. The new worker calls customer_cleanup even in guest-only mode. Health-check it with an assigned expiry login. Keep the public routes closed until the following checks pass.

Use a separate hosted Supabase customer project, independent of staff. Use a six-digit code in the email OTP template, set the provider validity to five minutes or less, and confirm registration and existing-user templates both deliver codes. Review [Supabase passwordless email](https://supabase.com/docs/guides/auth/auth-email-passwordless) and [JWT signing](https://supabase.com/docs/guides/auth/jwts). Provision these on the service through deployment secret management. Do not add them to the frontend or a repository.

| Setting | Required value |
| --- | --- |
| FV_GUEST_ORIGIN | Canonical HTTPS origin for [guest access](GUEST.md) |
| FV_CUSTOMER_ISSUER | Exact https://<project-ref>.supabase.co/auth/v1 address for the customer project |
| FV_CUSTOMER_JWT_KID | Pinned active ES256 signing key ID |
| FV_CUSTOMER_JWT_PUBLIC_KEY | Matching P-256 public key in PEM format |
| FV_CUSTOMER_PUBLISHABLE_KEY | Customer project publishable key with sb_publishable_ prefix |
| FV_CUSTOMER_TOKEN_KEY | Separate server-only random key, at least 32 bytes encoded as hex, identical on all replicas |

The four customer pin settings use the existing pinned verifier. The fifth customer setting selects the public provider API. No service-role key required. Omitting all five preserves guest-only access. Partial settings fail startup. Replace the entire pin set in a coordinated rollout when rotating the signing key. The local session lifetime is bounded by the verified JWT expiry and fifteen minutes. No provider refresh tokens are kept. Signing out closes the current application session. Provider-side revocation outside this service can take up to the remaining local session lifetime to take effect.

## Request boundaries

- At the public gateway add GET /account, /account/access and /account/visits/{id}, the declared /v3/account operations and only POST /v3/reservations/{id}/save to the [guest allowance](GUEST.md). Do not expose device approval, staff, inventory, development claim or account lookup routes to the guest origin. Allow private outbound TLS to the pinned issuer for /otp and /verify. Pass only the email and the provider-required login fields. Keep full request paths, codes, identities, notes, request bodies, cookies and CSRF values out of telemetry.
- Apply per-client connection and abuse budgets at the trusted edge. On the backend, sends have shared PostgreSQL limits of 120 per minute globally, one per address per minute and five per address per hour. Verification has five attempts per challenge and ten per address per fifteen minutes. These are deployment defaults. Measure the busiest branch before changing them. The provider can impose stricter limits.
- A challenge cookie is HttpOnly, Secure, host-only and SameSite Strict. State changes check the exact Origin and same-origin custom header. Verification, owner reads and consent changes also check a session-bound CSRF token. Challenge email is bound by a keyed digest. A valid signed token must match the email and confirmed user, issuer, key, audience, subject, session, role and expiry. Session rotation consumes the challenge. Ownership uses issuer and subject. An email alone never restores visits.
- Login and registration grant no saving permission. On a current approved guest visit, the explicit action saves the ranked list once. The initially unchecked option allows future approved reservations in that signed-in browser session. The grant must start after consent. Disabling it or ending the session closes that path. The save request locks the current session, fitting and pass. An identical retry can use its short-lived receipt. Guest reads end on save. A late login can open prior history only. Logout also clears that browser's guest binding.
- History pages use a descending cursor and ten visits per page. Saved visits contain product presentation, look identifiers and references to original chart approvals. Stock and chart eligibility are rechecked on each open and while visible. A changed pairing policy or stock quarantine can prevent reopening. History still permits deletion. No raw observations, try-on photos, QR token or provider tokens are copied to history.
- Edits require the current version. Deletion requires explicit confirmation, current version and a unique operation UUID. It removes the saved copy, note, favourite, saved item records and retry receipt in a single transaction. A separate owner-only deletion receipt lets the browser recover an interrupted reply. A stale save cannot resurrect the visit. This operation removes a saved visit. The independently active store fitting, account identity and any separately consented media have their own lifetimes.
- Expiry sweeps remove expired sessions, throttle rows and save receipts in batches, plus deletion receipts after 30 days. The receipt lifetime is an initial operational choice. Part 8 restore procedures must reconcile deletions before exposing restored data and align the backup horizon with durable deletion records. Do not claim backup erasure from an online delete.

## Local checks

Use the pinned local dependencies and isolated databases from [test setup](README.md). Build the richer schema for TypeScript even when deploying in guest-only mode. Guest-only HTML omits the account switch. The service exposes no customer account endpoints in that mode.

```powershell
& '.\measurement\.venv\Scripts\python.exe' -B backend/export_contract.py --customer
Push-Location staff
try { npm.cmd run guest:build } finally { Pop-Location }
& '.\measurement\.venv\Scripts\python.exe' -B backend/test_customer.py
& '.\measurement\.venv\Scripts\python.exe' -B backend/test_guest.py
& '.\measurement\.venv\Scripts\python.exe' -B backend/test_guest_browser.py
python -B database/test_database.py
python -B backend/test_api.py
python -B backend/test_branch_desk.py
python -B backend/test_release_package.py
```

The [mail fixture](test_customer.py) intercepts provider HTTP requests in process and signs synthetic tokens with an ephemeral key. It never sends an email. The [browser tests](../staff/guest/browser.mjs) exercise the bundled client on local HTTPS. A real provider, SMTP delivery, target browsers, physical scan, real load, and a restore rehearsal are separate release checks.

## Operations

Track aggregate OTP errors and 429s, verification duration, rejected saves, changed chart/stock refusals, deletion recovery, session cleanup and expiry worker health. Avoid per-customer metric labels. Verify rollback first in staging. Stop new codes and saves, finish pending deletion checks and deny account reads at the edge before disabling the customer configuration. Keep all migrations, owner data, deletion history and the new expiry worker. Guest-only mode must still exclude legacy sharing. Do not substitute a mock provider if the real service fails.
