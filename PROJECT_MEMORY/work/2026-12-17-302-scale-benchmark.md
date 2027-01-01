# 302 · Session 7 · Independent depth comparison · 17 December 2026

Part 2 of 8. [Plan](2026-12-17-300-session-estimate.md). Codex implementation. Same G3 gap and installed OpenCV 4.12.0. Reviewed the milestone and tool guides, station setup, repository register, [150 cm results](2026-12-17-294-target-choice.md), [fixed-camera failure cases](2026-12-17-295-fixed-station.md) and [height protocol](../../measurement/HEIGHT_TRIAL.md). The paused board trial and human hold remain in place.

## Design fixed before scoring

Do calibrated simultaneous views recover the depth of a static target more reliably than assuming every point lies on a 2 m standing plane? Are agreement checks sufficient to verify scale? The prior synthetic test supplied corresponding endpoints directly. Here the matcher must find correspondence in actual data. These are camera-coordinate spans between fixed rays in clutter, without an assertion that they belong to one object.

Use Recycle-perfect and Playtable-perfect from [Middlebury 2014](https://vision.middlebury.edu/stereo/data/scenes2014/). Repeat with Recycle-imperfect for alignment sensitivity, not an independent scene. See D. Scharstein et al., [High-Resolution Stereo Datasets with Subpixel-Accurate Ground Truth](https://www.cs.middlebury.edu/~schar/papers/datasets-gcpr2014.pdf), GCPR 2014. Public academic benchmark only. Reference disparities come from structured light. Reference and candidate share the published calibration, so this tests correspondence and geometry, not absolute calibration against a separate physical ruler.

Checked [OpenCV stereo example](https://github.com/opencv/opencv/blob/4.12.0/samples/python/stereo_match.py) blob 4d5875b8 and [matcher source](https://github.com/opencv/opencv/blob/4.12.0/modules/calib3d/src/stereosgbm.cpp) blob 74d5068a through GitHub. Use native-resolution grayscale [SGBM](https://docs.opencv.org/4.x/d2/d85/classcv_1_1StereoSGBM.html), 5 px window, /16 units and published search limits. Reject guessed focal length. The [RealSense calibration guide](https://dev.realsenseai.com/docs/calibration-tools-user-guide-for-intel-realsense-d400-series/) distinguishes rectification from scale and distance checks. No device-specific limits adopted. Public files fetched to ignored local model storage only. No new repository or private uploads.

- Nine columns at 20–80% and five pairs per column with upper rows at 15, 20, 25, 30 and 35%, each lower point 50% of frame height below. 90 depth points and 45 vertical camera-axis spans per pair. Also report reference depths in the 1500–2000 mm range. No target labels supplied to the matcher. Compare candidate pinhole reconstruction against a separate reference triangulation.
- Descriptive band ±20 mm from the earlier rigid study. Count missing reference and refused predictions separately. Show errors among kept and successes among all planned points. Apply a forward/reverse agreement limit of one pixel, require at least 21 valid matches in the 5 × 5 neighbourhood and at least 21 within two pixels of the centre. Also report unfiltered forward matches.
- Negative control with baseline inflated by 3% after matching. An apparently consistent but incorrect distance is enough to reject consistency as a sufficient safety check. No thresholds adjusted from results. No single camera to stereo conversion, body estimates or size authority.

## Findings

[Reproduce](../../measurement/README.md#public-stereo-feasibility-check) · [Study](../../measurement/stereo_study.py) · [Unit tests](../../measurement/test_stereo_study.py) · [Public asset hashes](../../measurement/middlebury.sha256). Only Recycle-perfect and Playtable-perfect contribute to the combined results. Out of 180 sampled pixels, 177 had reference disparities. Missing references take precedence over rejection. These points share images and do not represent independent participants.

| Condition | Planned | No reference | Rejected | Within 20 mm | Accepted outside | Within / planned |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Fixed 2 m, all depths | 180 | 3 | 0 | 2 | 175 | 1.1% |
| Forward match, all depths | 180 | 3 | 36 | 124 | 17 | 68.9% |
| Checked stereo, all depths | 180 | 3 | 63 | 108 | 6 | 60.0% |
| Checked, baseline +3%, all depths | 180 | 3 | 63 | 0 | 114 | 0% |
| Forward match, 1.5–2 m | 95 | 0 | 12 | 73 | 10 | 76.8% |
| Checked, 1.5–2 m | 95 | 0 | 33 | 60 | 2 | 63.2% |
| Checked, baseline +3%, 1.5–2 m | 95 | 0 | 33 | 0 | 62 | 0% |
| Checked, vertical span | 90 | 3 | 52 | 34 | 1 | 37.8% |

At 1.5–2 m, 60/62 accepted depths fell inside the descriptive band (96.8%). Coverage was 62/95 (65.3%). Recycle had 24 within, 2 outside and 21 rejected, with maximum accepted absolute error 91.47 mm. Playtable had 36 within, 0 outside and 12 rejected, maximum 12.4 mm. The largest error across all depths was 176.5 mm. Counting accepted values alone obscures refusals. The fixed-plane control on a cluttered scene tests the assumption of a shared depth. It does not assess a verified planar target.

The separate Recycle-imperfect comparison gave 19 within, 2 outside and 25 rejected among 46 points in the same distance band. The largest accepted error there was 189.83 mm. Rectification changes the pixels being sampled. This is not a paired estimate of the effect of alignment alone.

## Verification and decision

The first unit run failed on the missing implementation. Final focused tests 10/10 (100%). Measurement suite 255/255 executed (100%), 255/257 planned (99.2%) in 55.914 s. Two opt-in real MediaPipe checks skipped. Ruff check and formatting clean. Two runs matched on all output fields except timing. Matching took 9.97–10.92 s per native image pair on the first local single-thread run and 14.78–17.24 s during the parallel regression run. No mobile latency claim. Checked all three reference maps against OpenCV decoding. Finite masks matched and positive values agreed after accounting for OpenCV's display scale factor of about 254.97. No paid inference.

Stop treating matching consistency as a sufficient scale test. Erroneous calibration can survive the same agreement checks. The scenario also lacks independently verified anatomical endpoints. Keep automatic sizing disabled. Reuse the existing manual measurements, catalogue labels and unconfirmed result path. No phone trial, customer data, APK, backend change, new hardware or deployment. The study does not prove that another device or capture method would fail.

Part 1 complete at supervised scope. Part 2 active, seven streams open. Both sessions planned at request 300 are complete. Next use GPT-6 High for one focused session on brand chart boundaries, ambiguous labels and unit conflicts using synthetic inputs. Full Part 2 duration remains unknown. Before automatic measurement, establish a credible physical reference with known scales and visible endpoints on the actual station, then compare against independently measured held-out subjects under approved conditions. Give the owner advance notice before any physical test.

## TUMHARA KAAM

No new phone connection, board, photos, purchases or human capture required.
