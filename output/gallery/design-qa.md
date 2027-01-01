# FashionVision · Gallery and analysis

14 December 2026 · [New review pack](FashionVision-Gallery.zip) · [Overview](preview.png) · [All ten looks](all-looks.png) · [Swipe demo](swipe-demo.mp4) · [Waiting preview](waiting-preview.mp4)

These renders replace the previous [two result designs](../collection/design-qa.md). The other 15 screens stay unchanged. These are different states of pages 5, 7 and 8.

- [Yes](screens/gallery-01.png) shows one full outfit, with a QR in the upper right corner. Swipe horizontally, press the side chevrons or tap a thumbnail. The selected thumbnail grows and has a warm outline. The result count follows the shortlist. [Look three](screens/gallery-03.png) has both arrows. [Look ten](screens/gallery-10.png) has only Previous. Details opens the selected garment information within this screen.
- [No](screens/gallery-private.png) gives phone and browser instructions above the private QR. Back goes to the display choice. Return to home screen clears the fitting and retains the store session on successful closure. Neither screen has a 15-second redirect.
- [Waiting](screens/gallery-waiting-still.png) uses the supplied [original clip](thinking-original.mp4) for as long as the ranking job runs. App playback is muted and loops when needed. A still appears for reduced motion, preparation or unavailable playback. The preview video combines the clip with the Flutter frame for review. The swipe demo uses Flutter test frames, with pauses for reading.

## Visual checks

Inspected the 1170 × 2532 renders and two transitions. Moved item metadata out of the photograph, kept shoes and head visible in the examples and aligned thumbnail crops to the top. A test-only missing font on the fallback caption was fixed and checked again. OpenCV decoded all eleven codes as harmless text. No real customer or store data appears. Examples use generated fashion photographs. Live try-on and QR claims are pending.

The 10-up strip trades touch width for visibility. Its compact targets are about 34 dp wide on a 390 dp phone. The 54 dp side controls and horizontal swipe are alternatives. Validate precision, font scaling, screen reader behaviour, QR scanning distance, media cleanup, native playback, loop seam and frame timing on hardware. See the [evidence log](../../PROJECT_MEMORY/work/2026-12-14-141-gallery.md).
