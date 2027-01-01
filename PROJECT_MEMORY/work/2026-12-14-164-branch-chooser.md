# Request 164 · 14 December 2026 · Workstream 1 · Android owner branch chooser

## TUMHARA KAAM

Continue mobile visuals. No app reinstall or staff account action is needed for local widget testing.

## Scope and next action

Eight [delivery workstreams](../PROGRESS.md#numbered-delivery-workstreams) are open. This increment covers the branch chooser in workstream 1. The existing signed exchange and sign-in adapter are locally verified. Next wire the pilot provider and trusted logout path, then check live sign-in on Vivo.

Saved the owner's research and reporting preferences in global Codex instructions and the project tracker. For this task, use GPT-6.3 Astra High for orchestration and review, Claude Code Opus High for source and fixes, and actual Flutter checks for verification. GPT-6.2 Sol Medium is suitable for routine status and documentation. Consider GPT-6.3 Astra Extra High for release architecture or hard cross-client failures. Model names and effort settings come from the available catalog.

## Research and handoff

* Shopify POS uses named locations and an explicit switch or cancel action. Square provides a named location list. Apply explicit selection and confirmation for owner setup, with no default if several stores qualify. Store switching after login is outside this increment. [Shopify location setup](https://help.shopify.com/en/manual/sell-in-person/getting-started/shopify-pos-from-admin/add-locations) · [Square location switching](https://community.squareup.com/t5/Product-Updates/Mobile-location-switching/ba-p/350781)
* Reviewed Impeccable's pinned Android reference through GitHub. Use existing Material theme, standard keyboard and Back behavior, scroll for long names and large text, and 48 dp controls. Use the dialog's route context when returning the choice. No Impeccable executable or external UI components were needed. [Impeccable Android](https://github.com/pbakaus/impeccable/blob/d5d8b7526ed8818e8715ae446ed60dc3d949c900/.agents/skills/impeccable/reference/android.md) · [Flutter dialog API](https://api.flutter.dev/flutter/material/showDialog.html) · [Scrollable content](https://api.flutter.dev/flutter/material/AlertDialog/scrollable.html)
* Checked the G2 repository register, tool guide and milestone reminders. Public sources were reachable. Claude Code Opus High received scoped client source, host test fixtures and the public guidance with tools disabled. No live credentials, cloud mutations or handset access were part of the handoff.

## Verified result

The [opt-in Android host](../../mobile/lib/main.dart) shows a scrollable choice of owner stores using the current Material theme. Continue starts disabled and returns the exact selected branch only after confirmation. Cancel or system Back returns no branch. An expired sign-in attempt cannot open a new chooser or accept an old result. When the phone moves to the background, only the stale chooser is dismissed and Home stays locked. No new screen was added to the shopper flow.

Opus High wrote the host and widget tests. Its first response assumed the wrong shape for the Branch type, so Codex sent the actual declaration and applied Claude's correction. Claude also revised background dismissal and added a first-frame liveness guard. Estimated total CLI cost was USD 1.15. Codex reviewed and ran the checks independently.

* Flutter analyzer clean. All 91 Flutter tests passed on the final source, including six new host tests. They covered selection, repeat confirmation taps, Cancel and system Back, stale attempts, background dismissal and a 360 × 640 logical-pixel viewport at 1.6× text scaling. The chooser rendered in the widget harness. Hardware rendering remains pending.
* The manual fitting loopback passed using local FastAPI and a disposable PostgreSQL database. Test runtime was about 25 seconds for the loopback and 20 seconds for the Flutter suite. This measures the test environment only.
* The host still needs the authorized provider and trusted revocation callbacks. Live owner sign-in, real Android Keystore and the final appearance on Vivo are pending. No APK was installed or deployed.
