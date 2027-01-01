# 199 · Part 2 · 15 December 2026

The [empty station check](2026-12-13-131-station.md) established that selected columns had enough detail before capture. A later body could extend outside them. Compare the full horizontal extent of the current silhouette in each view to the operator's fixed interval. Checking only the centre could accept an untested edge. Moving the interval with the subject would defeat the preflight. Keep per-frame residual and lighting checks.

## Evidence and scope

* [OpenCV Rect](https://docs.opencv.org/4.x/d2/d44/classcv_1_1Rect__.html) and [OpenCV implementation](https://github.com/opencv/opencv/blob/4.x/modules/core/include/opencv2/core/types.hpp) use a half-open pixel interval. Check the original camera columns before cropping. A one-pixel overrun on either side should fail.
* [Bodygram endpoints](https://docs.bodygram.com/platform/endpoints) require height in mm for photoScan. Supplying height excludes it as an independent score. This is research only. No provider comparison, API call or photo transfer.
* [NIST bias analysis](https://www.itl.nist.gov/div898/handbook/mpc/section4/mpc45.htm) motivates independent reference measurements under actual operating conditions. Keep the [known depth error](2026-12-13-123-human-measurement-readiness.md) separate from horizontal placement. Report rejections alongside accepted errors by condition following the [evaluation reference](https://github.com/GokuMohandas/Made-With-ML/blob/main/madewithml/evaluate.py).
* Baseline measurement suite passed 77 tests in 16.301 seconds. Claude Code received only scoped source excerpts and synthetic context with tools disabled. No access to phone, private media or provider services was requested.

## Local verification

Claude Code Opus High authored the [window check](../../measurement/floor_pixels.py), [pair reset](../../measurement/capture.py) and [ten tests](../../measurement/test_station_window.py). Three calls reported USD 1.705 combined including an unused delayed retry targeting the wrong file. The first checker fixture failed the texture veto and the first guard prevented explicit rechecks. Claude corrected the fixture, imports and retry logic. A failed attempt blocks body checks until an explicit successful station check. The CLI ends that trial immediately.

In an isolated copy with the new logic removed, the corrected tests reported nine failures including subtests. With the changes, 21 focused tests and all 87 discovery tests passed in 0.319 and 18.221 seconds respectively. Ruff passed. The equal-edge case passed, both one-pixel overruns failed as intended, a lighting change triggered the existing veto and a side failure discarded the stored front. No phone timing or human accuracy claim. Wider silhouettes may be rejected more often. Check rejection rates by width and stance before setting station dimensions.

Next Codex reviews failed Clearcut connection attempts in MediaPipe public-fixture tests and checks data handling before any personal captures. Keep automatic sizes off. No mobile build, deployment or live trial. Seven delivery parts remain including active Part 2.

## TUMHARA KAAM

No phone, photo, print or board retake needed.
