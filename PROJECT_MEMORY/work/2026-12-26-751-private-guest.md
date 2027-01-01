# Session 99 · Private QR and guest results · 751 · 26 December 2026

[Eight parts](../production-99.html) · [Board](../s7-02-board.png) · [Release steps](../../backend/GUEST.md) · [Claim](../../output/capture/guest-claim.png) · [Results](../../output/capture/guest-looks.png)

## TUMHARA KAAM

Nothing needed now. Keep live tests on hold. Later use two trusted phones and approved test inventory to verify camera scan, physical code comparison, refusal, Finish and expiry. This session did not use a phone, actual customer data or live accounts.

## Decisions and evidence

Followed the [dependency plan](2026-12-26-749-dependencies.md), [website contract](../../architecture/04-website.md), [tool guide](../TOOL_CHOICES.md), [milestones](../MILESTONES.md), [repository register](../REPOSITORIES.md) and [Impeccable](../../tools/design/IMPECCABLE.md). G8 had already started. Reused Playwright for isolated contexts. No new repository or model dependency. Codex implemented and verified directly. GPT-6 High recommended for the next account and save review.

- [RFC 8628](https://www.rfc-editor.org/rfc/rfc8628.html) and [GitHub device flow](https://docs.github.com/en/apps/oauth-apps/building-oauth-apps/authorizing-oauth-apps) informed explicit human comparison and bounded polling. This is a site-specific reservation protocol. No third-party login or polling token grants ownership.
- Reviewed [Nayuki QR implementation](https://github.com/nayuki/QR-Code-generator/blob/master/python/qrcodegen.py), GitHub blob f480934353d5aebaf4a09fc67fe68aa7cf89a21a. Compared mask handling and margins. Retained the installed OpenCV encoder and independent decode of each PNG. No downloaded code ran. A malformed or unreadable symbol cannot issue an active pass. Optical scanning still needs hardware.
- [MDN cookie reference](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie) and [OWASP browser request controls](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html) informed the host-only secure HttpOnly cookie, strict same-site policy, custom request header and exact origin check. A QR bearer-only read would expose another person's results to the first scanner. A challenge by itself has no read authority.
- [PostgreSQL 035](../../database/migrations/035_guest_visit.sql) serializes the current fitting, guest grant and decision. [Expiry worker](../../backend/fashion_api/expiry.py) purges closed fittings after the last eligible temporary grant ends. [API](../../backend/fashion_api/guest.py) reads current stock and chart eligibility. No additional data sent to an external model. No photo, shopper identity, measurement or payment data added to the QR.
- [Store panel](../../mobile/lib/src/guest_panel.dart) and [React website](../../staff/guest/client.tsx) use positive feature negotiation, explicit connection and approval. One browser profile can hold one guest cookie. The guest website exposes catalogue details and advice only. Accounts, optional saving, history, deletion and any future media grant require distinct permissions.

## Reproduction and checks

| Local suite | Passing | Evidence |
| --- | ---: | --- |
| PostgreSQL, API, branch desk | 21 + 94 + 15 | Existing fitting and stock coverage, including legacy behaviour and capability negotiation. |
| [Guest API with disposable PostgreSQL](../../backend/test_guest.py) | 10 | Concurrent first scan, wrong device or store, replay, stale display, replacement, expired issue and pending decision, revision, revocation, race with Finish, sale and restricted cleanup. |
| [TLS browser integration](../../backend/test_guest_browser.py) | 1 | Generated PNG decoded by OpenCV. Actual Dart transport, FastAPI, PostgreSQL, isolated Chromium and a simulated cashier. Explicit connect, lost first reply, unchanged reservation and expiry, reload, wrong browser, timer, offline, sold item, revoke and empty web storage. |
| Flutter, depth flag, phone HTTP | 177 + 8 + 2 | Both display choices, approve and revoke widgets, baseline and flagged paths. Local transports exercised separately from optical testing. |
| Staff, packaging, architecture | 31 + 4 + 24 | Staff regressions, guest files in the allowlist, architecture tests. Contract baseline matched 35 operations and 23 page IDs. Guest export has 36 paths. Register verified 71 distinct entries. |

Two defects were corrected during review. A bare claim page could recover a previous cookie. It now makes zero private requests without the fragment. The actual Dart HTTP client sent a chunked request rejected with 413. The [transport](../../mobile/lib/src/api.dart) now sends the exact UTF-8 byte length. The backend limit stayed in place. The first Windows TLS harness also reported a socket reset on Chromium shutdown. A selector loop and a bounded subprocess removed the callback error. A combined run took about 26 seconds locally, including setup and polling. No latency or throughput guarantee.

Ruff, Flutter analysis, TypeScript and Vite passed. Reviewed 320 px and 390 px browser captures. Verified the updated status page at three widths and board navigation from 7.02 to 7.03. [Unsigned pilot bundle](../../mobile/build/app/outputs/bundle/release/app-release.aab) rebuilt after the transport fix, 63.5 MB, 96 assets checked. No signing, installation, public deployment, sustained load or real-human testing. No inference cost or fit accuracy measured.

## Handoff

Two of four planned website groups verified locally in one delivery session. Next is 7.03 account verification and explicit save, followed by 7.04 private history and deletion. Three independent release groups remain under Part 8. The field work for Part 2 still gates verified body sizing. It does not block account development. Archive updates cannot include an unsent reply.
