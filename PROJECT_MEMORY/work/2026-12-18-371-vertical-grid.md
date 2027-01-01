# Part 2 session 23 · Vertical dot control

Vivo authorized. The installed debug and instrument APKs matched local SHA-256 values. Camera-free GridCheck returned 64 corners, five corrected, five distorted, five flat, blank and fault rejection and scale checks passed. Original diagonal ratio 1.0934843.

The new [target](../../mobile/android/stationprobe/gridprobe/target.html#vertical) places dots eight pitches apart across a nine-pitch width. Before reading live output, compare each of five uncorrected readings to 8/9 with a supplementary 1% relative diagnostic margin allowing for half a final decimal of rounding. Require all five within even at the rounding extremes. The app scores the seven-pitch grid separately. A constant [old diagonal](2026-12-18-326-display-freeze.md) would fail. Repeating the original target would miss that failure.

Reviewed [OpenCV perspective mapping](https://raw.githubusercontent.com/opencv/opencv/4.12.0/modules/imgproc/src/imgwarp.cpp) and [Agisoft check distances](https://agisoft.freshdesk.com/support/solutions/articles/31000162602). Use a separate check feature without fitting it. Same display and camera cannot establish physical accuracy. Public sources via web, no GitHub connector. Used the project Impeccable guide and offline browser tests. New pixel check failed before implementation. Four browser configurations passed after the change and local OpenCV found 64 corners on each. No private imagery used. No deployment.

## TUMHARA KAAM

Board only, no person. Leave the result visible after five views.
