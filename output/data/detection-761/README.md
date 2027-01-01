# Fashion Vision AI · Offline detection audit · 27 December 2026

**23 videos · 23,833 decoded frames · 0 physical results.** A detector response, a standing candidate, an accepted view and a measured fit are separate events.

| Inputs | Frames | Raw poses | Standing candidates | Filtered out | Uncertain | No pose |
|---|---:|---:|---:|---:|---:|---:|
| [19 public clips](all-videos.csv) | 9,390 | 8,224 | 5,813 | 2,411 | 103 | 1,063 |
| [4 supplied videos](tutorials.csv) | 14,443 | 11,417 | 4,779 | 6,638 | 1,236 | 1,790 |
| Total | 23,833 | 19,641 | 10,592 | 9,049 | 1,339 | 2,853 |

## What changed

The pinned detector still emits 45 raw pose results in 205 desk-only frames. The [old indices](../vision-test-760/desk-check.json) and [current indices](pose.json) match. The fitting candidate stage now accepts 0 of 205, down from 45 of 205 (21.95%). Independent [Android code replay](android-desk.json) agrees. One clip does not establish an overall error rate. Prior false size outputs were never demonstrated. Neither the network weights nor global model threshold changed.

The two reference images pass the candidate check but fail the stricter capture posture. The seated clip had 17 preliminary hits, all 17 rejected by the [front body axis](android-axis.json). Eight frames in the crowd clip also produce a preliminary candidate. A single detected skeleton is insufficient evidence of a single live customer. Screen images and avatars can trigger this model.

## Supplied videos

[Per-second diagnostic counts](timeline.csv) use the source timeline in seconds. Windows below are visual review points. No audio or on-screen measurement was used as ground truth.

| Clip | Useful visual check | Standing candidates | Limit |
|---|---|---:|---|
| How to Take Body Measurements, male model | 00:07 front and 00:12 profile, 00:22–00:42 measurement placement | 1,084 / 1,430 | Edited demonstration, no station scale |
| Mobile Tailor walkthrough | 00:30–00:35 on-screen views, 03:10 dashboard transition | 763 / 8,031 | Interface content can look like a person |
| TrueToForm scan tutorial | 00:14–00:29 framing guides, 00:33–00:45 turn and rear view | 827 / 1,414 | Mixed instructional overlays and people |
| Video Based Reconstruction of 3D People Models, CVPR 2018 | 00:15 rotation, 00:34 outside, 00:45 dark shirt, 00:57 render, 01:19 multiple figures | 2,105 / 3,568 | Rendered bodies are useful stress inputs, no verified physical dimensions |

## Which stages ran

1. Desktop reference-first measurement returned tape_missing on all frames. Pose and segmentation were also evaluated separately, with no synthetic references added to the videos. The four long inputs used 600-frame batches with stateless inference. All frame IDs, increasing timestamps and a continuous session replay of the rejection events were checked.
2. [Android measurement logic on the JVM](android-reference.csv) rejected 22,916 frames at the portrait or minimum-dimension check and 917 at the pink-marker check. No frame reached the measured-pair stage. Portrait framing in measurement mode requires at least 300 px in width and 500 px in height. No reference was invented.
3. The separate Android outline-only FRONT → SIDE path accepts portrait widths of at least 300 px. On the JVM all 2,331 eligible frames stayed at FRONT 0/2. [Hum-12](hum-12-outline.json) and [Hum-4](hum-4-outline.json) were cropped. The [TrueToForm clip](scan-outline.json) most often triggered guidance to move closer (472 frames) or stand upright with head and feet visible (343). The local runner restarted after each 60-second window. No confirmed front or completed pair.
4. Synthetic fixtures exercised the positive flow through the actual Java preprocessing with local LiteRT, automatic front and side sections, Dart, FastAPI and disposable PostgreSQL. These fixtures separately test both recommendations and refusals. They cannot validate size accuracy for a person.

Per-video median desktop wall time was 50.71–187.44 ms per frame across parallel workers, including reference search plus the diagnostic pose path, excluding decode. These are laptop measurements. No phone inference benchmark, live trial, media upload, production change to stock or release occurred.

## Use and limits

All results are local evaluation only. Keep supplied videos and working frames private. Do not redistribute them, train on them or use sample sizes as shop evidence. To evaluate physical accuracy later, use one consented, uninterrupted stationary view with a known scale, synchronized depth at the subject, stable front and side poses, matched independent measurements and a compatible chart. Internet footage cannot establish those quantities for this station.
