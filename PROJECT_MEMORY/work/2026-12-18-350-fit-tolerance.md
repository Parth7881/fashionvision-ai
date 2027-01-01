# 350 · Part 2 session 19 · 18 December 2026

Owner ne small error budget choose karne ko kaha. Chest aur waist ke ghere ke liye **±10 mm total** pilot target chuna. Ye engineering target hai. Camera ki measured accuracy abhi unknown hai. [Board](2026-12-18-341-guide-readings.md) ke ±1% diagnostic aur −1.334% nominal difference ka result unchanged hai. Independent length abhi unverified hai.

## Decision aur sources

- [Sizing rule](../../architecture/05-ai.md) ke hisaab se poora interval ek compatible body range mein hona chahiye. Synthetic 80–83 cm band mein ±1 cm par 81–82 cm bachta hai. Agar next size 83 se shuru ho toh 82 par bhi dono plausible hain. ±1.5 cm par sirf ek centre bachta hai, ±2 par kuch nahi. Narrow bands mein guess karne ke bajay manual confirmation rakho. Ek dimension ka match overall comfort prove nahi karta.
- [Nike US](https://www.nike.com/size-fit/mens_tops_alpha), [Nike Asian sizing](https://www.nike.com/gb/size-fit/mens-tops-asian-alpha) aur [adidas US](https://www.adidas.com/us/help/size_charts/men-shirts_tops) ke relevant chest rows alag markets mein test kiye. 39 in = 99.06 cm. 98.06–100.06 cm interval pe pehli table M, doosri L aur teesri mein M ki upper limit 100 cm cross hoti hai. Public chart cases store stock ya supplier approval nahi hain.
- [Made With ML evaluation](https://github.com/GokuMohandas/Made-With-ML/blob/main/madewithml/evaluate.py) ka slice count pattern per-site aur matched reporting ke liye use kiya. Registered GitHub source read-only review aur public pages tak access tha. Register check mein 61 unique records verified. Koi customer input ya image share nahi ki. [Conformal prediction primer](https://arxiv.org/pdf/2107.07511) ke calibration split ko consider kiya. Representative independent observations ke bina 95% coverage claim ya sample se fitted tolerance use nahi kiya.

## Local verification

Pehle missing helper aur scoring fields par failing tests dekhe. [Matcher](../../backend/fashion_api/fittings.py) ab offline trials mein assumed positive error bound 10 mm tak ho toh full ±10 mm test karta hai. Unknown, nonpositive ya larger bound, partial overlap, missing chart aur plausible neighbour single-size support rok dete hain. Disjoint candidates exclude hote hain. Complete chart group aur sahi measurement site input assumptions hain. [Manual v2](../../backend/MANUAL_V2.md) ke point aur label semantics unchanged hain.

[API cases](../../backend/test_api.py) mein 3 tables × 5 measurements × 2 equivalent units ke 30 checks match hue. 20 unique aur 10 unconfirmed, yaani 15 distinct cases mein 10 unique. Integer oracle se 803 waist points ko 0.1 mm steps par verify kiya. Inclusive endpoint, internal overlap, missing neighbour evidence aur invalid bound checks bhi pass hue.

[Girth scoring](../../measurement/girth_study.py) mein absolute error plus reference allowance ≤10 mm count hota hai. Unknown allowance par score unset rehta hai. Refusals denominator mein hain. Repeats mein sab attempts pass hone par hi subject count hota hai. [Tests](../../measurement/test_girth_study.py) ne hidden calibration leakage, decimal edges, missed readings aur matched subset check kiya. Offline replay ke liye measurement venv se `python -B -m measurement.girth_study` run karo.

Four width/depth pairs × three constructed outlines par 4/12 (33.3%) within target. Sirf elliptical controls pass hue. Eight invalid inputs par zero predictions. Same spans par extreme perimeters ke difference ka half sabse easy group mein bhi 52.935 mm hai. Ek hi prediction se dono extremes ko ±10 mm mein cover karna impossible tha. Extra check mein 300 × 215 mm par ellipse 814.479 mm aur stadium 2 × (300 − 215) + π × 215 = 845.442 mm tha. Assumed ±10 mm ellipse range 800–830 mm mein poori tarah fit hota, actual stadium 830–860 mm mein tha. Isliye bounds ko actual evidence chahiye. Ye synthetic stress cases human population ko represent nahi karte.

FastAPI 73/73 (155.1 s), disposable PostgreSQL 21/21, manual integration 2/2 aur measurement 318/320 (53.7 s). 414/414 executed passed (100%), 414/416 planned (99.52%). Two optional real MediaPipe checks skipped. Repeated checks aur subcases total mein dobara count nahi kiye. Ruff clean. OpenAPI hash unchanged, 31 paths. No mobile change, paid inference, device trial, real supplier import, human capture or deployment. Live latency aur human accuracy unknown.

## Next

Part 1 supervised scope closed, Part 2 active, seven streams open. [Session 20](../SESSIONS.md) mein independent physical reference aur additional shape evidence ki feasibility verify karo. Supplier evidence pehle aaye toh style aur chart mapping pehle check karo. Two widths alone se auto-sizing disabled rakho. Successful batching par 2–4 more, total 21–23 conditional. New method development ya failed validation se count badh sakta hai. Codex GPT-6 used. GPT-6 High recommended.

## TUMHARA KAAM

Abhi phone, photo, doosri tape purchase ya ruler repeat ki zaroorat nahi hai. Human trial se pehle notice aur consent zaroori hain.
