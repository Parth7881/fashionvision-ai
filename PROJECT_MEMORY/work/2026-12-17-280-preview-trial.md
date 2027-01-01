# 280 · Vivo live preview trial · 17 December 2026

The owner saw the live image and aiming ring during the 15 s run and confirmed that both disappeared on completion. [Build 8](2026-12-17-278-preview.md) submitted 143 images to the preview UI. This count does not measure display refresh or calibration accuracy. Android reported 14.910 seconds of camera access and all four devices closed afterwards. No camera image collected for this review. Physical interruption by Stop and Home was not tested on this build.

## Aggregate verification

The [local checker](../../measurement/depth_counters.py) accepted the v7 format retained by build 8. All windows returned no_valid_patch_pixels. Sizing stayed disabled.

| Window | Frames | Waiting | Tracked | Ahead | Repeated | Late | Exact invalid | Fresh |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| First 5 s | 128 | 9 | 119 | 12 | 0 | 105 | 2 | 0 |
| Remaining | 299 | 0 | 299 | 0 | 285 | 14 | 0 | 0 |
| Total | 427 | 9 | 418 | 12 | 285 | 119 | 2 | 0 |

Independent count 9 + 12 + 285 + 119 + 2 = 427. Three late observations lacked a usable time match. The 116 delayed and two exact grids covered 26,550 sampled positions. None showed a positive pair. One exact and four delayed full searches also found none. The [v7 still trial](2026-12-17-277-v7-still.md) had 395 grids. A single uncontrolled comparison cannot attribute repeated timestamps to preview work. No measured distance, fit or hardware diagnosis.

## Handoff

Workstream 2 active, seven open. Debug trial only. Next, review ARCore raw acquisition against the reference implementation and design a matched control for depth availability and preview overhead. Budget one local investigation and one conditional device comparison. Remaining validation depends on the findings. Codex only, GPT-6 High recommended.

## TUMHARA KAAM

No more camera runs now. USB can be disconnected. No human testing.
