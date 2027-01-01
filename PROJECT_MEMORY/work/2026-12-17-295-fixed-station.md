# 295 · Fixed camera scale comparison · 17 December 2026

Part 2 of 8 active. Seven delivery streams open. [The two targeted phone runs](2026-12-17-294-target-choice.md) had zero usable output. Investigate a stationary, surveyed alternative on generated inputs alone. No change to the app, release architecture, camera permissions or sizing.

## Design review before running

Checked the G3 register, milestones, tool guide, [earlier plane study](2026-12-15-248-plane-study.md), [offset controls](2026-12-15-203-depth-camera.md) and measurement setup. Reused installed OpenCV 4.12.0. GitHub returned the versioned [PnP solver](https://github.com/opencv/opencv/blob/4.12.0/modules/calib3d/src/solvepnp.cpp) eefdc411 and [calibration implementation](https://github.com/opencv/opencv/blob/4.12.0/modules/calib3d/src/calibration_base.cpp) f90a85a0. Use more than six noncoplanar points and reserve separate check points. [OpenCV pose guidance](https://docs.opencv.org/4.x/d5/d1f/calib3d_solvePnP.html) requires camera intrinsics and distortion handling. Use one fixed, rectified synthetic profile. [Single View Metrology](https://www.robots.ox.ac.uk/~vgg/publications/2000/Criminisi00a/) motivates an explicit plane and vertical constraint. [Bodygram](https://docs.bodygram.com/platform/pose-guidelines) separates views. Never use sequential views as calibrated stereo. No private inputs sent.

**Question.** Can a floor intersection estimated from a visible base recover a vertical span when the target moves off the marked line? Compare against the same pose assuming the marked line. Test startup tilt and measured drift after setup. Known height and target position stay in the evaluator. Preselect ±2 cm as a descriptive benchmark for a synthetic rigid object only. Keep missing checks and refusals in denominators. Reject missing controls, calibration disagreement, camera drift and inconsistent image geometry. Challenge with a cropped base that mimics a farther, taller object. An independent floor contact signal is required before making claims beyond this fixture. Keep the existing manual input.

## Follow-up design after the single-view failures

Single-view uncertainty either discarded the clean views or relied on an unverified constraint. Extend [248](2026-12-15-248-plane-study.md) to simultaneous views of the tip itself. Checked the [versioned OpenCV triangulation source](https://github.com/opencv/opencv/blob/4.12.0/modules/calib3d/src/triangulate.cpp). A single best point from the linear solve would hide pixel sensitivity. Bound the intersection of the two ray bundles instead. Compare 12 and 24 cm separation with the same ±1 px and illustrative 0.5 cm vertical allowance. Only count a result when the full interval fits within ±2 cm of its midpoint. Challenge both cameras with the same wrong endpoint 5 cm below the true one. A consistent match need not be the desired endpoint. The RealSense tuning page was inaccessible and supplied no assumptions. This is a sensitivity study, with no hardware or deployment decision.

## Local evidence

[Geometry](../../measurement/fixed_station.py), [experiment](../../measurement/fixed_study.py), [regressions](../../measurement/test_fixed_station.py) and [reproduction](../../measurement/README.md#fixed-camera-sensitivity-study). Generated 720 × 1280 views with exact rectified intrinsics and known survey coordinates. Detected 12 rendered ArUco tags per camera, used 10 for pose and two withheld from the solve. Four camera setups, three lateral positions, five depths and three segment sizes. The renderer projects and rounds endpoints directly. No real keypoint model. Variations share a scene and are not independent samples of shoppers.

| Experiment | Observed outcome against ±2 cm |
| --- | --- |
| Forced to the marked plane | 74/180 within (41.1%). Mean absolute error 2.273 cm, max 5.260 cm |
| Floor intersection, visible base | 180/180 within (100%). Mean absolute error 0.094 cm, max 0.339 cm. Position error averaged 0.120 cm |
| Camera moved after calibration | 12/12 rejected (100%) for the simulated pitch, roll or side shifts |
| Cropped base appears at the mark | 5/24 within (20.8%). 19/24 outside (79.2%), none refused, max 5.294 cm |

An independent closed-form test produces identical endpoint pixels for a 190 cm segment at 194 cm with 4.41 cm hidden at its base and a fully visible 195.15 cm segment at 204 cm. The two ±2 cm bands are disjoint. A method using those endpoints alone must fail on at least one case or abstain.

### Conditional uncertainty

The evaluator tests assumed physical constraints on the **top** position. A missing independent bound raises a retry. Bound the corner rays of a ±1 px box at both depth limits, expand the height interval by an illustrative 0.5 cm each side and require both ends within 2 cm of the floor-based estimate. No measured confidence or lens distortion estimate.

- With ±10 cm allowed, 24/24 hidden cases blocked (100%) but 0/180 clean kept (0%).
- For a separate hypothetical fixture at −2, 0 and +2 cm, 60/108 kept (55.6%), 60/60 within (100%). These include repeated centre positions. Do not combine the groups.
- Falsely assuming the fixture exists admitted 24/24 hidden cases, 19/24 wrong (79.2%). A painted line cannot enforce the bound.

### Simultaneous views

Both simulated cameras estimate pose independently from the same layout. Match only the upper point. Use the midpoint if the interval is at most 4 cm wide. Separation is a simulation setting. No captures, synchronization or hardware tested.

| Separation and condition | Rejected geometry | Too wide | Kept / planned | Wrong among kept |
| --- | ---: | ---: | ---: | ---: |
| 12 cm clean | 16 | 164 | 0/180 (0%) | undefined |
| 12 cm biased | 21 | 159 | 0/180 (0%) | undefined |
| 24 cm clean | 0 | 120 | 60/180 (33.3%) | 0/60 (0%) |
| 24 cm biased | 0 | 105 | 75/180 (41.7%) | 75/75 (100%) |

The bias is a shared 5 cm endpoint mistake. The 24 cm configuration let 75/180 bad attempts through. No human accuracy inference or hardware purchase is justified. Returned usable height is null and sizing stays off in all studies.

## Checks and next work

Codex implementation. Initial tests failed on the absent module, interval routine and paired routines. Final focused tests passed 11/11 (100%). Measurement suite passed 245/247 planned (99.2%), 245/245 executed (100%), two optional MediaPipe checks skipped in the default run. Suite time 43.954 s. Ruff check and format check clean for three Python files. Two complete runs matched except timing (600.8 and 583.52 ms local simulation). No paid inference, live trial, SDK integration run, deployment or app change.

Part 2 remains active. Part 1 completed its supervised scope. Seven streams open. Next trace the manual path through the pilot when camera evidence is absent or misleading and ensure no diagnostic number becomes a verified measurement. Allow one session for that review and negative checks with GPT-6 High. The previous 4–7 session estimate assumes trustworthy scale and does not guarantee Part 2 completion. Independent endpoint validation and physical repeatability remain unresolved. Notify the owner before considering any human trial.

## TUMHARA KAAM

No phone, printed markers, human, photos or hardware purchase required.
