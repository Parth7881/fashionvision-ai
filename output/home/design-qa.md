# Home · 14 December 2026

**Scope** · App-owned Page 1 at 390 × 844 logical pixels and 3× density, plus the edited 1170 × 2532 design PNG. No Android hardware sign-off.

Compared the owner's original, [clean design](fashion-vision-welcome-clean@3x.png), [locked Flutter capture](flutter-locked.png) and [connected Flutter capture](flutter-connected.png) side by side. The initial image generation altered lettering and subjects. Used its sky only in two feathered patches, leaving the remainder of the original intact. Decoded RGB comparison outside the two patches found zero changed pixels. The original status text and indicators have disappeared without a visible edge. The standalone image still includes the owner's bottom handle.

The Flutter component matches the reference brand, models, colour, headline, button order, dimensions and baseline at the reference size. Both buttons measure 169 × 58 logical pixels. The login target is at least 48 logical pixels high. Disabled controls look like the supplied artwork and expose their disabled state through native controls. The device draws system bars. The connected state replaces the account prompt with Sign out. A 320 × 568 test at 1.6× type checked button access and scroll reachability. Actual OS insets, assistive technology and hardware rendering remain to be checked.

final result: passed
