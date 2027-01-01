# Camera scale and capture experiment

## Session 70 two-reference Measurement Lab

The opt-in Android lab estimates section spans from an independently aligned reference beside the torso. It cannot measure the distance from the rail to a person. A misplaced rail can pass the image checks and bias both sites. This mode is ineligible for store export, sizing and unassisted use.

Use a fixed, rectified rear camera. Three pink square centres on the left wall and three green square centres on a separate vertical rail on the far right must each have two independently verified 500 mm gaps. Each outer span must cover at least 400 pixels. Put the rail at the centre depth of both sections in each pose. Check both poses independently. Never substitute an arm, nearest skin surface, floor contact or synthetic overlay. If the required alignment cannot be established, keep the mode off.

For the supervised metric lab only, the optional build property format is `fvStation=Pwall,near,far,alignment,residual` with integer values replacing the names. First three are surveyed lens distances in mm. Alignment is the positive maximum absolute centre mismatch in mm. Residual is a positive ppm bound including ruler spacing, wall survey, perspective, distortion, marker localization beyond one pixel per span and remaining optical effects. Range screening is nominal. Include endpoint and range uncertainty in the independent survey. No real profile has been established. The store accepts no P profiles.

The camera computes a separate reference ratio for each accepted frame. Multiplying apparent width by wall pixel span divided by rail pixel span is equivalent to using the rail pitch directly. The wall still controls frame registration. No inference about where the person stands follows from observing the ratio. Two stable observations per view, all pairings and existing budget checks remain required. Debug estimates do not certify a torso circumference.

For synthetic replay, build Link Probe JVM tests with the supervised and metric lab flags and no station. In the isolated LiteRT environment with JAVA_HOME set, run `python -B -m measurement.fit_replay --paired`. This uses generated images and test-only geometry, never a live profile.

## Session 70 physical scale review

Run locally from the project root in the measurement environment. Use only an empty wall frame with the known six red foot badges on the left. A flat horizontal ruler needs one clearly isolated row of 31 long dark centimetre ticks. Keep the printed endpoints visible. The diagnostic checks the apparent span against a nominal 300 mm only after detection. It cannot identify tick labels, prove a common plane or certify an instrument. Check printed endpoints separately. Missing or ambiguous rows give no width. A regular unrelated pattern can imitate a scale.

```powershell
python -B -m measurement.calibration_check --empty-wall "local-empty-wall.jpg"
Get-Content -Raw "local-numeric-survey.json" | python -B -m measurement.calibration_check
```

Numeric input has two keys. `batch` is the existing [station audit](station_audit.py) input with both survey and widths for all six attempts. Use the same rectified stream and independently verify optics. `geometry` contains:

- `reference` as [lens-to-reference mm, absolute error mm].
- `centres` with keys `front_chest`, `front_waist`, `side_chest`, `side_waist`. Each is a surveyed [lens-to-centre mm, absolute error mm] covering movement. A wall clearance is insufficient.
- `residual_ppm` as a positive upper bound including remaining lens and scale errors across all used planes. `max_span_mm` is the largest circumference to check, not the width.

The tool encloses all centres in one interval compatible with [StationScale](../mobile/android/stationprobe/linkprobe/src/main/java/ai/fashionvision/inferenceprobe/StationScale.java). It checks the 1% and 10 mm budgets and both reference distance ranges. It cannot establish the provenance of supplied bounds. Exit 0 means numerical consistency only, 1 means diagnostic or incomplete evidence, 2 means unusable input. No profile is installed. Keep private survey records outside source control.

## On-device synthetic display · Session 56

