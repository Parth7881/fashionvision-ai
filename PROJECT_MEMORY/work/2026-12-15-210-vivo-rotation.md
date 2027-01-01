# 210 · Vivo empty-scene results · 15 December 2026

Part 2 is active. Seven of eight delivery streams remain, including Part 2. This is the device portion of the second combined work block. No production deployment. Only the separate debug diagnostic was installed. No Claude call or coding required for these checks.

## Live trial on Vivo V2513 · Android 16

| Scenario | Expected | Observed |
| --- | --- | --- |
| [Deny camera](2026-12-15-207-vivo-denial.md) | No preview | Owner confirmed. Android showed denied access. |
| [Run after manual recovery](2026-12-15-208-vivo-frames.md) | Advancing frames, positive rate | 2,688 frames at 30.0 fps. Probe showed 0 dropped, 0 gaps, 41% light, 6% change and 0 s steady. |
| [Stop, restart and Home](2026-12-15-209-vivo-restart.md) | Clear preview and counters. Reopen with camera closed. | Owner confirmed all three. Android recorded disconnect. |
| Cover lens, uncover and rotate | Lower indicated light while frames continue. Rotation ends the preview. | Owner confirmed the light drop and continuing frames, then preview closure on rotation. Android showed landscape and completed camera access at the final check. |

All four scenarios passed for this device. The hidden-foot [depth issue and calculation](2026-12-15-206-vivo-camera.md#why-the-two-simulated-outliers-matter) remain open. The camera has no height or sizing authority. No human capture or inference took place. No assumption that the permission was revoked by stopping.

## Local verification and next work

The routine Windows measurement run completed 116 tests in 30.743 seconds, 114 passed and two explicit MediaPipe integrations skipped. The [prior opt-in run](2026-12-15-204-camera-verification.md) remains separate. The repository register passed offline checks. This work did not change source or the store app.

Next investigate independent foot-plane evidence and refusal when evidence is missing. Validate the exact Android inference runtime and its data handling before collecting personal input. Separate phone cases still include camera contention, a fresh direct permission grant and the automatic timeout. Human reference comparisons, provider evaluation, size and garment validation, and integration are pending. Allow another focused engineering block before reassessing the schedule against device and reference evidence. Keep manual measurements available.

## TUMHARA KAAM

Disconnect the Vivo. No further camera input or photos needed now.
