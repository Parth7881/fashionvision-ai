# Request 189 · Android pilot session 3

Workstream 1 active. Four outstanding phone scenarios follow the [first Vivo trial](2026-12-14-186-vivo-lock.md). The approved account remains the only confirmed staff identity with previous sign-in. No provider setting or store role change.

## Trial design and evidence needed

* [Shopify POS](https://help.shopify.com/en/manual/sell-in-person/hardware/manage-pos-devices) separates remote device logout from account management. Exercise the actual local store revocation operation from a second database transaction. Verify denial of a subsequent fitting and locked phone.
* [Supabase sessions](https://supabase.com/docs/guides/auth/sessions) and the [OWASP session guide](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html) inform the distinction between provider and store expiry. Bound a disposable test grant, delay a response across the deadline and confirm late data cannot unlock Home. Leave phone time and deployed defaults unchanged.
* Delay delivery of a committed enrolment while leaving the app, then verify the abandonment callback and database revocation. Test [retry status](2026-12-14-182-retry.md) through a controlled service outage and recovery. No real customer data.
* Consulted the [ASGI HTTP messages](https://asgi.readthedocs.io/en/latest/specs/www.html) and the installed [Uvicorn wrapper](https://github.com/Kludex/uvicorn/blob/main/uvicorn/middleware/message_logger.py) since the web viewer did not return the source. Use the send wrapper pattern without recording payloads or identifiers. Avoid a new network control API. Claude Code Opus High has the scoped host and API excerpts, synthetic fixtures and public references only. No phone or provider access from Claude.

## Local results

Claude Code Opus High authored the [trial wrapper](../../mobile/tool/usb_trial.py), [tests](../../mobile/tool/test_usb_trial.py) and opt-in [pilot hook](../../mobile/tool/usb_pilot.py). The two CLI runs reported USD 1.46 combined. The initial 13 passes and two direct read failures confirmed that the application role cannot query device rows. Corrected observation uses the disposable fixture connection. Revocation still uses the restricted service connection with a separate owner transaction. Retained the original renew_until filter and assertion since seeded rows also have expires_at. Verified actual catalogue and renewal paths. No new database grants or API endpoints.

Codex verified 49 API, 16 database, 15 trial and four Flutter TLS checks. Ruff clean on the three files. The local HTTPS outage returned 503, then 401 without login once the outage ended. The updated ARM64 APK built and verified under Android signature scheme v2. The first verification pipeline cut the output short, so verification was repeated without truncation. No phone was detected at the APK check. The four on-device outcomes cannot be inferred from these laptop checks.

## Next supervised sequence

Use FV_USB_TRIAL=1 only with the disposable fixture. A restart needs a new APK with its matching public certificate. Check phone model and existing package, update only the pilot, preserve the walkthrough. Use one device and one case at a time. In tmp/fv171 use arm with abandon before sign-in and leave during the seven-second response delay. Verify owner logout and revoked state. Then expire before fresh login and compare the six-second test grant to the eight-second delayed active read. Verify expiry and restored defaults. Next use a normal sign-in and unavailable during Shirt and Retry. Restore availability, confirm recovery, then arm revoke before another fitting. Check actual HTTP denial and the phone lock. Keep evidence limited to labels and statuses. Remove the mapping and stop the host after the trial. No release deployment.

## TUMHARA KAAM

Connect the Vivo for the supervised checks when prompted. Enter the test credentials only on the phone.
