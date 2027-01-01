# 294 · Assisted 150 cm comparison and target selection · 17 December 2026

## Live v11

The owner confirmed Target 150 cm, 150 cm before and after, and the final 10 s stationary after the instructed initial motion. Operator reports are not independently measured. The vertical tape bend was separate from the straight reference. Android observed 14.934 s, 145 preview submissions and camera closure. Four camera devices closed.

* 433 frames = 30 waiting + 403 tracked. Six ahead, one exact invalid, 396 delayed. All 397 paired grids and 14 whole searches were empty. Each independent channel check found 0/14 nonzero planes.
* The [target review](../../measurement/target_review.py) accepted the two reference marks and the matching raw, control and target lines. 40/40 planned slots attempted (100%), 0/40 usable (0%) and 0/40 in band. No positive over-age centres. Conditional accuracy and distance errors undefined, as for [fixed](2026-12-17-291-fixed-150.md).
* Keep the [untargeted attempt](2026-12-17-293-assisted-untargeted.md) separate. Two of three completed camera runs (66.7%) provided a target record. Neither target run supports a numerical accuracy claim. No inference of a broken sensor, bad tape or causal role for movement.

## Change and references

Checked registered Android guidance, Impeccable Operate criteria and [Android radio buttons](https://developer.android.com/develop/ui/views/components/radiobutton). Reviewed [RadioGroup.java](https://github.com/aosp-mirror/platform_frameworks_base/blob/main/core/java/android/widget/RadioGroup.java) blob 70fe6d5b through GitHub. Clear selection uses the no-ID state. The root README was unavailable, so the register links the SystemUI subproject README and identifies the source actually used. No external code imported. Reused the comparable-product and ARCore evidence from [the target plan](2026-12-17-287-target-check.md).

The v11 default allowed a run without a reference if an operator missed a step. Retaining the last mark could mislabel a new setup. [Build 12](../../mobile/android/stationprobe/depthprobe/README.md#tape-comparison-in-build-11) requires explicit selection for each run, labels Start with that choice, repeats the mark while running and distinguishes missing data from distance error. No changes to scoring or sensor processing.

## Verification

The two new JVM tests failed first on the absent choice mapper. Final suites passed 388/390 planned (99.5%), 388/388 executed. Android 42/42, Flutter 111/111, loopback 1/1 and measurement 234/236, two optional SDK skips. Flutter analysis clean. Android lint zero errors, four prior warnings on SDK levels, ChromeOS ABI and extraction rules. Signed isolated ARM64 debug APK tmp/fv294/depthprobe-v12.apk SHA-256 25EA65ADFA5A5C8AC8304DE1D03A01BA6FD4EAFA117AFD80CF0EEA222E09E5C7, CAMERA only.

Vivo v12 installed, 859 ms cold launch. Without opening the camera, Start disabled after support check, enabled after selecting 150 cm, disabled after checking support again (3/3, 100%). Android view flags changed as expected. Two early-terminating grep guards produced broken-pipe notices. The separate state reads completed. Camera access time remained unchanged, all devices closed. No v12 live capture or Stop/Home trial. No production deployment.

Part 2 active. Seven delivery streams open. Next test a flat textured non-human target with controlled starting motion and a repeatable mount. Evaluate a calibrated fixed-station alternative before relying on ARCore for scale. Defer 200 cm and human trials. Allow 1–2 sessions to decide the measurement approach. The prior 4–7 remaining pilot estimate is conditional on usable scale evidence. GPT-6 High recommended.

## TUMHARA KAAM

Disconnect USB. No further camera test now. No human trial or photo requested.
