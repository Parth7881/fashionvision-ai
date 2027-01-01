# 351 · Part 2 session 20 · 18 December 2026

[Previous result](2026-12-18-350-fit-tolerance.md) mein ellipse estimate 4/12 synthetic contours par ±10 mm ke andar tha. Is session mein additional views, camera perspective aur scale assumptions check kiye. Same 12 synthetic contours reuse hue. Kisi person, image ya model input ki zaroorat nahi padi.

## Sources aur design

- G3 register, tool guide, milestones aur [measurement setup](../../measurement/README.md) review kiya. [OpenCV 4.12.0 arcLength](https://github.com/opencv/opencv/blob/4.12.0/modules/imgproc/src/shapedescr.cpp) implementation GitHub par read ki. Local 4.12.0 mein closed hull length aur [projectPoints](https://docs.opencv.org/4.x/d9/d0c/group__calib3d.html) se independent comparison kiya. Offline register check 61 unique entries. Koi naya repo ya dependency nahi.
- [Cauchy projection formula](https://mathworld.wolfram.com/CauchysPerimeterFormula.html) aur [Tsukerman and Veomett](https://arxiv.org/abs/1604.05815) se convex projections ka basis mila. [Fit3D](https://www.fit3d.com/locations) controlled rotation aur depth cameras use karta hai. Multi-view idea test kiya. Phone par same hardware ya performance assume nahi ki.
- [NIST](https://www.nist.gov/metrology/metrological-traceability) aur [Agisoft scale bars](https://agisoft.freshdesk.com/support/solutions/articles/31000162602) ke basis par calibration input aur independently checked distance alag rakhe. Existing [board feasibility check](../../measurement/display_check.py) mein nominal 157/174 mm par shared ruler unverified raha. Hypothetical separate references ±0.5 mm each se check possible hua, ±1 mm each se insufficient precision. Actual setup ka evidence unchanged hai. Existing known-dimension item with documented tolerance can be evaluated as an alternative. Screen metadata ya arbitrary object ko verified reference nahi maana.

## Failure cases aur implementation

Pehle missing [module](../../measurement/angular_girth.py) aur perspective path par [tests](../../measurement/test_angular_girth.py) fail hue. Ek further regression ne dikhaya ki error budget badhane se input readings automatically change nahi hoti. Stress runs mein ab common scale aur edge bias aur alternating yaw actually inject hote hain.

- 300 × 200 mm rectangle ka ek corner 50 × 50 mm triangle se cut karne par 0°, 45°, 90° widths same aur perimeter 29.29 mm different tha. Single additional angle se ±10 mm guarantee nahi milti. Inward notch 180 directions se bhi hidden tha. Estimated perimeter convex hull ka hai.
- Orthogonal spans 180° mein aur perspective tangent supports 360° mein sort hote hain. Har axis ka weight uske adjacent gaps ke half angles ki tangents ka sum hai. Polygon support function h ke liye h″ + h ke atoms outward normals par edge lengths hain. Har gap mein centred cosine ko cos(gap/2) se divide karne par endpoints 1 hain aur derivative jumps weights hain. Integration by parts se weighted sum upper bound milta hai. Largest gap ke half ka cosine multiply karne se lower bound milta hai. Scale, edge aur angle allowances interval widen karte hain. Inputs known aur rigid hone ki assumption external hai.
- Ideal 1,500 mm radius, 16 evenly spaced pinhole views, 380 × 240 mm rectangle, 1,240 mm true perimeter. Central-plane width shortcut ka error +17.60 mm. Both tangent rays per frame se +1.01 mm. Exact assumptions par radius of interval 6.70 mm. Per-edge ±0.5 mm, scale ±0.2%, yaw ±0.1° par radius 15.30 mm. Same rays par supplied radius 1,530 mm karne se estimate 1,241.01 se 1,265.83 mm hua. Images alone se metric scale establish nahi hota.

## Reproducible local results

[Run instructions](../../measurement/README.md#multiple-directions-and-perspective). Har row mein 12 fixtures hain. Observed midpoint error aur total conditional half-width dono alag ±10 mm par compare hue. Half-width mein 0.001 mm synthetic reference allowance hai. Har row ko alag dekho.

| Orthogonal directions | Observed within target | Bound within target | Worst half-width mm |
| --- | ---: | ---: | ---: |
| Front, 45°, side | 2/12 | 0/12 | 175.56 |
| 8 ideal | 12/12 | 10/12 | 10.97 |
| 10 ideal | 12/12 | 12/12 | 7.02 |
| 12 tight | 12/12 | 9/12 | 11.00 |
| 16 tight | 12/12 | 12/12 | 8.86 |
| 16 loose | 12/12 | 0/12 | 23.01 |
| 16 with 1.5% scale error only | 0/12 | 0/12 | 20.07 |

Tight = 0.5 mm total width, 0.2% scale, 0.1° yaw. Loose = 1 mm, 0.5%, 0.5°. These are assumed limits. Same fixtures, deterministic stress directions, no generalization to real users. No views requested from shoppers. On 200 seeded hulls with irregular angles and 30 asymmetric pinhole hulls, clean and perturbed envelopes included the OpenCV perimeter within test precision.

Measurement suite 328/328 executed passed (100%), 328/330 planned (99.39%). Two optional MediaPipe checks skipped. Suite 47.13 s. Ruff clean. Single 16-view perspective computation approximately 108 µs locally, best of three 1,000-call batches, excluding camera and vision. Paid calls zero. No APK, backend change, physical or human trial, supplier verification or deployment. Actual phone latency and accuracy unknown.

## Next

Part 1 supervised pilot closed, Part 2 active, seven streams open. [Session 21](../SESSIONS.md) mein real camera pose, pixel edge error aur independent scale ki feasibility ek rigid object par check karo. Reference unavailable ho toh existing non-person calibration evidence aur pixel-level projection errors se feasibility test karo. No automatic sizing or human data. Allow 2–4 more if prerequisites can be combined. Codex GPT-6 used, GPT-6 High recommended.

## TUMHARA KAAM

Abhi phone, extra angles, ruler repeat, purchase ya human test ki zaroorat nahi hai. Personal capture se pehle notice aur consent chahiye.
