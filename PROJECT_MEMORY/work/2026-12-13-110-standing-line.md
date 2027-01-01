# 13 December 2026 · 110 · Fixed position and the proposed 110 cm lane

The owner proposes a fixed camera, a shopper 110 cm away, a wall 10–15 cm farther away and a vertical tape reaching 190 cm. [Existing plan](../../PLANS.md#3-measurement-and-virtual-try-on) already specifies a fixed phone and a marked floor line shared by shopper and tape stand. The [architecture](../../ARCHITECTURE.md#5-measurement-colour-and-recommendation-decisions) calls for calibration per lens and zoom. There is no selected 110 cm distance, automatic distance verification or wall-depth correction in [the scale reader](../../measurement/station.py). Keep the [current guide](../../measurement/G3-no-print-setup.png) for the flat cardboard check. There is no change in owner actions or need for a replacement image.

## What was checked

- [vivo India](https://www.vivo.com/in/products/param/v60e) lists the main rear lens at 84° FOV. It does not identify this as the vertical angle of a portrait 1× photo or the app preview. Use the actual output framing to decide. A mode, crop or lens change requires rechecking it.
- With a level lens 90 cm high and a centred optical axis, including the full 0–190 cm interval at the shopper plane requires a vertical angle of at least twice atan(100 / distance). The 100 cm is the greater of the distances from the optical axis to the top and bottom. If allowing 10 cm extra above and below, use 110 cm instead. At 110 cm this requires 84.55° bare or 90.00° with margin. At 200 cm it requires 53.13° or 57.62°. The margin is an illustrative trial choice. The marked 190 cm on a more distant wall may appear even if a nearer shopper would be clipped.
- Using the [OpenCV projection model](https://docs.opencv.org/4.x/d9/d0c/group__calib3d.html), using the scale at distance D + g on a flat object at D multiplies its apparent length by (D + g) / D. Both distances are perpendicular depths measured from the lens. A gap measured from a person's back does not determine the depth of the chest, front silhouette or ankle line.
- Checked the [registered comparison project](https://github.com/seamstars/ss-sizer-api-exp2/blob/main/README.md) for its A4 scale reference and supplied user height. Kept the independent scale experiment. No outside sizing accuracy, deployment model or new repository adopted.

## Local simulation

The [current geometry](../../measurement/station.py) and [pose guard](../../measurement/capture.py) were exercised with a 40 cm flat width and a separate [synthetic frontal pose](../../measurement/test_capture.py). The pose has a 170 cm silhouette at 2 px/cm, lens height 90 cm, principal row 200 and a 110 cm target depth. Only the projected tape position changed. The synthetic camera here isolates depth effects and does not reproduce the phone lens.

| Tape depth | Estimated width | Width bias | Apparent foot mismatch in tape cm | Pose result |
| --- | --- | --- | --- | --- |
| 110 cm | 40.00 cm | 0% | 0.00 | 170 cm on this ideal fixture |
| 120 cm | 43.64 cm | +9.09% | 8.18 | Retry, floor |
| 125 cm | 45.45 cm | +13.64% | 12.27 | Retry, floor |

The existing floor tolerance is a provisional 4 cm in projected coordinates. These are flat-object biases, not predicted human height or circumference errors. The 26 existing measurement tests also passed. No handset or person was measured. No app logic changed. No paid review or account action.

## Recommendation

For the eventual station, place the tape on a narrow side stand at the standing line. Allow the wall behind the shopper and leave room to turn. Use a floor mark for the turning position and keep the phone fixed. A wall-only installation would need separately validated mapping to that line and a way to check actual depth. Do not infer human size just from a floor mark. Check the full 190 cm reference and margins in the actual capture mode before locking the final distance. Record real results separately per lens.

## TUMHARA KAAM

Continue with the [same flat card setup](../../measurement/README.md#no-print-check). Start about 2 m from the wall, upright rear 1× lens about 90 cm high. Send one original front photo first and keep the actual dimensions private until prediction. No extra people, side photos or new printing. Codex checks the seven points and then compares repeated estimates.
