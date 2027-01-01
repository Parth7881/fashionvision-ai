# Request 167 · Android store pilot · Logout confirmation

## Scope

Workstream 1 stays open until an enrolled Vivo completes an actual store session against the pilot provider and backend. The owner has confirmed the offline walkthrough on Vivo. This increment checks what the phone reports when a local grant has already ended or the logout callback fails.

## Sources and decision

Shopify POS documents remote device management. OWASP calls for server-side invalidation on logout. Supabase's logout implementation deals with provider refresh tokens. In this app the store device grant has its own lifetime and revocation endpoint. Only a successful device revocation can confirm explicit logout. A local lock is still possible when the remote outcome is unknown. [Shopify POS devices](https://help.shopify.com/en/manual/sell-in-person/hardware/manage-pos-devices) · [OWASP session guidance](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html) · [Supabase Auth source](https://github.com/supabase/auth/blob/master/internal/api/logout.go)

Dart permits a callback to throw a value outside the Exception hierarchy. Exercise that boundary and the interval between the grant's expiry and delivery of its timer. Use synthetic data and a controlled clock. [Dart Error](https://api.dart.dev/dart-core/Error-class.html)

## Local verification

Claude Code Opus High authored [grant checks](../../mobile/lib/store_session.dart), [phone locking](../../mobile/lib/store_phone.dart) and the [grant](../../mobile/test/store_session_test.dart) and [Home](../../mobile/test/home_test.dart) regression tests. Codex reviewed the scoped response, applied the tests first and verified the result. The existing run completed during the interruption and was reused. CLI cost estimate USD 0.48. The handoff included the source findings and four Dart files with tools disabled. The G2 repository register check passed with 57 distinct references. GPT-6.3 Astra High suits review of this device access flow.

* All three new tests failed on the previous code. Closed and clock-expired grants could report success. A StateError from the logout callback escaped the Home handler.
* The updated client rejects both invalid grants before invoking the callback. An unexpected failure locks the session, prevents reuse and produces the generic message. The existing cancel test still preserves access. The Flutter analyzer was clean and all 94 Flutter tests passed.
* The manual fitting check passed. A separate [signed client run](../../mobile/tool/signed_loopback_test.dart) rejected a modified signature, enrolled the device, recovered a renewal, and denied the renewed credential after revocation by the local fixture. The fixture triggered revocation directly. The complete owner confirmation path through the app is still pending.
* Local runs used synthetic identities, an ephemeral signing key, FastAPI and disposable PostgreSQL. The live issuer, physical Vivo and deployment remain pending.

## Handoff and estimate

Next connect the owner-confirmed remote revoke and cleanup of abandoned enrolment to the pilot host. Verify the staff issuer, branch isolation and sign-in against the pilot backend. Finally check Android Keystore enrolment, logout, relaunch and device revocation on Vivo. Allow roughly 3–5 more focused sessions after this increment if the pilot environment and handset are available. Re-estimate after each verified step. This estimate covers workstream 1 only.

## TUMHARA KAAM

Continue mobile UI work. The current local logout checks require no phone installation. The physical acceptance run will need the Vivo and access to an authorized pilot test account.
