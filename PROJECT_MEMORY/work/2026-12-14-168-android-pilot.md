# Request 168 · Android store pilot · Session 1 of 2 targeted

The owner wants the remaining Android work grouped into two sessions to conserve context. Session 1 combines the backend, client, and automated checks. Session 2 targets the configured staff service, HTTPS pilot server and real Vivo. The estimate depends on access and test results. Confirm completion only with the enrolled phone evidence. The eight delivery numbers stay stable.

## Evidence and trade-offs

* Shopify POS lets an administrator choose the specific device to log out. The Supabase Auth implementation supports provider session scopes. The Fashion Vision app needs the store installation revoked independently, including its active fitting. Adopt the existing database revocation procedure for the named device. [Shopify POS](https://help.shopify.com/en/manual/sell-in-person/hardware/manage-pos-devices) · [Supabase Auth implementation](https://github.com/supabase/auth/blob/master/internal/api/logout.go)
* Ask the owner to sign in again for manual logout. Verify the provider token on the API and resolve the live subject and store membership in the same transaction as revocation. Use the restricted function search path and explicit database grants. Browser sessions and the staff software have their own lifetimes. [OWASP authentication](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) · [PostgreSQL functions](https://www.postgresql.org/docs/current/sql-createfunction.html)
* Claude Code Opus High independently reviewed the approach. Its proposed device self-revocation would grant every active phone a way around staff confirmation. For a login abandoned while setup returns, use only the transient setup authority for that device. For approved access, drop setup proof before normal traffic. Native key creation already generates a new pair. Test replacement on the real handset. [Installation channel](../../mobile/android/app/src/main/kotlin/ai/fashionvision/store/InstallationChannel.kt)
* Keep the existing app theme, large controls, explicit Cancel and system Back. Review prompt lifetime at background and expiry. [Impeccable Android guidance](../../tools/design/IMPECCABLE.md) · [Flutter dialog lifecycle](https://api.flutter.dev/flutter/material/showDialog.html)

## Live staff service

On 14 December 2026 the owner selected the connected Supabase organization and approved a separate project in Mumbai at the quoted USD 0/month. Supabase returned ACTIVE_HEALTHY for `fashionvision-staff-pilot` in `ap-south-1`. The project has a publishable client key. The public JWKS endpoint returned one ES256 P-256 signing key compatible with the API's expected algorithm. The API needs a trusted issuer, public key pin and separate private backend configuration. Authentication, a linked owner, HTTPS hosting and physical Android signing need their own tests. No live store or customer records were imported. The project quote covers Supabase project creation only. [Signing keys](https://supabase.com/docs/guides/auth/signing-keys) · [Client key guidance](https://supabase.com/docs/guides/api/api-keys)

## Local API verification

The [new migration](../../database/migrations/010_owner_logout.sql) and [owner endpoint](../../backend/fashion_api/enrolment.py) reuse the device revocation transaction. One test initially passed the status code as a store ID. Other checks hit a disposable PostgreSQL timeout. Claude corrected the test call. Codex removed the failed fixture's empty data directory and log, then ran the complete suite against a fresh cluster. All 49 API and 16 database checks passed. The schema export matched 31 operations and 23 page IDs. The registry verified 57 entries. No live migration was performed.

## Android verification and next session

Claude Code Opus High reviewed the design and authored the implementation, tests and corrections. Total reported CLI estimate across six calls was USD 5.02. Codex reviewed the changes, exported the contract and ran verification. The handoffs used scoped code and public references. Claude had no access to the live project or device. Use GPT-6.3 Astra High for coordinating the remaining integration and Opus High for code.

* The [pilot entry](../../mobile/lib/pilot.dart) uses the existing branch chooser and installation signer. It validates the store and device on the logout receipt. An accepted grant releases setup authority. Abandonment makes a bounded cleanup attempt. If the network remains unavailable, the local lock cannot confirm remote cleanup.
* Initial analyzer errors, incorrect fixture counts, wrong-store fixture setup and idle prompt dismissal were corrected. All 13 [pilot widget tests](../../mobile/test/pilot_test.dart) and the complete suite of 109 passed with clean analysis. These tests inject the identity adapter. The [signed integration check](../../mobile/tool/signed_loopback_test.dart) exercised two devices with a synthetic owner, real local HTTP and disposable PostgreSQL. A device bearer could not revoke itself. A valid owner logout invalidated the second bearer. Both signed and manual fitting checks passed on final code.
* The custom output path failed to write shader files. The Flutter default output directory produced the ARM64 debug bundle from `lib/pilot.dart`. This was a locked build without live settings. ADB listed zero connected phones. No new APK installation or backend deployment took place.
* Next choose authorized hosting for FastAPI and its database, configure issuer and secrets on the server, link a test owner, and build the configured pilot. On Vivo verify Keystore signing, branch access, cancel, confirmed logout, remote revocation, network loss, pause, expiry and restart. Record any failed check before revising the estimate.

## TUMHARA KAAM

Supabase is connected. Have the Vivo available for the physical trial. The local tests use temporary identities.
