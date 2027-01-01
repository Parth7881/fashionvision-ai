# FashionVision · Store phone screens

**14 December 2026 · Historical result examples.** Request 141 replaces images 16 and 17 with the [full-screen gallery and private instructions](../gallery/design-qa.md). The sign-in and browsing screens below still apply.

14 December 2026 · [17 full-size PNGs](FashionVision-17-screens.zip) · [Overview](preview.png) · [All 14 browsing layouts](occasions.png)

These are renders of the [Flutter controls](../../mobile/lib/store_screens.dart) at 390 × 844 logical pixels and 3× output scale. They show 17 states across five pages of the existing nine-page store phone. The [welcome screen](../home/flutter-connected.png) remains unchanged. No live shopper or store appears.

| Page | Men | Women |
| --- | --- | --- |
| Choose an occasion | [Men](screens/02-men.png) | [Women](screens/09-women.png) |
| Formal | [5 options](screens/03-men-formal.png) | [6 options](screens/10-women-formal.png) |
| Traditional & Festive | [6 options](screens/04-men-traditional_festive.png) | [8 options](screens/11-women-traditional_festive.png) |
| Casual & Outing | [7 options](screens/05-men-casual_outing.png) | [7 options](screens/12-women-casual_outing.png) |
| Party & Wedding | [5 options](screens/06-men-party_wedding.png) | [6 options](screens/13-women-party_wedding.png) |
| Sports & Activewear | [5 options](screens/07-men-sports_activewear.png) | [5 options](screens/14-women-sports_activewear.png) |
| Home & Nightwear | [5 options](screens/08-men-home_nightwear.png) | [5 options](screens/15-women-home_nightwear.png) |

- [Staff sign-in](screens/01-sign-in.png) uses the supplied origami mark, sky, warm buttons and faint photo. Email, password visibility, submission and Back remain. The reference’s account creation, recovery, saved-look claim and simulated phone bars are absent.
- [Yes](screens/16-yes-photo-qr.png) uses a generated model to illustrate placement beside the QR. The displayed garment is a fixture. A real fitting preview would need separate approval and integration.
- [No](screens/17-no-qr-only.png) shows just the QR and Return. Both QR images encode only “FashionVision UI preview only”. Neither opens a website or carries a token.
- Both states highlight Return to home screen at top centre. It immediately hides the result and closes the visit. A clean device session keeps access. A failed close leaves the phone locked until it can reconnect.

## Visual checks

Reviewed the full set in [two](preview.png) [sheets](occasions.png). Replaced the repeated picture with an occasion-specific portrait. Kept the supplied garment icons and names. Used a photo grid instead of the large repeated portrait on the two selection screens. Omitted the unassigned bag icon and kept the Back affordance. Use the real operating system insets on hardware.

The first export missed the grid pictures while their assets loaded. Preloading the decoration images fixed both grids. Moved the sign-in button above the background models, improved tile label contrast and checked T-shirt word wrapping on sports and lounge buttons. Tested a 320 × 610 layout at 1.5× text, including Full set after the available pair. On-device colours, safe areas, keyboard, screen reader, shadows and actual scanning remain to be evaluated.

See the [work note](../../PROJECT_MEMORY/work/2026-12-14-140-collection.md), [test suite](../../mobile/test/screens_test.dart) and [export command](../../mobile/README.md#bind-the-screens).
