# 13 December 2026 · 117 · First wall photos

The owner supplied two views and reported a wall distance of 204 cm and camera height of 74 cm. The views have different framing. The 204 cm camera distance is independent of the height of the tape above ground. The owner mentioned both 3 and 4 cm near the base. The case obscures the endpoint. The gap cancels for differences on the tape.

## What the photos show

The metric column on the left increases down the wall. If the 200 cm graduation is called zero, subtract the printed reading from 200. Approximate top edges next to the tape were 53–54, 93–94 and 173–174 cm. The reverse readings would be about 146–147, 106–107 and 26–27 cm. These are relative to that graduation. Neither view establishes the absolute floor origin. The middle strip is close to the reported 94 cm. The visual centre of the cover in the wide view is around the 92–93 cm area. The card centre is not a calibration input.

Both views show all three strips and the outline of the card. The corner near the top left is worn. The ~40 and ~80 cm strip intervals fail the [equal-gap check](../../measurement/station.py) in both views. Keep the current arrangement for comparison. If later using strips alone, the printed 54, 114 and 174 cm ticks are one way to create two 60 cm gaps. Align the same edge of all three.

## Estimate recorded before seeing the physical dimensions

Used [manual point selection](2026-12-13-108-no-print.md), local OpenCV edge fits and the existing geometry functions. Used centres of the same column of printed numbers 50, 110 and 170 as a fallback. Ordered them bottom to top for the 60 cm steps. Discarded the floor output. No ArUco code detection or automatic digit reading was claimed.

| View | Observation | Outcome |
| --- | --- | --- |
| 1, wide | 54.51 and 55.68 pixels/cm on the two spans. The lateral drift is close to the allowed limit. | Manual estimate **21.1 cm wide × 29.9 cm high**. |
| 2, closer | 25.72 and 27.64 pixels/cm. Variation exceeds the 4% limit. | Rejected for dimensions. Useful for reading the printed scale. |

The first photo gave about 21.0 × 29.7 cm using its nearby 80–110 cm range as a sensitivity check. Keep the primary estimate above fixed. This comparison uses the same photo and tape and cannot establish accuracy. The top left corner, shadows, camera angle and any bow in the cover can affect results. No person or garment-size inference. This is one usable manual observation and no repeatability result.

Reviewed the [G3 register](../REPOSITORIES.md) and [Made With ML evaluation source](https://github.com/GokuMohandas/Made-With-ML/blob/main/madewithml/evaluate.py). Kept predictions separate from reference measurements and tracked rejected attempts. Local-only analysis. The technical readings remain in the ignored measurement/private folder. No photos uploaded or copied to shared files. No Claude call or application changes.

## TUMHARA KAAM

Keep the setup for now. Send the previously withheld width and height in cm, or measure the cover edge to edge with a separate ruler. Codex will report signed and absolute errors by axis. Two more fixed-camera placements can check repeatability later.