The [Android Link Probe](../mobile/android/stationprobe/linkprobe/README.md#synthetic-display-only) can test the [front and side board](torso_board.html) directly. Generate the display with `python -B -m measurement.torso_fixture` in the measurement environment. This path uses live rear-camera preview, OpenCV and bundled CPU models. It needs neither a recorded clip nor an upload. Frame only the synthetic screen, with no people, reflections, labels or private items. The upper-section widths are display pixels. Never use the wall tape, garment label or known answer to tune them. Physical verification and participant capture remain separate.

## Paired upper torso and waist challenge · Session 54

In the isolated direct LiteRT environment below, run the following from the root. No camera, file selector or participant input is used.

    & .\measurement\.venv\Scripts\python.exe -B -m measurement.torso_bench

The [challenge](torso_bench.py) runs seven pairs of synthetic fronts and sides, keeps refusals, and reports pixel spans. Only the first two pairs enter the [Android check](../mobile/android/inferenceprobe/README.md). The upper maximum and lower minimum are controlled image features. They do not establish anatomical landmarks. Only this challenge opts into the lower band and stricter two-view alignment. Both views must support the extremum at the same registered level. No correction of the previous optical replay.

Each of three accepted Android reference sections drives five rigid contours at 2.5 virtual mm per pixel. The ellipse is one hypothesis. Extra-angle projections are simulated from known contours, independent of the two-view estimator. The ideal and uncertainty-envelope comparisons are feasibility studies only. The outputs usable_chest_mm and usable_waist_mm stay null. See [results](../PROJECT_MEMORY/work/2026-12-21-501-android-spans.md).

## Direct LiteRT outline · Session 52

For local public or synthetic checks, append `--litert` to replay, bench-video or bench-camera. The [direct engine](pose_link.py) runs the verified detector and pose models afresh on each frame. It projects a probability mask and 33 landmarks back into the upright input. It does not load MediaPipe Tasks or fall back to it. Missing runtime or invalid model output stops this path. The default remains MediaPipe Tasks. Check the final `pose_engine` field. No setting grants permission for personal footage or enables sizing.

Example for an existing optical display recording on this workstation with the isolated LiteRT 2.3.0 install, in a fresh PowerShell session from the root. Replace the example file path with the approved local board clip.

~~~powershell
$env:PYTHONPATH = (Resolve-Path .\tmp\fv214\site).Path
& .\measurement\.venv\Scripts\python.exe -B -m measurement bench-video .\measurement\private\board.mp4 --synthetic-display-only --unfiltered --litert
~~~

For the optional direct tests set FV_RUN_LITERT_TESTS=1 in that shell. The comparison tests also need FV_RUN_MEDIAPIPE_TESTS=1 and load the reference SDK, which can send usage metrics. Excluding that SDK in a direct run does not certify all network or device behavior. See the [verification note](../PROJECT_MEMORY/work/2026-12-21-495-direct-mask.md).

## Synthetic board recording · Session 51

The [timed board](torso_board.html) uses the two PNGs generated by the [fixture](torso_fixture.py). Open the page locally on the laptop and press F11. The page never opens a camera. This check requires no webcam driver or USB debugging. Only the normal phone camera operator can start a recording. Before starting, check that only the synthetic board area appears, with all seven markers. Avoid people, reflections, notifications and private background content. Mute audio capture if available. The phone may store and sync video or audio. Keep it local and avoid recording if privacy cannot be assured.

Use a stable landscape rear camera, 1× and 1080p, parallel to the screen. Aim for the board to cover roughly three quarters of the frame height. Start phone recording, then press Space on the laptop. The page switches directly after 8 seconds of front view to 5 seconds of side view. Stop recording when the front returns. Esc or hiding the page stops the sequence. Transfer only that clip to an isolated local folder. Review it for private content before analysis.

From the root run the following only on a synthetic board recording. No webcam or device access is needed. MediaPipe may send usage metrics.

```powershell
& .\measurement\.venv\Scripts\python.exe -B -m measurement bench-video .\measurement\private\board.mp4 --synthetic-display-only
```

The [runner](__main__.py) accepts local MP4, MOV or AVI. It uses the file timestamps, stops at a completed pair or 30 s of video, checks the board before pose inference and reports virtual display spans. It does not use audio. No physical body measurement or sizing authority follows from this check. The input file remains on disk until its owner removes it.

Choose the processing mode **before** evaluating new footage. For the optical Vivo board trial append `--unfiltered` to the command above. This keeps the rectified pixels without extra smoothing. The default Gaussian filter remains for the previously tested digital codec fixtures. Both use the same marker, pose and hold checks. The synthetic screen's inner markers must decode in the source or its rectification. Their exterior contour centres must match the nominal positions within 2 px and agree with all available decoded positions. Neither mode fills dropped frames. The [first optical result](../PROJECT_MEMORY/work/2026-12-21-494-vivo-board.md) is development evidence only. Record failures separately and avoid selecting the closer answer after comparison.

## Upper torso diagnostic · Session 50

The [local runner](__main__.py) now measures visible front width and side depth at a common projected level. Only use approved public or synthetic media. Human capture remains on hold. No person, personal recording, reference chest answer, size label, API or customer data belongs in this check. MediaPipe may send usage metrics. The local trial observed failed uploader requests. Do not assume an offline privacy guarantee.

**No camera needed for verification.** From the project root in PowerShell run

```powershell
$env:FV_RUN_MEDIAPIPE_TESTS='1'
& .\measurement\.venv\Scripts\python.exe -B -m unittest measurement.test_torso -v
```

The [tests](test_torso.py) include a generated video and a simulated camera feeding the real model. For an existing permitted, level, rectified recording use the existing replay command with `--public-or-synthetic --survey-cm LENS_HEIGHT TAPE_DEPTH LINE_DEPTH --diagnostic-torso`. Supply independently surveyed positive centimetres. Keep all three upright ArUco centres at the [station heights](station.py). An ordinary tape photo or shirt photo cannot supply these inputs.

**Optional physical bench, no people.** This is a local OpenCV camera, separate from the Vivo app. Use only a camera already identified by the operator. Keep other people, reflections and private content out of view. Generate the two [synthetic test boards](torso_fixture.py) with `& .\measurement\.venv\Scripts\python.exe -B -m measurement.torso_fixture`. Display the resulting front image on another screen. Align it squarely with the fixed camera. All four outer corners and three inner markers must be clear. Aim for the full board to occupy at least 600 camera pixels per side. Keep the side image ready in the same position.

Only after reviewing the camera, field of view and metrics notice, the operator can run the following command, replacing INDEX with the known local integer camera index. Running it starts that camera.

```powershell
& .\measurement\.venv\Scripts\python.exe -B -m measurement bench-camera --device INDEX --start-synthetic-display-only
```

After `capture_front`, switch directly to the side board. A missing board or lost pairing requires front again. Ctrl+C cancels. The runner releases the stream on exit, including failure. The 30 s deadline is checked after reads and cannot interrupt a blocked driver. The application writes no camera frames. Check the hardware indicator after closing. The command requests 1080p and rejects a short dimension below 550 pixels. A driver can ignore the request.

The bench uses a **virtual** display plane. Expected front and side spans are 380 and 260 virtual mm at 1,200 virtual mm above the fixture baseline, regardless of monitor size. These values stay in evaluation. No physical scale follows from them. The [estimator](torso.py) cross-checks mask boundaries against contrast, smooths adjacent rows and declines unclear peaks. Its search band and posture criteria are experimental. A gap in the neck mask can be bridged for framing only with supporting pixel contrast. It cannot recognize every obstruction. A clothed outline can differ from the body. The ellipse proxy is an illustration of shape ambiguity. The conditional convex range assumes exact orthogonal spans, ignores scale, clothing and pose error and is not a confidence interval. Never copy these numbers to manual or supplier fields. Camera sizing stays off.

## Public point-cloud comparison

[Session 46](../PROJECT_MEMORY/work/2026-12-20-462-cloud-review.md) compared a local OpenCV estimator with paired tailor readings. This is a negative research result. Keep it out of store builds, size decisions and training. It expects a prescaled, upright, full-body 360° cloud in the published raised-arm pose. A phone image, a depth frame and two silhouettes do not supply that input.

Use the [SINTEF dataset](https://doi.org/10.82923/h5fd-s294) by Trine Kirkhus and colleagues under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). For a fresh reproduction, place only `point-clouds.tar.gz` and `measurements.csv` under an excluded local temporary directory. Leave the archive compressed. The [reader](cloud_review.py) checks byte sizes and SHA-256 digests, reads the metric coordinates in memory and skips the colour fields. No network fetch or extraction is part of the program. From the project root run

    & '.\measurement\.venv\Scripts\python.exe' -B -m unittest measurement.test_cloud_girth -v
    & '.\measurement\.venv\Scripts\python.exe' -B -m measurement.cloud_review tmp/station46-public

The [estimator](cloud_girth.py) receives XYZ in mm with Y upright and X across the arms. It finds sustained lateral widening and compares adjacent 10 mm sections below it. It estimates narrow waist and fullest bust. Neither landmark certifies an underarm chest or a supplier waistline. Sufficient point density and a plausible height cannot establish a correct pose or anatomical level.

Compare the output digest before interpreting results. The local digest over the four prediction sets was `026b72ac1b930d2a8286a3ac0458a02bbda17643966f5f06db87c553a7da8fc5`. Differences in floating point or library versions require investigation. The program matches the exact recording names in the reference table, includes refusals in the denominator and keeps the unpaired extra recording out of the score. `raw_10` counts absolute differences up to 10 mm. `within_total_budget` remains null because a bound on the reference error is missing. The spacing diagnostic uses reference levels after prediction. No individual measurements are written. Remove the temporary copies after verification.

For the [Android offline detector comparison](../mobile/android/inferenceprobe/README.md), run the synthetic exporter from the repository root.

    & .\measurement\.venv\Scripts\python.exe -B -m measurement.wall_fixture --synthetic

This creates `tmp/fv230/walls.bin` with five paired geometric scenes, shadow on then off. It keeps identical output and rejects different existing content. The 9,216,000 bytes are packed RGB without a header. Keep this file local. No customer image or live camera input belongs in this check.

**G3 is in progress.** The board trial is paused. Continue automated testing with public or synthetic fixtures. The [two-page A4 PDF](G3-station.pdf) and the local Python environment are available. The separate rod check below is for an empty scene only.

## Standing-distance rod diagnostic

[Wall tabs](wall_tabs.py) is an offline spacing diagnostic for three gold strips on a neutral background. Run `& '.\measurement\.venv\Scripts\python.exe' -B -m unittest measurement.test_wall_tabs -v`.

For the known upright white tape with six consecutive red one-foot badges, call `foot_wall_spans(image)` on a BGR uint8 frame. No manual points required. It returns `upper_mm`, `lower_mm`, `full_mm` between gold strip upper edges and `check_mm` for the largest badge residual. A `Retry` means no reading. The six-badge pattern must be known in advance. A similar pattern with another pitch can produce a false scale. Keep these [wall measurements](../PROJECT_MEMORY/work/2026-12-22-597-tape.md) separate from body measurements.

For a full upright BGR uint8 frame with strips to the right of the tape, call `detect_wall_tabs(image)` for three (x, y) upper-edge points, ordered top to bottom. No strip windows or target distances are supplied. Search uses a maximum long side of 2048 px. It requires a unique aligned set and checks the blue-channel drop across the tape-side 10–40% of each strip at source resolution. Ambiguous or unstable results raise `Retry`. For millimetres use `automatic_wall_spans(image, marks)` with five manually located tape points in original pixels, 40 cm apart in increasing row order. Read `full`, `upper` and `lower` for first to third, first to second and second to third upper-edge gaps. Each is rounded separately. These checks do not read the printed numbers or establish physical accuracy on another plane. See the [local replay](../PROJECT_MEMORY/work/2026-12-21-546-auto-tabs.md).

For historical **centre** comparisons pass the frame, the same five ticks and three fixed top-down half-open windows to `wall_spans`. The default checks complete colour extents. Explicit `method="vertical"` checks both row boundaries against blue-channel contrast. Explicit `method="midpoint"` checks centre stability only. Record refusals separately. Never auto-switch after a failure. These centres differ from the [historical top-edge convention](../PROJECT_MEMORY/work/2026-12-18-421-old-wall.md).

The [projection experiment](rod_projection.py) simulates a vertical object and a tape in an ideal level camera. Only the synthetic renderer knows the length. The existing estimator receives projected pixels. Run `& .\measurement\.venv\Scripts\python.exe -B -m unittest measurement.test_rod_projection -v` from the project root. The [scenario tests](test_rod_projection.py) vary lateral position, camera distance, protrusion and side angle. Never apply a simulated offset to a real person or rod. The distance from the wall to a rod's front surface does not locate the visible endpoints relative to the tape face.

For the [raised rod](../PROJECT_MEMORY/work/2026-12-18-405-rod-floor-photo.md), use 30, 70, 110, 150 and 190 cm. The first, third and last ticks set the scale. The second and fourth are checks. The owner has disclosed the measured rod length. Keep it outside the prediction inputs. Treat the comparison as exploratory.

For a separate tip check use [audit_strip](rod_edges.py) on a manually selected upright grayscale strip showing the complete rod and plain background on either side. Pass the visually marked top and first row below the rod relative to the strip. Record disagreements. Do not adjust the crop until it agrees. A pass only confirms that the same vertical contrast span appeared at three thresholds. A shadow, bright cap, unusual background or occlusion can still bias the result. Never infer tape positions from the span. See [the box demo](../PROJECT_MEMORY/work/2026-12-18-410-rod-edges.md).

For the [downward tape with floor at 204 cm](../PROJECT_MEMORY/work/2026-12-18-404-floor.md) use 44, 84, 124, 164 and 204 cm in place of the five default marks below. The same 40 cm spacing applies. No inferred floor mark.

Use the [manual point calculator](rod_trial.py) only for the [empty wall setup](../PROJECT_MEMORY/work/2026-12-18-397-rod.md). Keep the original local and unchanged. Record all attempts including unreadable marks. In one coordinate system supply five (x, y) pixels at printed 10, 50, 90, 130 and 170 cm on the same metric edge and two rod end centres to `predict(marks, ends)`. Withhold the measured length. Reject unclear tips or a visibly bent tape before marking. The rod must be parallel, beside the tape and at the same camera distance.

Three control marks define a 1D mapping. The two unused marks must each agree within 10 mm. The result includes the largest discrepancy and a sensitivity check shifting each control and tip by ±2 pixels along the fixed axis. This does not bound depth, lens or labelling errors. Freeze the prediction before collecting the actual length. Only then call `compare(predicted, first, second, bound_mm)` with two realigned spans and a justified full-span error bound in mm. Use None for an unknown bound. The ±20 mm comparison uses both reading intervals and excludes image uncertainty. Even consistent readings from the same tape cannot establish absolute scale.

Run `& .\measurement\.venv\Scripts\python.exe -B -m unittest measurement.test_rod_trial -v` at the project root. No app integration or body measurement. See the [human trial prerequisites](HEIGHT_TRIAL.md).

Before a live human trial, [notify Dhruv in advance](../PROJECT_MEMORY/work/2026-12-15-216-vivo-linked.md), explain the test and data handling, and wait for confirmation and participant consent. USB connection alone does not authorise a personal capture.

## One-ruler screen check

Open the [ruler guide](../mobile/android/stationprobe/gridprobe/target.html#guide) locally in full screen. Use the transparent 30 cm ruler and measure between the centres of the two crosses. Record the run code and mm reading at W (horizontal), H (vertical) and D (diagonal). Skip camera mode. Stop if the code changes. Keep the displayed surface flat and avoid pressing the glass.

Pass the three observed codes in W,H,D order and the three lengths to `display_check.ruler_geometry`. Positive residual means the measured D exceeds the diagonal implied by W and H. This assumes perpendicular display axes. Common ruler bias can go undetected. Never reuse these readings as an independent paired trial.

## Synthetic multi-angle torso sections

[Session 43](../PROJECT_MEMORY/work/2026-12-19-455-surface-cues.md) adds [front depth features](surface_cues.py) and [paired evaluation](surface_study.py) on the same temporary assets. The nominal report counts chest and waist only when both the selected row and estimated perimeter meet their respective tolerances. The separate oracle mode uses the labels to count how often any of four existing methods could have matched, allowing different methods for each site. Never use oracle results as predictions.

~~~powershell
& '.\measurement\.venv\Scripts\python.exe' -B -m unittest measurement.test_surface_cues
foreach ($group in 'tmp/public41','tmp/public41old') {
    & '.\measurement\.venv\Scripts\python.exe' -B -m measurement.surface_study $group
    & '.\measurement\.venv\Scripts\python.exe' -B -m measurement.surface_study $group --oracle-switch
}
~~~

[Session 42](../PROJECT_MEMORY/work/2026-12-19-454-orbit-levels.md) adds an offline [row selector and bar check](orbit_levels.py) and [evaluation](orbit_level_study.py). Front and side masks use a common orthographic grid. The selected row drives a virtual level camera orbit. Real phones do not supply these conditions. Use the two session 41 directories separately. The optional oracle sweep deliberately uses reference heights for a sensitivity control. Exclude that sweep from prediction scores.

~~~powershell
& '.\measurement\.venv\Scripts\python.exe' -B -m unittest measurement.test_orbit_levels
foreach ($group in 'tmp/public41','tmp/public41old') {
    & '.\measurement\.venv\Scripts\python.exe' -B -m measurement.orbit_level_study $group
    & '.\measurement\.venv\Scripts\python.exe' -B -m measurement.orbit_level_study $group --oracle-sweep
}
~~~

[Session 41](../PROJECT_MEMORY/work/2026-12-19-453-orbit.md) checks a new [support integral](orbit_section.py) against independent polygon perimeters. One binary scanline per simulated angle, centred pinhole camera, fixed radius and known section. The mixed silhouette estimator has no verified uncertainty bound. Never use its output as a store measurement.

Run from the root with the local public fixtures in temporary storage. No network access during evaluation.

```powershell
& '.\measurement\.venv\Scripts\python.exe' -B -m unittest measurement.test_orbit_section measurement.test_orbit_study
& '.\measurement\.venv\Scripts\python.exe' -B -m measurement.orbit_study tmp/public41
& '.\measurement\.venv\Scripts\python.exe' -B -m measurement.orbit_study tmp/public41old
```

If the temporary directories are absent, use [this revision](https://github.com/makehumancommunity/makehuman/tree/a8bc2d54ff0ac92e78ff71431b1023eda42bf482/makehuman/data). Each directory takes unmodified bytes of 3dobjs/base.obj saved as base.obj.ref, plus 24 files from targets/macrodetails. Use the young group in the first directory and old in the second. For each template (female and male) use all three base displacements and all nine universal weight and muscle combinations for that group. The exact names, unit convention and combined digest checks are in [the fixture reader](section_fixture.py). Do not execute external code or include assets in builds. Tests use constructed polygons and do not require downloaded data.

The [study](orbit_study.py) returns aggregate JSON. Every attempt contributes to the denominator. Refused means no prediction. Unsupported means a prediction without an isolated reference. Error means and maxima include only scored pairs in mm. The 10 mm comparison here excludes physical reference uncertainty. The unguarded branch is a negative control only.

## Synthetic camera pixels

See the [grid review](../PROJECT_MEMORY/work/2026-12-18-354-grid-review.md) before interpreting old display ratios. Paired records must use the phone's five-decimal precision. A square warp can hide differences in physical pitch. Keep check lengths independent.

Run the [pixel study](pixel_girth.py) and [controls](test_pixel_girth.py) from the project root.

```powershell
& .\measurement\.venv\Scripts\python.exe -B -m measurement.pixel_girth
& .\measurement\.venv\Scripts\python.exe -B -m unittest measurement.test_pixel_girth -v
```

Use only the constructed 380 × 240 mm box, centred 1,500 mm orbit and simulated 1,920-pixel image. The one-at-a-time limits start with exact projected endpoints. The joint scenarios instead use quantized blurred profiles and compare against known endpoints. They assume a level, rectified camera. Neither the nominal focal length nor the radius is a device reading. Never combine single-variable limits as simultaneous tolerances.

The separate strip control assumes a straight edge over 65 aligned rows, a fixed nine-pixel Gaussian blur with sigma 1.1, bounded integer jitter, known clipping endpoints and 11 grey patches. A mismatch can invalidate the edge even when the recovered perimeter interval looks narrow. The strip control cannot establish these conditions on real data. Report both refusals and accepted endpoint errors. See [session 21](../PROJECT_MEMORY/work/2026-12-18-352-pixel-girth.md).

## Multiple directions and perspective

Run the [offline projection study](angular_girth.py) from the project root with the measurement Python environment.

```powershell
& .\measurement\.venv\Scripts\python.exe -B -m measurement.angular_girth
& .\measurement\.venv\Scripts\python.exe -B -m unittest measurement.test_angular_girth -v
```

Each scenario reuses the same 12 constructed convex outlines. `observed` counts midpoint errors up to 10 mm. `bounded` counts conditional intervals with half-width plus the synthetic reference allowance (0.001 mm) up to 10 mm. `outside_interval` counts reference values missed. Compare rows separately. The tight, loose and scale-only cases inject aligned width and scale errors and alternating yaw where specified. They are deterministic stress cases.

`perimeter` takes orthogonal spans over 180°. `perspective` takes both normalized tangent coordinates in a centred, level pinhole orbit around a fixed section. It requires known poses, metric radius and error limits. It cannot recover scale from images alone. [OpenCV tests](test_angular_girth.py) use projected vertices and closed polygon lengths. The result describes a convex hull. A hidden indentation, clothing changes, movement and inconsistent anatomical level can invalidate its use as a body measure. See [session 20](../PROJECT_MEMORY/work/2026-12-18-351-angular-girth.md) for assumptions and limits. No camera or application integration.

## Two-view girth experiment

The [session 19 pilot target](../PROJECT_MEMORY/work/2026-12-18-350-fit-tolerance.md) is ±10 mm total girth error. For a synthetic batch, pass a common conservative reference allowance to `compare(attempts, reference_bound_mm=...)`. It counts a result only when absolute error plus the allowance is at most 10 mm. Leave the bound unset if unknown. A zero allowance requires exact synthetic truth. Report all attempts first, including refusals, then the matched subset. A subject passes the repeat check only if every supplied attempt passes. The built-in stress test uses a 0.001 mm numerical allowance on constructed shapes. No real-world accuracy follows from its percentage.

From the project root run the following offline checks.

```powershell
$py = '.\measurement\.venv\Scripts\python.exe'
& $py -B -m measurement.girth_study
& $py -B -m unittest measurement.test_girth_study -v
python -B .\mobile\tool\test_loopback.py
```

The [experiment](girth_study.py) generates binary rows representing a front and right view. Scale, correct plane, correspondence and unobstructed visibility are supplied assumptions. It rejects broken, clipped, unverified and mismatched pairs. This tests arithmetic only. No camera pipeline locates a waist or detects loose clothing here.

The ellipse estimate uses the full widths and integrates a quarter arc. The references use a separate polygon approximation and two analytic shapes with the same projections. Even exact scale leaves the outline between projections ambiguous. The [local API check](../mobile/tool/test_loopback.py) exercises a chart boundary on which those outlines disagree. Keep the estimates outside the manual contract. The API checks the declared source and cannot detect an estimate deliberately mislabelled as a manual entry.

For synthetic comparisons only, use one `Attempt` per planned attempt and site. Include every attempt, recording a refusal as `None`. Omit no failures. Do not submit a batch for methods that were never run. Use normalized entries from the public response example only in tests. Keep site definitions, trial numbers and splits fixed. A numeric reference and identical site names cannot establish real independence or anatomical equivalence. The summary separates all held-out attempts from the subset with all three results. Compare subject-weighted and attempt-weighted errors alongside coverage. A supplied height, trouser label or chest proxy cannot be scored as a girth.

No live scan, photos, identifiers, demographic inputs, keys or external calls belong in this study. Real comparisons require a separate approved protocol. See [session 17](../PROJECT_MEMORY/work/2026-12-18-345-girth-study.md).

## Lens and plane comparison

Offline only. Run from the project root. The [public grid study](grid_study.py) reads the five small numerical files from [Microsoft Research](https://www.microsoft.com/en-us/research/project/a-flexible-new-technique-for-camera-calibration-2/). They are already cached locally. To populate a fresh cache use the following PowerShell commands. A [hash mismatch](msr-zhang.sha256) stops the run.

```powershell
$dir = New-Item -ItemType Directory -Force measurement/models/msr-zhang
foreach ($name in 'one','two','three','four','five') {
    $file = "imagepoints$name.txt"
    Invoke-WebRequest -Uri "https://www.microsoft.com/en-us/research/wp-content/uploads/2016/12/$file" -OutFile (Join-Path $dir $file)
}
$py = '.\measurement\.venv\Scripts\python.exe'
& $py -B -m measurement.grid_study
& $py -B -m measurement.rectified_station
& $py -B -m unittest measurement.test_grid_study measurement.test_rectified_station
```

The first indexed corner of each square gives an 8 by 8 grid. Assume equal pitch. Fit a lens on the perimeter of four views, leaving the fifth out. Repeat for every view. Use four extreme anchors to map the evaluation plane. Check the remaining 24 edge points in both axes, 36 internal vertical positions and six vertical spans, each relative to seven pitches. Compare a single vertical scale, four-anchor projection and lens correction followed by projection. One percent of grid height is a diagnostic band. Check all rows, including refusals. These coordinates cannot establish absolute physical dimensions.

The [synthetic station](rectified_station.py) supplies rounded pixel centres from a forward model with two radial coefficients. Four extra anchors 30–33 at x ±500 mm and y 100 and 1800 mm define the plane. Three scale tags at x −400 mm must independently agree within 10 mm. The existing target geometry guard and [endpoint scorer](station_audit.py) evaluate both sides. The simulation assumes known intrinsics and uses an externally supplied placement flag. It skips detection, mounting errors and actual lens calibration. No existing printed board, mobile client or physical setup is changed. See [conditions and limitations](../PROJECT_MEMORY/work/2026-12-18-309-lens-plane.md).

## Unknown stream correction

Run `& '.\measurement\.venv\Scripts\python.exe' -B -m measurement.stream_study` from the root after caching the verified grid files above. This [offline experiment](stream_study.py) compares a single validation view with a four-view check on the same published points. For each final test view the remaining four must all meet the existing 1% diagnostic band with plane correction alone. If they do, leave the delivered lens geometry unchanged. Otherwise validate a two-term radial fit four times, training on three views and checking the fourth. Only after all four pass, fit the four together and score the untouched test view once. Invalid geometry or inconsistent fits cause refusal. An outside result stays outside. Do not switch methods after observing the test result.

This studies a fixed 640×480 public grid with no customer inputs. The scripts cannot verify that five views share a lens, stream, zoom, orientation, crop or processing state. Distinct numeric grids can still represent nearly identical poses. Camera2 characteristics alone cannot prove the applied correction. Never transfer a fitted model to another stream. The [session 13 report](../PROJECT_MEMORY/work/2026-12-18-311-vivo-optics.md) records the unsuccessful baseline and revised comparison. Any pilot needs separate evidence of stream stability and an independent physical reference.

## Pair a display run with physical readings

The [full-screen guide](../mobile/android/stationprobe/gridprobe/target.html#guide) labels each run. Keep W (top row width) and D (dot gap) and their codes before and after the same capture. Use the code at each observation, in W, D, W, D order. Use a separate reference for D and document error bounds in mm for each complete span, including alignment. Graduations alone cannot establish the bounds. Keep D withheld until W and the five ratios are frozen. Use only a complete uncorrected trial from [Grid Probe](../mobile/android/stationprobe/gridprobe/README.md#optional-display-scale-check).

Before a new trial, [display_check.plan_reference](display_check.py) checks whether any five-decimal ratio could satisfy both ±1% endpoints at zero drift for the proposed spans. Supply separate, documented bounds on the complete width and gap readings. Graduation spacing alone cannot establish a bound. A shared ruler or missing bound gives `unverified`. For example, independent ±1 mm allowances on 157 mm and 174 mm give `insufficient_precision`. With ±0.5 mm each, `trial_possible` only means that the interval test could succeed. Never change the allowances to fit a result. Keep the independent gap reading hidden until predictions are frozen.

Use [display_check.review_run](display_check.py) for a paired review. Missing or inconsistent codes give `invalid_run`. A shared instrument or missing bound gives `unverified` for a matched run. Before/after drift greater than twice the respective bound gives `unstable`. All five intervals must be inside ±1% for `within`. A disjoint interval gives `outside`. Overlap gives `uncertain`. None of these outcomes authorize physical sizing. An operator must still check the independent reference, unchanged panel and capture provenance. Leave historical untagged records untouched.

`panel_estimate((width_px, height_px), (width_mm, height_mm), cell_px)` predicts the screen layout at native resolution for troubleshooting. It uses the two axis pitches separately. The dimensions reported by a display driver can be rounded or incorrect. Never supply these predictions as reference measurements.

## Independent rigid target audit

### Horizontal scale check

Use `two_axis_within` for the combined six-slot diagnostic. The legacy `within` count concerns vertical results only. Both top and bottom widths are predicted independently from the 1200 mm vertical pitch. Each prediction must stay within the existing ±20 mm diagnostic band across the full interval from the smaller repeat minus its bound to the larger repeat plus its bound. Otherwise even overlapping focal intervals can return `width_uncertain`. The synthetic Android reader now checks both axes against its generated 200 mm layout. Never enter that nominal width as field evidence.

For a single independent instrument, check usable reach through 2050 mm for the furthest lens distance, including room for any nonzero start mark. The top endpoint alone reaches 1700 mm. Two separately bounded methods can cover these distances. The old 280 mm tabletop comparison cannot establish either error bound. The [cut sheet](../output/pdf/station-cards.pdf) and [layout](../output/pdf/station-guide.pdf) are for the empty rig only. Check the delivered stream before setting up a physical trial.

For a two-axis review supply both the distance survey below and a top-level `widths_mm` map keyed by the same six slots. Each array is the independently measured horizontal centre-to-centre width of a rigid rectangular target before and after the attempt and the documented absolute error on each **width**, in positive integer mm. Use null for missing evidence. The top and bottom must have the same physical width. Keep measurements separate from detection until scoring.

[station_audit.py](station_audit.py) compares the implied horizontal focal intervals from both edges against one another and the vertical interval. A horizontal stretch can leave all six vertical attempts intact. Inspect `width_issue` separately. A supplied but failed width survey returns nonzero. With no widths the legacy height-only status is preserved. Neither the count of checked widths nor interval overlap establishes calibration. The assumption is a straight, front-facing common plane, unchanged optics, square pixels and at most half a pixel of centre quantization. Unknown lens distortion, detection error, crop changes, bias, body depth and movement still require independent checks. No use of these results for store advice.

### Optional distance evidence for the six slots

[Session 55](../PROJECT_MEMORY/work/2026-12-21-504-scale-privacy.md) adds an optional top-level `survey` object to the existing numeric batch. Keep it separate until observations are frozen. Without it the legacy endpoint comparison still runs and reports `survey_issue: no_survey`. Its exit code alone cannot establish distance consistency.

- Supply `independent` and `fixed_optics` as booleans and `distances_mm` as a map with all six plan keys. Each entry is null for missing, or three positive integers [distance before, distance after, uncertainty per reading] in mm. Distances are along the optical axis to the reference plane. Include the offset to the optical centre in the error budget. Never use planned positions as measurements. Set independent false if the endpoint reference comes from the scale under test or distances come from the image. Set fixed_optics false when lens, crop, zoom, focus, corrections or alignment cannot be confirmed.
- A supplied survey requires six usable endpoint comparisons. Each before/after pair must agree within twice its bound. Its expanded interval must fit strictly inside the planned distance ±25 mm, half the separation between slots. Compare the implied focal length in pixels from the 1200 mm scale and both target edges across all six slots. The output `focal_interval_px` is the common interval under this model only. Any conflict blocks the batch and preserves individual failures.
- This is a rejection test assuming a front-facing pinhole camera, nominal reference placement and half a pixel of rounding per endpoint. A common bias, coordinated scaling, false attestations or unmodelled lens and detection errors remain possible. It cannot establish absolute calibration, body depth or fit. The Android [fixture reader](station_device_review.py) uses only generated scenes. Its known distances must never be copied into a field survey.

The [two-position sensitivity study](range_pair.py) assumes fixed orientation and intrinsics. It is a planning control only. The [public span benchmark](span_benchmark.py) and [chart stress test](chart_stress.py) compare measurements offline and have no store authority. See [session 39](../PROJECT_MEMORY/work/2026-12-19-451-span-audit.md) for pinned inputs, reproduction, uncertainty and refusal decisions.

### Small flat-object preflight

The [paper trial](paper_trial.py) is an isolated, optional scale-transfer check on an approved non-person image. It does not replace the six station attempts below. Keep two flat white rectangles side by side on a uniform dark matte surface with a clear gap. Use an intact blank A4 sheet as the larger one, and a smaller plain rectangular slip with straight cut edges. No text, writing, people, shadows, reflections or tape in frame. Keep both at the same depth. Use an overhead rear camera at 1×, with all corners in view and a border. A curled sheet, thick box or an incorrect page format invalidates the setup.

On the local grayscale frame call `paper_trial.predict(gray)` once. Record rejection or freeze both estimates in mm before obtaining independent readings. Do not choose a frame by closeness to the tape. Call `paper_trial.review(estimate, first, second)` with two independently aligned short/long pairs in mm. When using the printed 10 cm start line subtract 100 mm from each end mark first. The numbers must refer to the smaller slip. Report the full result including refusals. For the reference scenario below, assume ±3 mm per span. Drift above 1 mm blocks comparison. Both expanded errors must fit inside ±5 mm for conditional agreement. This exploratory band is half the 10 mm girth budget and has no sizing authority.

The A4 control is nominal 210 × 297 mm. A wrong format, lens distortion or depth offset can bias the prediction even if the rectangularity check passes. Independent tape comparison tests the combined result on that slip only. No file, network, automatic capture or calibration update is performed by the module. Run `python -B -m unittest measurement.test_paper_trial -v` in the measurement environment.

### One horizontal span only

[Mid-width comparison](width_trial.py) is a separate retrospective diagnostic for a larger upper page and smaller lower page on a dark table, upright in the original frame. Freeze `ratio(gray)` before using any ruler values. It fits only the left and right boundaries through the central 30% of each page. A rejected two-axis attempt remains rejected. Assume both papers are flat, side edges are nearly vertical and magnification is equal. Unequal depth, camera tilt and lens distortion can invalidate that assumption.

Use `estimate(frozen_ratio, upper_mm)` with the upper sheet's centre width measured using the ruler. Freeze that number before seeing lower sheet readings. Use `review_width(predicted_mm, first_mm, second_mm)` with two independently aligned tape widths of the lower sheet at mid-height. Enter lengths in mm after removing any start offset. The same ±3 mm reference scenario and ±5 mm diagnostic band as above apply. This comparison measures the combined ruler and photo outcome. It cannot verify either device independently or approve sizing.

### Station protocol

Use [reference_screen](reference_screen.py) for an optional tabletop comparison before any camera work. On a flat table align the tape's printed 100 mm line with the transparent ruler's printed zero. At the ruler's 280 mm mark read the tape line in whole mm, then remove and realign both tools for a second reading. Pass the two unadjusted marks to `screen_ruler`. Values beyond 350–410 mm require checking the units and start point. Only use the steel scenario for a steel Class II tape with mm divisions. More than 1 mm disagreement stops the comparison. A consistent result concerns this interval only.

The planning scenario uses the steel tape inspection example in the [Indian rules, steel tape measures, section 8](https://megweights.gov.in/acts/Legal-Metrology-General-Rules-2011.pdf#page=57). Assume a conforming tape between graduation lines under reference conditions. Double the Class II verification allowance of 0.3 + 0.2 × rounded-up metres in mm. Compare half and one full division of alignment error per end. The actual instrument, conditions and alignment are unverified. A class mark alone cannot justify a physical reference bound. Never use the scenario to fill missing station survey data.

[Station audit](station_audit.py) evaluates floor-relative endpoints and vertical span. Reproduce from the root with generated markers only.

```powershell
$py = '.\measurement\.venv\Scripts\python.exe'
& $py -B -m measurement.station_audit --example | & $py -B -m measurement.station_audit --stdin
& $py -B -m unittest measurement.test_station_audit -v
```

The example uses a pinhole camera, no lens distortion, flat targets and a horizontal optical axis. It renders seven ArUco markers, runs the existing detector, then scores the recovered centres. A future physical comparison would require the following evidence. The owner has paused physical retakes.

1. Use a stable, level, front-facing camera with known lens corrections, a rigid flat target and a vertical scale in the same plane. Check the floor origin, visibility of both ends and placement independently. Marker centres 10, 11, 12 are 300, 900, 1500 mm above the floor. Target centres 20–23 run clockwise from top left. Keep bottom and top pairs level.
2. Plan six slots, short-1 to short-3 and long-1 to long-3. Nominal base/top pairs in mm are [500, 1300] and [200, 1700]. Aim for 1950, 2000 and 2050 mm lens distances for each target. Confirm setup separately. Predictions use only the scale and pixels. Freeze observations before scoring. Use a separate verified instrument to survey both endpoint heights before and after each attempt. Document its error bound. Never supply nominal values as actual measurements.
3. Use the example JSON shape. Both groups require all six keys. Each observations entry maps decimal tag IDs to upright [x,y] pixel centres from [detect](station.py), or null for failed detection. Each references entry has before_mm and after_mm integer pairs, uncertainty_mm per endpoint (1–100), visible and coplanar booleans, or null if no reference. Limit input to 32 KiB UTF-8. No images or personal information. The scorer cannot authenticate provenance, lens correction, distance, repeat independence or placement.
4. Keep missing observations as refusals. Missing references, unknown placement or visibility (use false), endpoint changes over twice the declared bound and wrong span class (outside 700–900 or 1400–1600 mm respectively) cannot pass. A class only selects the planned comparison. Actual measurements determine errors.
5. Signed errors are prediction minus reference midpoint, ordered base, top, span for the left edge then right. The maximum absolute error retains disagreement. Expand the before/after envelope by the endpoint bound and subtract intervals for span. All six error intervals must fit within ±20 mm. If any lies wholly outside the band the attempt is outside. Overlap without a clear result is uncertain. This band tests diagnostic sensitivity only.

Exit 0 means six within-band comparisons, 1 means at least one unresolved or failed comparison, 2 indicates invalid input. A passing example confers no sizing authority. See [session 11 limitations](../PROJECT_MEMORY/work/2026-12-18-306-station-audit.md).

**Frame input and distance checks.** For an approved empty rig only, supply `station_audit.observe_frames(frames)` with six ordered `(slot, frame)` pairs in `station_audit.PLAN` order. Use an upright, unmirrored uint8 grayscale array or explicit `None` per missing frame. Keep resolution, crop, lens, orientation, zoom and focus fixed. The first valid array establishes the shape. Wrong slot order or count invalidates the batch. Preserve the returned observations and failure reasons separately before opening survey records. Merge only the observations and independent references for `review`. Nulls score as refusals. No camera, media paths or reference input in the frame reader.

For each target the projected 1200 mm tape span must decrease by more than two pixels between any two usable views in distance order. At whole-pixel precision four centre rows can contribute half a pixel each to the difference. A smaller positive change or a tie at the two-pixel limit gives `distance_unresolved`. Identical centres and non-decreasing pairs also block both affected positive comparisons. Existing outside results remain visible. This is a minimum separation check only. Larger digital zoom changes can still mimic travel. Verify actual distances independently. The existing A4 target has a 210 mm vertical separation. The two larger spans require separately placed tags on a rigid plane.

Run `& $py -B -m measurement.station_resolution` to reproduce the [synthetic resolution study](../PROJECT_MEMORY/work/2026-12-18-426-station-frames.md). The fixture uses the sheet's 60 mm tape and 48 mm target markers. [Reference planning](reference_screen.py) includes `span_sensitivity` for a bounded ratio calculation only. No orientation, lens or physical calibration is inferred from the simulation.

## Known distance check

The [build 11 target diagnostic](../mobile/android/stationprobe/depthprobe/README.md#tape-comparison-in-build-11) is for an empty, stationary textured plane in even light. Exclude people, reflections, private items and steps in surface depth. Do not use the earlier human or cardboard trial. This compares one processed centre pixel to an independent distance. No model fitting or correction is applied.

1. Preselect a fixed cold start at 150 cm. Mark the rear lens position, square the phone to a flat surface and measure straight out from the lens along its optical axis with a tape. Keep the phone on a support. The outer lens surface only approximates the camera origin. Record setup uncertainty and tape precision independently. If uncertain, use No tape and leave it unscored.
2. In a later approved trial use Check support, select the measured mark, then Start. Keep the phone on its mark. For a separate assisted run only, allow lateral motion during the first five seconds and return to the mark before second five. Keep setup type separate. Allow two more seconds to settle. Invalidate a trial with movement during the final hold, target change, tilt, interruption or uncertain alignment. The app cannot verify these physical conditions.
3. Remeasure before interpreting the result. Enter the actual before and after marks in mm. The CLI requires both marks to match the selected nominal reference. Never round a mismatch into compliance. Keep invalid attempts and reasons in the trial log. If the first comparison warrants replication, test 200 cm separately and repeat after independently repositioning. Do not pool distances, fit an offset from one run or treat frames as independent trials.
4. Pass only FV_DEPTH, FV_CONTROL and FV_TARGET in that order from the same completed dump on standard input to the [offline reviewer](target_review.py). Example for one fixed trial with both readings confirmed at 1500 mm.

```powershell
$lines | & '.\measurement\.venv\Scripts\python.exe' -B -m measurement.target_review --setup fixed --before-mm 1500 --after-mm 1500
```

The comparison uses 40 planned slots of 200 ms in [7, 15) seconds. Keep exact and delayed results separate. A positive advancing processed centre no more than 100 ms behind the frame may contribute. Older, missing, invalid, repeated and ahead timestamps never improve the numerator. Both the 100 ms limit and ±20 mm error band are experimental choices. Timestamp differences do not establish actual sensor age. Report coverage and within-band counts over all 40 slots alongside conditional percentages, signed bias, mean absolute error and worst absolute error. With no usable values, conditional statistics stay unavailable. This is distinct from raw depth, fit, height and customer accuracy. Automatic sizing stays disabled.

## No print check

**Board retakes stopped by the owner.** No new photo is needed. The [human readiness check](../PROJECT_MEMORY/work/2026-12-13-123-human-measurement-readiness.md) found an accepted height error in a simulation. The first pilot remains separate from the rejected repeat. The instructions below document the earlier setup.

**Previous wall repeat.** Use the [owner's 204 cm reference](../PROJECT_MEMORY/work/2026-12-13-118-floor-zero.md). From top to bottom the targets were printed **54, 114, 174 cm** (150, 90, 30 cm above the floor). The owner moved the middle strip. The [first corrected frame](../PROJECT_MEMORY/work/2026-12-13-121-strip-check.md) failed lateral alignment.

The [repeat plan](../PROJECT_MEMORY/work/2026-12-13-119-wall-repeat.md) used a rear 1× lens 74 cm above the floor and 204 cm from the wall. The reported 21.1 × 29.9 cm dimensions were for scoring only.

**Previous pilot.** Of the [two original photos](../PROJECT_MEMORY/work/2026-12-13-117-first-wall-photos.md), the wide shot yielded a manual estimate using printed numbers. The [initial comparison](../PROJECT_MEMORY/work/2026-12-13-120-board-comparison.md) uses whole-centimetre figures from the owner. The closer shot failed geometry. Keep both outside the repeat set. Use printed readings 174, 114, 54 in bottom-to-top order for the new manual trial only.

### Earlier example with a shorter stand

**Example wall trial, tape numbered downwards.** See the [final setup image](G3-final-wall-top-zero.png). The 0 cm end is at the top. The 200 cm graduation is 4 cm above the floor. Follow the written readings. The drawing is approximate. At 200 cm, align the **top** of the last yellow tab with the cut end so the tab extends down beside the bare wall. The centre dot and guide lines are illustrations only. The 142 cm example assumes a measured lens height of 62 cm. Take only front photos for this trial. The side view explains phone placement.

1. Use a blank rectangular sheet or thin notebook cover with clear contrasting edges. Measure the actual width and height in cm before fixing the tape. Keep both readings aside until the estimate is recorded. One tape checks consistency but cannot establish its own absolute accuracy.
2. Put three yellow strips on the wall just left of the measuring tape. Align the top edge of each strip with the printed **80, 140 and 200 cm** marks from top to bottom. At 200 cm place the strip beside the cut end. The top edge is the reference. The 4 cm of bare wall below the tape is outside the reference span.
3. For a centred trial, first measure from the floor to the active rear lens with the phone mounted. Set the flat card centre at the same physical height. On a top-down tape use **height of tape zero above floor minus measured lens height**. For a zero at 204 cm and lens at 62 cm this gives 142 cm, 2 cm below the middle strip. Keep the card beside the tape and clear of the strips.
4. For the pictured example, start 100 cm from wall to rear lens. Use a vertical phone, 1×, straight and level. Measure the actual height from the floor to the active lens once mounted. If any strip or corner is clipped, step back in 10 cm increments and record the final distance. The floor may be cropped. Keep people, reflections and personal documents out.
5. Send one well-lit original for a visibility check. If usable, count it as photo 1 of 3. For photos 2 and 3, reattach the same rectangle at the same nominal position each time. Keep the phone, zoom, lighting and tape fixed. If photo 1 needs a retake, correct the setup and start with the first clear shot. No extra side view or close-up is needed.

The operator [records the seven points manually](../PROJECT_MEMORY/work/2026-12-13-113-top-zero.md) using descending physical heights and the actual tape orientation. Use the three points bottom to top in the geometry helper. Never transfer the old floor origin to this trial. Compare independent readings after prediction. The automated printed trials remain separate.

## First phone trial

The following steps are for the printed trial. Without a printer start with the [manual check](#no-print-check).

[Hinglish visual guide](G3-guide.pdf) · Screen par setup samajhne ke liye. Print sirf [G3-station.pdf](G3-station.pdf) karo. On-screen zoom can stay at 61%. Choose Actual size in the print settings. The three heights refer to the centre of each card above the floor.

1. Print the two pages separately at **100% / Actual size**. Use matte paper. Cut only the three dashed cards on page 1. Tape zero goes at the floor. Put card centres at **30 cm (ID 10), 90 cm (ID 11), 150 cm (ID 12)** on a single vertical line next to the tape. Align the small ticks. All three must face the camera. Their printed spacing has no meaning.
2. Fix page 2 flat to a vertical board. Measure the upper left to upper right and upper left to lower left **square centres** with a ruler. The short ticks help align the ruler. Nominal distances are 14 cm across and 21 cm down. Write down the actual printed distances in cm. We use them only to calculate errors.
3. Mark the standing line. Put the board at the same depth as the tape, where the shopper would stand. Both surfaces should be parallel to the phone. Fix the vivo V60e upright, rear camera, 1×, level, ordinary photo mode. Include all seven markers and the floor. Keep the original upright, unmirrored, full-resolution JPEGs or PNGs. Disable portrait blur, filters and automatic lens changes.
4. Start with **three separate placements in daylight and three under indoor lighting**. Reposition the board on the line between images. Keep the stand, lens and zoom fixed. Put originals in `measurement/private/daylight/` and `measurement/private/indoor/`. These six photos check the procedure. They cannot establish accuracy.
5. For two separate controls, cover the middle tape marker in one photo (`private/covered/`). Move only the board toward the phone by a known distance in another (`private/off-line/`). Record the displacement separately. Never mix these with the on-line measurements. Repeat later for each supported lens.

**Why depth matters.** In a synthetic projection with the tape 3 m away and the board 2.5 m away, a true 14 cm span reads 16.8 cm. All seven codes still decode. This single-view method cannot establish equal depth. A ground mark, supervision and further depth validation matter even with a steady picture. This trial estimates scale on one plane. It does not calibrate lens distortion.

## Scoring from the project root

Use a separate folder and a new output filename per condition. The laptop has the Python environment and folders. Replace the nominal 14 and 21 below with independent ruler readings.

```powershell
$py = '.\measurement\.venv\Scripts\python.exe'
& $py -m measurement scale .\measurement\private\daylight --width-cm 14 --height-cm 21 --lens rear --zoom 1 --lighting daylight --position on-line --out .\measurement\private\daylight-01.csv
& $py -m measurement scale .\measurement\private\indoor --width-cm 14 --height-cm 21 --lens rear --zoom 1 --lighting indoor --position on-line --out .\measurement\private\indoor-01.csv
```

The [scale reader](station.py) divides the vertical pixel separation of the outer tape centres by 120 cm and checks the middle marker independently for spacing. It extrapolates the floor from the 30 cm mark. Markers must be at least 16 pixels per side. The code checks tilt, spacing, relative edge lengths, duplicate IDs and board geometry. It cannot verify that a person attached the cards at the correct centimetres. Tape digits are not read automatically.

Each CSV records sorted attempt numbers, lens, zoom, lighting, position, measured references, estimates, timing and signed and absolute errors. Failed attempts keep their reason with empty estimates. The JSON summary reports counts, rejection fraction, signed mean error, mean and 90th percentile absolute errors, and range across repeats. Signed error is estimate minus reference. Range requires two accepted shots. Counts and rejection rates must accompany metrics.

- `on-line` exits successfully when at least one image was measurable. Check the errors and other rows even then. No size threshold is approved.
- `covered` expects `tape_missing`. `off-line` intentionally returns a nonzero result to flag accepted off-plane measurements or inconclusive rejections. A missing marker cannot prove depth discrimination. Review the control CSV. Use the corresponding folder, position, actual lighting and a fresh CSV path.
- If the markers are missing, check focus, reflections, white margins, ID placement, mirroring and framing. Keep the failed attempts. Correct the setup before retrying.

## Local video replay for engineering

The [replay command](__main__.py) accepts a local upright MP4, MOV or AVI with increasing timestamps. It selects frame times, writes no frame copies and leaves the original file in place. Scale uses OpenCV alone. Replay loads MediaPipe and requires `--public-or-synthetic` before opening the video. This acknowledgement cannot verify the clip's origin. Use only approved public or synthetic clips. Do not use personal recordings.

Google's [MediaPipe Tasks notice](https://developers.google.com/edge/mediapipe/solutions/privacy) describes on-device input processing and metrics sent to Google. [Local observations](../PROJECT_MEMORY/work/2026-12-15-200-sdk-boundary.md) include a failed Clearcut send even when creating and closing a model without supplying frames. Neither the flag nor the model hash disables reporting. No offline guarantee. Keep clips out of shared tools and builds. The examples assume you have a synthetic clip.

```powershell
& $py -m measurement replay --public-or-synthetic .\measurement\private\synthetic.mp4
```

For a later supervised trial remove page 2. Leave all three tape cards visible beside the standing line. One person stands upright, feet on the line, full body in frame, initially facing the phone. Turn in place and hold a side pose. Use unmirrored sensor coordinates. [Capture rules](capture.py) are provisional and deliberately separate from mobile visuals.

| Event | Meaning |
| --- | --- |
| `red_*` | Hold, face forward or correct the named condition. Failed frames or a sampling gap over 350 ms reset the hold. |
| `green_3`, `green_2`, `green_1` | Front view stable for 600 ms, then a three-second countdown. |
| `capture_front`, `turn_side` | Select the first frame time and prompt a turn. No second Start is needed. |
| `green_hold_side`, `capture_side` | A fresh side hold goes green at 600 ms and selects the second frame at one second. |
| `red_pair_*` | Reacquire the front after a person-count error, prolonged loss, changed pair geometry or a 15-second timeout. These checks cannot establish identity. |

### Depth checks in experimental replay

For a fixed, level camera with rectified frames and a level floor, an operator can supply three independent measurements in cm. In order, these are the optical centre height, the axial depth of the tape, and the axial depth of the standing line. Measure perpendicular to the camera plane. The last two numbers are distances from the lens. Do not enter a person's height or the gap between the tape and the person. These example distances only reproduce the geometry of a synthetic case.

```powershell
& $py -m measurement replay --public-or-synthetic .\measurement\private\synthetic.mp4 --survey-cm 74 204 194
```

Both modes still require the automatic tape markers. The manual yellow-strip pilot cannot supply those detections. The [projection](depth.py) assumes the person occupies the selected plane. The software cannot check that assumption from the survey alone.

**Replay output changed on 15 December 2026.** By default both numeric diagnostic fields below are null, including after a successful capture. Every terminal JSON summary has `usable_height_cm` set to null, `manual_height_required` set to true and a `height_unavailable_reason`. A zero exit code indicates completion of the diagnostic capture sequence only. Never import the apparent values as customer measurements.

For controlled regression work only, append the full `--diagnostic-heights` option to either example above. This preserves the ability to reproduce the [biased floor controls](../PROJECT_MEMORY/work/2026-12-15-211-height-runtime.md). It cannot enable sizing, verify depth or replace the public/synthetic acknowledgement. The [stereo study](test_plane_evidence.py) explores a hypothetical second image with bounded disparity error. No second camera is used.

| Mode | Source | Field that may contain the average distance from the projected floor to the visible crown |
| --- | --- | --- |
| `unsurveyed_apparent` | `none` | `apparent_height_cm` uses the tape plane |
| `surveyed_standing_line` | `operator_distances` | `standing_line_apparent_cm` uses the projected standing line |

The other field is null. Incomplete pairs have two null fields. Both `depth_verified` and `sizing_enabled` remain false. A depth failure after front capture invalidates the pair. Reacquire the front. A floor mismatch over 1 cm triggers a retry, over 4 cm triggers the gross floor error, and scale below 2 px/cm is rejected.

At least one visible ankle must be above its visible heel and front foot point. Any visible heel or foot index more than 1 projected cm below the mask triggers `foot_contact`. These provisional checks can still miss a shared error across the silhouette and foot landmarks. See the [counterexample and local results](../PROJECT_MEMORY/work/2026-12-13-127-tools-and-feet.md).

Hair, shoes, clothing, camera angle, distance and pose can bias the result. Processing p50/p95 exclude decoding and model startup. They describe the replay machine only. No circumference, garment fit, sizing or customer recommendation is produced. Compare against supervised independent tape readings and later held-out garment trials. Preserve manual input and uncertainty.

### Optional fixed-camera floor experiment

Use synthetic or public test clips only. This separate experiment expects a genuinely empty first frame with the three tape markers and an unchanged, upright camera. No detected pose alone cannot establish emptiness. The operator must know the scene is empty. A clip starting with an identified person fails. The original replay command remains available.

```powershell
& $py -m measurement replay --public-or-synthetic .\measurement\private\synthetic.mp4 --empty-first-frame
```

The first frame stays in memory during replay. That frame is skipped for pose timing and produces `floor_reference_ready`. The [pixel check](floor_pixels.py) compares a strip of current BGR pixels against this reference at the estimated bottom of the silhouette. An extension that crosses the boundary can veto a capture. The procedure never adds centimetres, estimates actual depth or enables sizing. The time limit is 30 seconds from the first frame, measured in video time. Restart with a new empty initial frame if the reference expires.

| Event | Interpretation |
| --- | --- |
| `red_floor_reference` | Reference expired, marker positions drifted or the image or illumination comparison failed. |
| `red_floor_window` | The body box extends outside the checked columns or the station check failed. A failure after front capture invalidates the pair. |
| `red_floor_uncertain` | Contrast, visible strip or the change near the boundary is ambiguous. |
| `red_floor_shadow_possible` | The visible pattern continues under approximate uniform dimming. Check lighting and retry. This still invalidates a stored front view. |
| `red_floor_texture` | In patterned-floor mode the reference lacks usable contrast beside or below the expected contact area. An unchanged scene can keep failing. |
| `red_floor_extension` | A connected image change reaches more than one projected cm below the estimated bottom. It may be a shadow. |
| `red_pair_depth` | A depth-related failure after the front selection invalidates both views. |

`floor_pixels_checked` reports whether the comparison ran at least once. It cannot certify that the result is correct. A shoe blending into the floor can remain invisible. See the [original controlled tests](../PROJECT_MEMORY/work/2026-12-13-128-floor-and-handoff.md) and [shadow and pattern follow-up](../PROJECT_MEMORY/work/2026-12-13-129-shadows-and-storage.md). Keep the experiment off for regular use pending independent trials.

### Patterned-floor experiment

The [comparison study](floor_study.py) runs without a camera, model download or customer data. It exercises both modes with synthetic tag coordinates, silhouettes and pose landmarks. The original replay defaults remain unchanged.

```powershell
& $py -m measurement.floor_study
& $py -m measurement replay --public-or-synthetic .\measurement\private\synthetic.mp4 --patterned-floor
```

The second command illustrates use with an existing synthetic clip. It includes the empty-first-frame requirement and needs the usual replay assets. The summary marks `patterned_floor` for this mode. Only the intersecting pixel windows move. A candidate translation must agree across all three tape markers and the exposed floor on both sides. Scale, projected floor and pose remain in the current frame. Three collinear markers cannot determine an arbitrary perspective transform.

The check rejects an uninformative floor even when placement is correct. Two checks look for missing texture and unexplained changes below a possibly truncated mask. A failure during the side view discards the stored front. [Evidence and limitations](../PROJECT_MEMORY/work/2026-12-13-130-floor-study.md) include the low-contrast control where every aligned trial failed. Keep sizing and verified depth off. Do not prescribe a surface or infer phone performance from these synthetic results.

### Check the empty station first

For the optional [two-frame experiment](../PROJECT_MEMORY/work/2026-12-13-131-station.md), add `--station-window LEFT RIGHT` to a `--patterned-floor` replay. The first **two sampled frames** must be empty, at least 80 ms apart. Choose the expected standing area before inspecting any shopper. For example, the 720 px wide synthetic test uses `--patterned-floor --station-window 210 513`, columns 210 through 512 on the second frame. These coordinates are specific to the test clip. Keep the tape outside this window and leave space for the side patches.

A `station_blocked` event ends the trial before any shopper checks. A `station_check_passed` event starts the usual checks. With this option, [both views](../PROJECT_MEMORY/work/2026-12-15-199-station-window.md) must keep the entire silhouette box inside the fixed columns before alignment. The first reference keeps its original expiry. No sizing or verified depth. Without this option, replay retains the prior behaviour.

## Raw depth review

For [Depth Probe counter formats v3, v4, v6 and v7](../mobile/android/stationprobe/depthprobe/README.md#reading-the-debug-counters), use [depth_counters.py](depth_counters.py). Build 5 reused v4. Version 4 adds reasons for rejected pairs and invalid centres. Version 6 separately counts advancing depth timestamps ahead of the camera frame. Version 7 adds [distributed coverage](../mobile/android/stationprobe/depthprobe/README.md#distributed-coverage). Verify the decoder locally with `& '.\measurement\.venv\Scripts\python.exe' -B -m unittest measurement.test_depth_counters`. This check cannot score physical distances.

Each window reports `tracked_frames` and one `observation` based on that window alone. Check the counts as well. A single aligned centre can coexist with many unusable frames.

| Observation | Evidence |
| --- | --- |
| `no_frames` | No counted camera frames |
| `waiting_for_tracking` | Every counted frame was waiting. The probe never sampled depth in this window |
| `no_new_depth` | Tracking occurred with only missing or repeated depth |
| `ahead_only` | Every advancing depth timestamp was ahead of its camera frame. No update entered the pairing checks |
| `no_paired_update` | Advancing depth existed but none paired with confidence |
| `no_valid_patch_pixels` | No qualifying pixel found where checked. Coverage outside the checked area is unknown |
| `outside_grid` | All nine sampled patches were empty and a wider search found a qualifying pixel on at least one pair |
| `outside_centre_patch` | An outer patch had a qualifying pixel while the central patch was empty |
| `neighbours_only` | At least one neighbouring pixel qualified, with no qualifying centre |
| `delayed_centre_only` | Only delayed pairs had a qualifying centre |
| `aligned_centre` | At least one aligned pair had a qualifying centre. Accuracy remains untested |

In v7 inspect `exact.grid` and `delayed.grid` separately. Only `confirmed_empty` counts whole planes searched with no co-located positive depth and confidence. The search budget is shared by both timing groups. A zero search count gives no whole-plane evidence. A valid outer pixel cannot substitute for a missing centre.

Run `& '.\measurement\.venv\Scripts\python.exe' -B -m unittest measurement.test_raw_depth_review` from the root. The [offline reviewer](raw_depth_review.py) takes one timestamped, paired pixel per frame and an independently surveyed axial reference in millimetres. Start a new review after movement, tracking interruption or a reference change. It reports missing, repeated and unmatched samples separately. Zero usable observations yield null errors. No camera or ARCore integration is involved. See [Vivo metadata and the repeated-frame example](../PROJECT_MEMORY/work/2026-12-16-250-vivo-depth.md).

## Fixed camera sensitivity study

Run `& '.\measurement\.venv\Scripts\python.exe' -B -m measurement.fixed_study` from the root. [Study](fixed_study.py) uses generated ArUco references and projected endpoints of a rigid segment. [Geometry](fixed_station.py) assumes a rectified camera and a known floor. No image files, user inputs or live camera. See [results and failure controls](../PROJECT_MEMORY/work/2026-12-17-295-fixed-station.md).

Read `within` against all planned cases. `kept` means the hypothetical interval policy admitted a candidate. Inspect `wrong_kept` and coverage together. The deliberately false depth bound and the same wrong endpoint in both views can pass the policy. The allowances are unverified simulation inputs. `usable_height_cm` stays null and `sizing_enabled` stays false. A successful command means the experiment ran. Run `& '.\measurement\.venv\Scripts\python.exe' -B -m unittest measurement.test_fixed_station` to verify the controls.

## Public stereo feasibility check

Run from the project root with the pinned local Python environment.

```powershell
& '.\measurement\.venv\Scripts\python.exe' -B -m unittest measurement.test_stereo_study -v
& '.\measurement\.venv\Scripts\python.exe' -B -m measurement.stereo_study
```

The [study](stereo_study.py) accepts no photo paths. It uses the three named rectified pairs from D. Scharstein et al., [High-Resolution Stereo Datasets with Subpixel-Accurate Ground Truth](https://www.cs.middlebury.edu/~schar/papers/datasets-gcpr2014.pdf), GCPR 2014. For a new local setup, fetch only the files listed in [the hash manifest](middlebury.sha256) from the corresponding [Middlebury 2014 directories](https://vision.middlebury.edu/stereo/data/scenes2014/). Preserve their relative paths within the ignored `measurement/models/fv302/` folder. No automated download, training, publication of media or inclusion in the app. Missing or altered bytes fail the study. The synthetic unit tests need no dataset.

Each point compares depth in mm. Each pair compares vertical separation in camera coordinates. A span can cross objects. Independent structured-light disparities supply the evaluation data, while both paths share camera parameters. A 3% baseline perturbation tests failure under the wrong physical scale. Only the two perfect pairs represent distinct scenes. Keep the imperfect repeat separate. Read coverage, missing references, rejected readings and accepted errors together. See [results and decision](../PROJECT_MEMORY/work/2026-12-17-302-scale-benchmark.md). No output is an approved body dimension.

## Synthetic plane comparison

From the project root run `& '.\measurement\.venv\Scripts\python.exe' -B -m measurement.plane_study`. The JSON compares single-view spans and simultaneous rectified stereo disparities on generated markers only. A zero baseline denotes a single view. An interval crossing the projected floor tolerance is uncertain. The one-pixel difference bound applies to this renderer. Read failures, missed bounds or incorrect definitive classifications cause a nonzero exit.

A consistent marker cannot verify where a person stood. Keep manual height and disable automatic sizing. See [results and counterexamples](../PROJECT_MEMORY/work/2026-12-15-248-plane-study.md).

## Offset regression and reference scoring

Run `& $py -m measurement.test_offset_matrix` from the project root for the [17 synthetic offset cases](test_offset_matrix.py). Standard output contains JSON. The test runner reports to standard error. The pose stage is simulated. Review every case including uncredited errors and abstentions. The 5 cm correlated-error control can still report 172.5 cm for a simulated 170 cm figure even with a patterned floor when the visible pixels do not reveal the foot extension. Do not use the summary maximum over credited rows as an accuracy claim.

See the [comparison protocol](HEIGHT_TRIAL.md) and [Windows results](../PROJECT_MEMORY/work/2026-12-15-203-depth-camera.md). The separate [Android station probe](../mobile/android/stationprobe/README.md) diagnoses frame flow only. It has no path to supply a height or start a fitting.

## Reproduce the checks

Windows, Python 3.10.11. On a fresh checkout create the environment with `python -m venv .\measurement\.venv`, set `$py` as above and run `& $py -m pip install -r .\measurement\requirements-test.txt`. The [test dependencies](requirements-test.txt) include the [replay dependencies](requirements.txt) and Hypothesis for [generated tests](test_properties.py). Place these two assets in `measurement/models/` and verify with `Get-FileHash`. They already exist on this laptop.

| File | SHA-256 |
| --- | --- |
| [pose_landmarker_lite.task](https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_lite/float16/1/pose_landmarker_lite.task) | `59929e1d1ee95287735ddd833b19cf4ac46d29bc7afddbbf6753c459690d574a` |
| [pose.jpg](https://storage.googleapis.com/mediapipe-assets/pose.jpg) | `c8a830ed683c0276d713dd5aeda28f415f10cd6291972084a40d0d8b934ed62b` |

```powershell
& $py -m pip check
$env:HYPOTHESIS_STORAGE_DIRECTORY = "$PWD\measurement\.venv\hypothesis"
& $py -m unittest discover -s measurement -v
$files = (Get-ChildItem -Path .\measurement -File -Filter '*.py').FullName
& '.\backend\.deps\bin\ruff.exe' check --no-cache $files
```

With `FV_RUN_MEDIAPIPE_TESTS` unset, the two real SDK tests are skipped. The default empty-scene replay uses a stand-in for pose inference. For an explicit integration run with the verified public image and generated empty video, use a fresh PowerShell session with `$py` as above. This can trigger metrics submissions. Confirm both integration tests ran and there were no skips.

```powershell
$previous = $env:FV_RUN_MEDIAPIPE_TESTS
try {
    $env:FV_RUN_MEDIAPIPE_TESTS = '1'
    & $py -m unittest discover -s measurement -v
} finally {
    $env:FV_RUN_MEDIAPIPE_TESTS = $previous
}
```

To regenerate the PDF after changing the [generator](make_sheet.py), run `& $py -m measurement.make_sheet`. The print test uses Poppler's `pdftoppm` on PATH. Check for skips if Poppler or the optional public sample is unavailable. See [the test record](../PROJECT_MEMORY/work/2026-12-13-105-camera.md) for evidence and limitations.

## Linked pose reference check on Windows

The [linked path](pose_link.py) uses the two model files inside the verified Lite archive directly. It detects the person, rotates and crops the input for the landmark network, refines XY positions and maps them back to the source frame. It is an experiment isolated from store capture, height and garment selection.

The [comparison](pose_compare.py) uses only the approved pose.jpg above and a generated black frame. No input path is accepted. It loads the MediaPipe reference only with the explicit command below. MediaPipe may send usage and performance metrics to Google. Keep personal input out of this experiment. Ordinary tests do not require the extra LiteRT runtime.

Use the existing Windows x64 CPython 3.10 environment from the preceding section. The additional dependencies live only in `tmp/fv214/site` for the [recorded check](../PROJECT_MEMORY/work/2026-12-15-214-linked-pose.md). On a fresh machine install ai-edge-litert 2.3.0, backports.strenum 1.3.1, colorama 0.4.6, ml_dtypes 0.7.0, protobuf 7.37.0 and tqdm 4.70.1 in an isolated environment alongside the pinned measurement dependencies. Verify the wheel digest in the work note and run pip check.

From the project root in a fresh PowerShell session with that local overlay available, run

```powershell
$py = '.\measurement\.venv\Scripts\python.exe'
$env:PYTHONPATH = (Resolve-Path 'tmp/fv214/site').Path
& $py -m pip check
& $py -m measurement.pose_compare --public-or-synthetic
```

Check for a zero exit code and five passing cases. Errors compare corresponding XY points in pixels with the reference. The four rotations all use the same source scene. They exercise orientation handling and coordinate mapping. They cannot establish population error, camera reliability, depth or physical dimensions. Timings cover each linked call after interpreter setup and warmup. Avoid extrapolating these Windows timings to Android.

## Empty-wall study on Windows

Use the same isolated overlay and JDK 21 on PATH. Run from the project root. Recompile the [test worker](../mobile/android/stationprobe/linkprobe/src/test/java/ai/fashionvision/inferenceprobe/WallInput.java) after any changes to the camera packer or pose pipeline. This worker exchanges synthetic and pinned public data over local pipes. The study does not accept media paths.

```powershell
$py = '.\measurement\.venv\Scripts\python.exe'
$env:PYTHONPATH = (Resolve-Path 'tmp/fv214/site').Path
$pkg = 'java/ai/fashionvision/inferenceprobe'
$probe = 'mobile/android/stationprobe/linkprobe/src'
$core = 'mobile/android/inferenceprobe/app/src/main'
javac --release 17 -encoding UTF-8 -d tmp/fv228/classes "$core/$pkg/PosePipeline.java" "$probe/main/$pkg/FrameRgb.java" "$probe/test/$pkg/WallInput.java"
if ($LASTEXITCODE -ne 0) { throw 'Java compilation failed' }
& $py -B -m measurement.wall_study --public-or-synthetic
```

The [study](wall_study.py) compares the first-stage detector after two preprocessing paths. Expect 108 evaluations including 96 generated negatives. Inspect `findings` even on exit 0. A synthetic wall crossing 0.5 is a result to review. The checks separately flag invalid inputs, missing controls, threshold disagreement or an absolute peak score gap over 0.05. This last tolerance is a diagnostic choice. It does not alter the live threshold. Both paths use the same Windows CPU model. The Java timing includes JVM startup and pipe transfer, so it is unsuitable for phone latency estimates. See [evidence and limitations](../PROJECT_MEMORY/work/2026-12-15-228-wall-study.md).

After the primary study, use the same environment and compiled worker for the separate [exploratory sweep](wall_sweep.py).

    & $py -B -m measurement.wall_sweep --public-or-synthetic

This screens 512 synthetic patterns on the Python path. It replays the top five and additional threshold crossings up to a total of 16 candidates, with and without shadows, on both paths. Check `candidates.truncated`, `findings`, and `gate_failures` before interpreting results. Do not pool these selected cases with the original matrix. See the [repeat verification](../PROJECT_MEMORY/work/2026-12-15-229-wall-recheck.md).
