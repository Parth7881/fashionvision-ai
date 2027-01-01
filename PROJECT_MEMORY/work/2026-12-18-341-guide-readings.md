# 341 · 18 December 2026 · Part 2 session 15 · Guided readings

Owner supplied D 17.4 cm and W 15.7 cm using the [ruler guide](2026-12-18-340-ruler-guide.md). Recorded 174 mm and 157 mm. This is one follow-up pair after earlier display changes. It is not a before/after pair around the camera run. No new device test, code, human data or deployment.

Recomputed [frozen results](2026-12-18-326-display-freeze.md) with [freeze](../../measurement/display_check.py). Width agrees with the original 157 mm. Range 171.614–171.734 mm, mean 171.678 mm. Against the reported 174 mm, mean difference −2.322 mm (−1.334%). The five differences are −1.302%, −1.312%, −1.318%, −1.372%, −1.368%. Zero of five nominal comparisons inside ±1% (1.74 mm). This does not identify the cause or quantify camera accuracy.

Separate geometry check using the [target](../../mobile/android/stationprobe/gridprobe/target.html) gives 157 × hypot(6, 7.8) / 9 = 171.666 mm assuming square pixels. The five ratios agree within 0.040% of that design. Both estimates share W. With hypothetical ±0.5 mm on each reading and ratio rounding, the envelope spans −1.968% to −0.702%. The 1% boundary lies inside it. No verified instrument bounds. Physical outcome unresolved. Do not tune the detector or estimate sizing from this.

## TUMHARA KAAM

No further same-ruler repeats or camera run now. Next step is a separate reference of known accuracy with the scale and check spans surveyed independently on a stable plane. Keep automatic sizing disabled.
