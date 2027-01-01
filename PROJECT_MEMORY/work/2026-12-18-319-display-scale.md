# 319 · 18 December 2026 · Part 2 session 15 · Display scale

Following [the five-view result](2026-12-18-318-grid-close.md), keep the wall pause and use the same display and stream. Checked the G3 register and lookup, tool choices, milestones, measurement notes and Impeccable guidance. No new repository. Register check 61 entries. Codex GPT-6. No external model call or deployment.

[OpenCV calibration example](https://github.com/opencv/opencv/blob/4.12.0/samples/python/calibrate.py) scales by known pitch. [OpenCV homography](https://docs.opencv.org/4.x/d9/dab/tutorial_homography.html) supports a single plane. [Metashape](https://agisoft.freshdesk.com/support/solutions/articles/31000160059-lens-calibration-using-chessboard-pattern-in-metashape) uses a display pattern. Avoid nominal screen DPI and comparing the pitch to itself. Keep the [existing independent survey](../../measurement/station_audit.py) separate. The new screen check uses different instruments and endpoints but shares one panel, pixel aspect assumptions and planar geometry. It cannot replace that survey.

[Grid Probe v3](../../mobile/android/stationprobe/gridprobe/README.md#optional-display-scale-check) measures the ratio of two detected dot centres to grid width. The diagonal is withheld from the [predictor](../../measurement/display_check.py). Require all five uncorrected passing views. Predefined diagnostic band ±1% on each span with repeat-reading envelopes and five-decimal rounding. Report uncertainty separately. Unknown instrument accuracy prevents a certified bound. No size authority.

## Evidence

Isolated Chrome 1366×768 test of the local target after sandbox launch failed. Independent threshold and circle check found two marks and ratio 1.093405, 64 corners. Synthetic expected sqrt(240² + 312²)/360 ≈ 1.093434. Vivo 1.093484. Moving one dot four pixels increased the estimate. Missing, single and extra dot cases rejected. Existing synthetic flat and distorted tests 5/5 each, displaced row and blank rejected. USB host update installed and launched in 655 ms, camera off on launch. Identical debug signatures and no INTERNET permission. APK SHA256 B0B95F8BC085F3650D5102DED7B7393382655164389D2BAEFBB3FE797A8BB474. Lint zero errors and three warnings. Sandbox analytics unavailable. Measurement 299 passed with two optional skips. Grid unit 11 passed. Executed 310/310, planned 310/312. Ruff clean and four comparison tests rerun after formatting. No physical score from these checks.

## TUMHARA KAAM

Only the optional display test. Measure the top row of nine squares edge to edge without the white border. Keep the separate ruler gap private until predictions are frozen. No people, reflections, wall retake or photo.
