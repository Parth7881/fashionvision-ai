# 306 · Part 2 session 11 · Independent endpoint audit · 18 December 2026

[Session counts](../SESSIONS.md) now cover all eight delivery parts. This closes session 11 in the owner's current Part 2 series. Session 12 is next. Seven delivery streams remain. Allow 5–8 more sessions, 16–19 total in this series, for a supervised pilot under the stated assumptions. Automatic sizing remains disabled.

## Selection and review

Continued [session 10](2026-12-18-305-chart-withdrawal.md) in G3 with Codex. Reviewed measurement setup, height trial, milestone reminders, tool guide and repository register. No gap transition. [Static geometry](2026-12-17-295-fixed-station.md) already showed common shifts and [stereo](2026-12-17-302-scale-benchmark.md) showed calibration errors. [Vivo evidence](2026-12-17-294-target-choice.md) provides no usable independent scale for this check. No fresh board capture.

- [NIST bias guidance](https://www.itl.nist.gov/div898/handbook/mpc/section4/mpc45.htm) motivated signed comparisons against separate reference measurements. Keep each endpoint and the span to detect common shifts.
- Compared the planar mapping in [MathWorks img2world2d](https://www.mathworks.com/help/vision/ref/img2world2d.html) and [OpenCV homography guidance](https://docs.opencv.org/4.x/d9/dab/tutorial_homography.html). Checked [OpenCV 4.12 source](https://github.com/opencv/opencv/blob/4.12.0/modules/calib3d/src/fundam.cpp) via GitHub, blob e107332c. The three collinear tape points cannot independently define a general planar homography. Fitting it with the target's known heights would compromise the holdout. Retained the existing near-frontal station assumptions. Lens correction and true placement need independent evidence.
- Inspected [Made With ML evaluation](https://github.com/GokuMohandas/Made-With-ML/blob/main/madewithml/evaluate.py) via GitHub, blob a450ba53. Applied separate reporting per target and condition. Both repositories were indexed. Public read access only. No external model, uploaded input, new dependency or paid service.

## Local evidence

[Implementation](../../measurement/station_audit.py) and [13 tests](../../measurement/test_station_audit.py). [Protocol and local commands](../../measurement/README.md#independent-rigid-target-audit). Designed failure cases first. Initial import failed as expected. Additional tests exposed an unchecked reference on a refused attempt and missing target-class handling. Corrected both. A hand-derived case uses floor row 400 and two pixels/cm. A ten-pixel upward shift produces 50 mm error at both ends with zero span error.

Generated six views per condition. Each view runs marker detection on a new synthetic image. Each time below is a single Windows batch including rendering. Millimetres refer to nominal absolute errors before expanding the reference envelope.

| Scenario | Expected and observed | Max span error | Time |
| --- | --- | ---: | ---: |
| Ideal | 6/6 within | 3.072 mm | 39.03 ms |
| Target markers 50 mm high | 6/6 outside | 1.948 mm | 18.89 ms |
| Scale markers 50 mm high | 6/6 outside | 0.513 mm | 19.27 ms |
| Target 100 mm behind scale, placement declared | 6/6 unsupported | No score | 18.68 ms |
| Target 10 mm behind scale, falsely declared coplanar | 6/6 within despite invalid setup | 9.740 mm | 18.36 ms |

The two 50 mm cases expose 12/12 failures a length-only check would have missed. The last row demonstrates a limitation. The algorithm cannot verify the supplied physical setup. Generated truth has no independent instrument behind it. The 20 mm band is a diagnostic choice and carries no fit claim.

CLI checks returned 0 on the example, 1 on shifted targets and 2 on malformed input. Ruff clean. Full measurement suite ran in 41.612 s. **268/268 executed passed (100%), 268/270 planned (99.3%).** Two optional MediaPipe checks skipped. The PDF raster test passed with missing display-font warnings. Real physical accuracy unmeasured. No device trial, Android change, human testing or deployment.

## Handoff

Session 12 with GPT-6 High. Review publicly available surveyed physical targets and capture metadata against this protocol. Use only compatible independent evidence. If unavailable, identify the precise physical dependency and keep the assisted manual path available. Revisit the estimate. Preserve the pause on owner retakes and the advance notice and consent requirement for human testing.

## TUMHARA KAAM

No setup, device, photos or participants needed now.
