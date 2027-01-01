# 256 · Second empty result and diagnostic update · 16 December 2026

The owner confirmed “No fresh centre reading. Camera off.” for [255](2026-12-16-255-depth-repeat.md). Both v1 trials produced zero usable centre readings. Counts were not recovered. No conclusion about the cause, depth elsewhere or measurement error. Keep sizing disabled.

## Follow-up within G3

Reused [251](2026-12-16-251-depth-probe.md) sample and comparable product evidence. Rechecked [ARCore Frame](https://developers.google.com/ar/reference/java/com/google/ar/core/Frame) on repeated raw estimates, [tracking failures](https://developers.google.com/ar/reference/java/com/google/ar/core/TrackingFailureReason) and [Activity.dump](https://developer.android.com/reference/android/app/Activity#dump(java.lang.String,java.io.FileDescriptor,java.io.PrintWriter,java.lang.String%5B%5D)). The standard Android diagnostic hook avoids a screenshot, file or another typed transcript. An isolated debug activity exposes only a fixed-format FV_DEPTH counter line and last tracking pause reason. Read that line alone. No depth value, timestamp, image, device ID, user identity or location is included. Visible UI still shows the local scalar summary. Stop or background clears the counters.

V2 distinguishes a newer but delayed timestamp from a repeated or backwards timestamp. No threshold changes or additional pixel selection. A first-five-second snapshot precedes the first update processed at or after 5 s. The difference from the total describes the remaining interval only. This measures app elapsed time and cannot establish whether or when the owner moved the phone.

Two new counter tests failed on the missing method before implementation. Eight JVM tests passed after the change. Debug build and lint completed with zero errors and the same four warnings. Signature v2 verified and CAMERA was the only permission. SHA-256 09974B69CA3C54C635D27126D0ED51B4BD8178AC7FB3AFD653B1640B5D271ABD. The separate Vivo debug app updated and opened in 780 ms. The idle check reported FV_DEPTH idle, all camera entries closed. No production release.

## TUMHARA KAAM

An optional empty-scene check can provide the missing counts. No customer, photo, payment or human measurements.
