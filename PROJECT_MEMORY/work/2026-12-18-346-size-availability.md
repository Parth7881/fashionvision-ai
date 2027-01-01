# 346 · Part 2 session 18 · 18 December 2026

Owner ne confirm kiya ki sirf original ruler hai. [Scale check](../../measurement/README.md#pair-a-display-run-with-physical-readings) abhi unverified hai. Wahi measurement repeat nahi karaya. [Previous handoff](2026-12-18-345-girth-study.md) ke supplier readiness check mein existing chart review, saved recommendations aur device display dekhe. Real approved supplier sheet ka evidence nahi mila. Synthetic fixture mein size correction ke baad stock galat dikha.

## Sources aur choices

G3 register, database lookup, [first fitting](../FIRST_BUILD.md), [milestones](../MILESTONES.md), [tools](../TOOL_CHOICES.md), [Impeccable](../../tools/design/IMPECCABLE.md) aur [current chart rules](../../backend/MANUAL_V2.md#chart-evidence-for-a-new-ranking) review kiye. Same milestone. [FIT-VTO](https://github.com/HarryWang355/FIT-VTO) README GitHub connector se padha, blob fc35f776. Ek style ke alag sizes ko counterexample ke liye use kiya. Koi dataset ya weights import nahi kiye. [Google size system](https://support.google.com/merchants/answer/6324502?hl=en) aur [Shopify ProductVariant](https://shopify.dev/docs/api/admin-graphql/latest/objects/ProductVariant) ki tarah size system aur inventory identity alag rakhe. Sirf stable variant ID se purane size ka stock prove nahi hota.

[PostgreSQL composite keys](https://www.postgresql.org/docs/16/ddl-constraints.html) aur [function privileges](https://www.postgresql.org/docs/16/sql-createfunction.html) ke basis par exact edition check aur invoker-only comparison select kiya. Saved route ka owner filter aur stored snapshot preserve kiya. [Flutter framework](https://github.com/flutter/flutter/blob/493b58a7f990b9f69491a0116208c713946ece77/packages/flutter/lib/src/widgets/framework.dart#L965) GitHub connector se dekha. [Mounted state](https://api.flutter.dev/flutter/widgets/State/mounted.html) aur [timer cancellation](https://api.dart.dev/dart-async/Timer/cancel.html) ko recheck ke saath rakha. Public read access only. Existing repository register mein 61 entries verify hui.

## Failure se fix tak

- [Do API regressions](../../backend/test_api.py) mein fix se pehle chaar assertions fail hue. Same stock ID par 32 se 34 publish hua. Active v1 aur saved look, Finish ke baad bhi, 32 ko available bol rahe the. V2 mein same edition ka size system badalne par chart recommendation hat gayi, lekin stock available raha.
- [Migration 016](../../database/migrations/016_look_availability.sql) aur [active read](../../backend/fashion_api/fittings.py) ab store, ID, edition revision aur visible product fields compare karte hain. Old label history mein rehta hai. Replacement edition ke liye fresh ranking chahiye. Conservative tradeoff hai ki visible details same hone par bhi republished edition purane look ko stock nahi deti. Ye check hidden metadata changes ko independently authenticate nahi karta. Chart approval ka separate check unchanged hai.
- [Flutter test](../../mobile/test/screens_test.dart) mein delayed response ke dauran unconfirmed look pehle In stock dikha raha tha. [Details panel](../../mobile/lib/src/store_result.dart) ab har open par check karta hai. Waiting mein stock hide hota hai. 12-second delay mein doosri request nahi gayi. Close ke baad polling ruki. [Signed screen test](../../mobile/tool/signed_ui.dart) ne [fixture](../../mobile/tool/signed_fixture.py) mein visit 5 par shirt label badla. Next poll mein sirf shirt unavailable thi aur trouser apni original requested label ke saath in stock tha.

## Local results

| Suite | Passed | Skipped |
| --- | ---: | ---: |
| FastAPI | 71 | 0 |
| PostgreSQL | 21 | 0 |
| Flutter | 128 | 0 |
| Signed integration, seven visits inside the first test | 2 | 0 |
| Manual integration | 2 | 0 |
| Measurement | 316 | 2 |

540/540 executed (100%), 540/542 planned (99.63%). Do optional MediaPipe checks skip hue. Flutter analyzer aur Ruff clean. OpenAPI export unchanged, 31 paths. Full API suite 120.49 s, signed integration 79 s. Polling request cost aur latency real service par unmeasured hain. Refresh instantaneous nahi hai aur inventory reserve nahi karta. No live DB migration, APK install, paid inference, phone, provider ya human test. Apply 016 after 015 before deploying the updated API. Real scale aur fit accuracy unknown hain.

## Next

Part 1 supervised scope closed. Part 2 ke 18 sessions done. Saat streams open. [Session 19](../SESSIONS.md) mein independent reference available ho toh suitability aur controlled trial combine karo. Supplier chart pehle mile toh store aur style evidence pehle verify karo. New evidence ke bina same ruler ya synthetic cases repeat karke progress count mat karo. 3–5 additional sessions conditional on evidence, total 21–23. Codex GPT-6. GPT-6 High recommended.

## TUMHARA KAAM

Abhi phone connect, photo ya purchase ki zaroorat nahi. Independent instrument ki documented accuracy ya supplier ki approved size chart jab available ho tab batana. Chart mein brand, style, market, size system, body landmark, units aur ranges chahiye. Customer details ki zaroorat nahi. Human test se pehle advance notice aur consent zaroori hai.
