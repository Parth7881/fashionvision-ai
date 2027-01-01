# Part 2 session 24 · Identify a displaced view

The [previous trial](2026-12-18-372-vertical-result.md) succeeded at collection and dot detection. Its failed grid score stays recorded. The raw error cannot establish a body measurement error. No saved per-view record allows retrospective attribution.

Reviewed the [OpenCV sample](https://raw.githubusercontent.com/opencv/opencv/4.12.0/samples/cpp/calibration.cpp) and [MathWorks per-image display](https://www.mathworks.com/help/vision/ref/showreprojectionerrors.html) through public web access. Used per-view reporting, retaining this project's maximum normalized deviation instead of substituting mean pixel error. Rejected dropping the highest error or accepting the overall capture count. Used [Impeccable](../../tools/design/IMPECCABLE.md) for text labels independent of colour. Same G3 scope and repository register, 61 entries verified. No new dependency.

[Grid Probe v4](../../mobile/android/stationprobe/gridprobe/README.md) computes five raw scores once, then checks the other four separately for each held-out prompt. Display labels indicate prompt order only. No scale on missing or invalid readings. Test first failed on missing report. JVM 14/14 passed. Offline Gradle build and lint succeeded with SDK 36 and ChromeOS ABI warnings. Both APK signatures matched. Neither requests Internet. Vivo v4 installed and confirmed. A redundant inline manufacturer check encountered a PowerShell pipe restriction. Direct checks before and after returned vivo.

Camera-free ARM64 test returned 64 corners, clean 5, corrected 5, blank and fault rejection, diagonal 1.0934843 and vertical 0.8888889. Shifting one corner before projection by 0.4 pitches predicts 100 × 0.4 / 7 = 5.7143%. Each of five slot injections independently identified the correct outlier and withheld the gap. This is a regression example, not a diagnosis of the old frame.

Local measurement tests passed 344 with two opt-in skips, then both passed separately on public and synthetic fixtures in 1.95 s. MediaPipe logged a failed telemetry connection and projection warnings. No customer input, live person or deployment. Keep the [vertical comparison rule](2026-12-18-371-vertical-grid.md) unchanged.

## TUMHARA KAAM

Optional five-view board check only. No extra ruler or human trial.
