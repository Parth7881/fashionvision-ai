# Part 2 · Session 32 · Distance evidence and frame input

Started 18 December, closed 19 December 2026 local time. Continued G3 after the [five open checks](2026-12-18-425-part2-open.md). Codex GPT-6 direct work. GPT-6 High recommended for the next camera audit. Same gap and tools. Checked the G3 register, milestones, tool guide and measurement instructions. No new provider, package or repository. Public documentation and source reads worked. No personal input submitted to a search or external model.

## Failure and fix

Before the patch, copying one middle observation into all three positions of each target passed 6/6. Swapping near and far also passed 6/6. The [numeric scorer](../../measurement/station_audit.py) now compares every valid pair for each target before considering survey data. Identical observations and non-decreasing projected scale with increasing distance cannot support a positive result on either side of the conflict. Outside errors and missing evidence stay visible. The repeated batch now scores 0/6, the correctly ordered example 6/6. No change to the ±20 mm diagnostic or fit authority.

The new in-memory reader consumes an ordered six-slot sequence with no reference argument. It returns numeric observations and failure codes, without paths, frame storage or EXIF. A malformed batch fails. An unusable frame remains a null observation. The [tests](../../measurement/test_station_audit.py) cover repeated centres, horizontal translation, reversed distance, missing middle, dimensions, failures and a genuine detector round trip. Slot order alone cannot prove distance. Resizing a single frame can fake decreasing scale. Require surveyed positions, fixed optics and separate original attempts.

Compared [Agisoft scale bars](https://agisoft.freshdesk.com/support/solutions/articles/31000162602) with [OpenCV projection](https://docs.opencv.org/4.x/d9/d0c/group__calib3d.html), [marker detection](https://docs.opencv.org/4.x/d5/dae/tutorial_aruco_detection.html) and the registered [OpenCV 4.12 implementation](https://github.com/opencv/opencv/blob/4.12.0/modules/objdetect/src/aruco/aruco_detector.cpp). Reused the installed 4.12 detector and subpixel refinement. Kept scale separate from the held-out object. Rejected using the known object to correct scale or relying solely on exact duplicate matches. [CameraX output transforms](https://developer.android.com/media/camera/camerax/transform-output) inform the upright pixel requirement. The reader does not recover crop or camera intrinsics.

## Local results

The previous example used approximately 60 mm for all tags. The [print generator](../../measurement/make_sheet.py) actually uses 48 mm target tags and 60 mm tape tags. Simulated those sizes at the planned six positions. The sheet itself has only a 210 mm vertical span. It cannot supply either long target intact.

Reused [first](2026-12-18-412-raised-photo.md) and [second](2026-12-18-414-plain-wall.md) image coordinates only. Observed 802.5 and 1428.5 vertical pixels per nominal 1600 mm. For a hypothetical 2 m pinhole camera this suggests focal lengths near 1003 and 1786 px. Neither is a measured intrinsic. The [old tab upper edges](2026-12-18-421-old-wall.md) give apparent lateral drift of 21.93 and 19.07 mm respectively over nominal 1200 mm. The first fails the existing 20 mm alignment guard. The second only clears this geometry screen. No survey or trial credit.

Run the [resolution study](../../measurement/station_resolution.py) as described in the [setup](../../measurement/README.md#independent-rigid-target-audit). Grayscale simulation with no blur or with Gaussian blur followed by JPEG quality 75. All counts are synthetic within-band comparisons out of six.

| Upright height px | Clear | Sigma 1 px | Sigma 2 px | Local ms per slot across profiles |
| ---: | ---: | ---: | ---: | ---: |
| 720 | 0 | 0 | 0 | 1.9–3.3 |
| 1440 | 6 | 6 | 0 | 7.0–12.6 |
| 2559 | 6 | 6 | 6 | 19.0–34.0 |

Two CPU threads including generation and scoring, one run. The 30/54 within count includes intentional failure conditions. Missing or small markers account for the other 24. Maximum scored nominal error 4.504 mm. No inference cost or phone latency measured. [Link Probe](../../mobile/android/stationprobe/linkprobe/src/main/java/ai/fashionvision/inferenceprobe/ProbeActivity.java) requests 640 × 480 with fallback. [Grid Probe](../../mobile/android/stationprobe/gridprobe/src/main/java/ai/fashionvision/gridprobe/GridActivity.kt) leaves resolution selection to CameraX. Neither establishes delivered scale. Extra calls to evaluate with upright heights 640, 1280, 1920 and 2560, width three quarters of height and focal pixels rounded from 1003 × height / 1440, scored respectively 0, 0, 3 and 6 of six at sigma 2. Even clear 640 scored zero. Inspect actual delivery before choosing hardware settings. Do not infer that every phone must use 2560.

30/30 focused checks including the [reference scenarios](2026-12-18-428-wall-range.md). Full measurement suite 409/409 with optional SDK tests enabled, 52.010 seconds. Ruff passed on five changed Python files. Register check verified 61 rows. No phone operation, participant, backend change, upload or deployment. All five checks remain open. Next, prepare camera stream and orientation checks offline, keeping manual fallback and independent validation separate.

## TUMHARA KAAM

No new photo, purchase, phone connection or participant. See [current tools](2026-12-18-427-tools.md).
