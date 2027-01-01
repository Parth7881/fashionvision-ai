# Part 2 · Session 61 · Vivo screen result

21 December 2026 · Request 524. One session including requests [519](2026-12-21-519-scale-start.md), [520](2026-12-21-520-screen-setup.md), [521](2026-12-21-521-screen-timing.md), [522](2026-12-21-522-mode.md) and [523](2026-12-21-523-result-first.md). [Landscape board](../SESSION_BOARD.html) and [preview](../s61-board-1366.png).

## Live result

Vivo v5, default Object. Foreground status read once after the package camera operation stopped, filtered to this app. “Object · no reading” and “No stable measurement. Show three pink marks on the left”. Timeout to CLOSED 174 ms. Android access 28.496 s. 0/1 v5 usable readings. Neither earlier v4 event had a recoverable distance. No comparable live length out of three events, v4 modes unconfirmed. No live error percentage. No photo, camera frame, recording, shirt size input, participant measurement or deployment. This signal identifies the last failed condition, not the cause across all frames.

## Controlled comparison

Reused the [original display](../s61-screen.html), [registered sources](2026-12-21-520-screen-setup.md) and compiled [FieldTrial](../../mobile/android/stationprobe/linkprobe/src/main/java/ai/fashionvision/inferenceprobe/FieldTrial.java) without changing thresholds. The [new screen-only target](../s61-contrast.html) uses solid saturated patches on neutral grey, wider column separation and 48-unit squares. It keeps the 1000, 280 and 916 virtual gaps. Never use this as a printed physical standard. Reject adjusting an answer or relaxing the left-third gate to match a known target.

Offline Chrome at 1920 × 1080. For both layouts, map the screen centre to (480 + shift, 640) in a 960 × 1280 canvas with isotropic scale s using OpenCV linear affine resampling and 44 grey padding. Gaussian blur 5 × 5 sigma 1, multiply channels by gain, round and replay identical RGB twice 600 ms apart. The pass criterion is an output within 1% of 916. All values below are simulations. Preexisting replay of the exact original JPEG gave 916.2 (+0.022%).

| s | Shift px | Gain | Original | Revised |
| --- | ---: | ---: | --- | --- |
| .70 | 0 | 1 | 915.0 | 915.0 |
| .70 | 0 | .60 | pink missing | 916.7 |
| .70 | 55 | 1 | shape rejected | 915.0 |
| .70 | 110 | 1 | pink missing | 915.0 |
| .60 | 100 | .60 | pink missing | 913.6 |
| .80 | -60 | 1 | 915.9 | 915.7 |
| .48 | 0 | 1 | pink missing | scale too small |
| .80 | 0 | .43 | pink missing | pink missing |

Coverage 2/8 → 6/8 on these hand-selected perturbations. Low signal and framing can each reproduce the message. No way to attribute the real miss uniquely. Do not infer general reliability or absolute camera accuracy. No live retest of the revised display. Local 512/512 measurement and 58/58 JVM tests, lint 0 errors and 10 warnings. Landscape board navigation 63/63, 10 landscape sizes with no overflow, two portrait sizes scroll vertically. No additional repository, external image processing or paid inference. GPT-6 direct work, High recommended for independent geometry.

## Next

64 recorded across Parts 1 and 2. One of eight parts closed. Two conditional groups remain for Part 2. 62 physical reference audit first (0/6 verified), then consented body comparison only if approved and equipped. 63 exact-chart recommendation locked before an independent try-on. Further corrections depend on results. Keep the store pilot manual. Release belongs to Part 8.

## TUMHARA KAAM

No retake or purchase. Keep the camera off. A verified separate long reference and surveyed rig are still unavailable. The wall tape and shorter ruler alone cannot complete that comparison.
