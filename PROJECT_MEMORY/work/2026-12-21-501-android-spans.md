# Part 2 · Session 54 · Android spans and offline girth

21 December 2026 · Count once for the owner's combined original 54 and 56. [Grouping](2026-12-21-500-session-grouping.md), [landscape board](../SESSION_BOARD.html) and [snapshot](../s54-board-1366.png). Engineering session done. Physical circumference remains unresolved. No production or participant authorization.

## Prior evidence and choice

Checked [register](../REPOSITORIES.md), [milestone reminders](../MILESTONES.md), [tool guidance](../TOOL_CHOICES.md), [measurement setup](../../measurement/README.md), [existing torso diagnostic](2026-12-21-482-torso.md), [earlier level failures](2026-12-19-455-surface-cues.md) and [prior device work](2026-12-21-496-android-outline.md). Same G3 task, no new repository. Direct public GitHub sources were available. The [MediaPipe pose result](https://github.com/google-ai-edge/mediapipe/blob/master/mediapipe/tasks/java/com/google/mediapipe/tasks/vision/poselandmarker/PoseLandmarkerResult.java) separates optional segmentation from points. Reuse both with pixel-edge checks. [OpenCV geometry](https://github.com/opencv/opencv/blob/4.x/modules/imgproc/src/geometry.cpp) informed the distinction between 2D geometry and a body section. [Bodygram site definitions](https://developers.bodygram.com/measurements/definitions/) distinguish waist from navel and require anatomical evidence. [Mobile Tailor](https://3dlook.ai/mobile-tailor/) and a [two-view study](https://www.mdpi.com/2073-8994/16/1/49) informed the comparison, without adopting vendor performance. No personal data in prompts or training. No paid inference.

Independent pre-implementation checks used the original raster generator, the previous 8/12 ellipse misses, flat-side ambiguity and equal-span contours. Independent maxima and a size-specific correction were rejected. Keep the existing ±10 mm total physical target including reference uncertainty separate from the synthetic tests.

## Implementation and evidence

[Android geometry](../../mobile/android/inferenceprobe/app/src/main/java/ai/fashionvision/inferenceprobe/Torso.java) uses shoulder and hip bands, arm and orientation checks, three mask thresholds and nearby RGB edges. It requires a shared extremum, matched pair ID and compatible posture. The pair ID comes from the fixture schedule and cannot validate real identity. The synthetic plane uses a known 800 px square, floor row 760 and four-pixel sampling pitch. The upper and lower bands are test regions. A waist minimum cannot identify a person's waist automatically. [Device runner](../../mobile/android/inferenceprobe/app/src/main/java/ai/fashionvision/inferenceprobe/OutlineReplay.java) compares truth after prediction. [Java tests](../../mobile/android/inferenceprobe/app/src/test/java/ai/fashionvision/inferenceprobe/TorsoTest.java) also cover clipped, wrong, mixed, low-contrast and ambiguous inputs. [Desktop bench](../../measurement/torso_bench.py) and [tests](../../measurement/test_torso_bench.py) preserve the separate outcomes and refusals.

| Upright pair and region | Row | Front px | Side px | Ellipse px | Conditional convex range px |
|---|---:|---:|---:|---:|---:|
| First upper | 280 | 152 | 104 | 405.666 | 368.348–512 |
| Second upper | 284 | 144 | 96 | 380.771 | 346.133–480 |
| Second waist | 356 | 116 | 68 | 293.965 | 268.924–368 |

Vivo and Windows agreed with raster geometry on all three expected spans. The first straight-sided waist was correctly refused. Two development pairs only, selected from the desktop study. The full Windows series contained seven pairs, four with usable upper sections, three with a unique waist. Three side views failed orientation. Face offsets relative to the ears were about 2.27–2.50% of silhouette height, short of the strict 2.5% gate. No threshold relaxed.

At the fixed virtual scale, five different contours per section (ellipse, stadium, rounded rectangle, diamond, rectangle) share both widths. Only 3/15 ellipse guesses were within 10 virtual mm (20%). All 15 simulated ideal 12-axis convex envelopes were narrow enough for a 10-unit midpoint budget. Allowing ±1 virtual mm width error, ±0.5% scale and ±0.5° direction error left 0/15 sufficiently narrow at either 12 or 24 axes. This checks conservative uncertainty bounds, not observed misses on a person. Additional angles were simulated, never captured. Keep automatic girth and size off. Next physical checks must measure the error budget rather than assume it.

## Verification boundaries

- Local measurement suite 505/505 in 55.213 s with real model switches. Android Inference Probe 78/78 including seven new JVM tests. Total 583/583 executed, 100%. Targeted Python Ruff clean. Build and lint succeeded with five warnings on SDK levels, ABI, backup rules and icon.
- Additional Flutter analysis and tests failed at SDK Git access. Loopback setup could not start its isolated PostgreSQL cluster. Automatic approval review for the combined elevated rerun failed because workspace credits were exhausted. These checks are excluded, not counted as passes. No Flutter, API or database code changed.
- Verified the existing Vivo test package, same signing certificate, zero permissions, only pinned assets and ARM64 debug libraries. Updated the isolated probe only. The installed SHA-256 matched EB310E9B6E3CF51A177DF79D29AF379D85D94C3019C87A7B63D510A6AD696456. Overall code -1, linked and wall checks passed, 48 wall crops. 20/20 outline comparisons across five bundled frames at four rotations, minimum IoU 99.863%. Median 240.696 ms and max 255.870 ms for outline only. Span comparison used upright synthetic views only. No real camera, network permission, human, stock or release test. The updated probe remains installed.
- [Landscape guide](../../tools/design/IMPECCABLE.md) used for report continuity. Offline Chrome checks opened 57/57 entries. Ten landscape sizes fit without page scrolling. Numbered delivery count 57 across Part 1 and Part 2. Codex direct work. GPT-6 High recommended for independent scale review.

## TUMHARA KAAM

USB can be disconnected. No personal photo, measurement, purchase or new recording now. Session 55 is physical scale and depth. Codex will first check whether available evidence can support two known lengths at three distances. 56 combines camera and privacy. 57 combines body validation and store fit if eligible, with 58 possible as a separate trial. Three to four sessions to first review, not a guaranteed pilot completion. All [five evidence areas](2026-12-18-425-part2-open.md) remain open.
