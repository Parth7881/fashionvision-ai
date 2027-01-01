# Session 27 · Android compatibility question

GPT-6 read-only check. After sandbox pipe denial, approved Android SDK aapt dump badging on nine local artifacts confirmed the Flutter debug/store and walkthrough APKs use API 24 and arm64-v8a, with no CAMERA permission. Station Probe uses API 26 with four ABIs. Link Probe uses 26, Depth Probe 27 and Grid Probe 30, these three arm64-v8a. No Vivo model or brand restriction found in the inspected Flutter and Android main sources. [Capture interface](../../mobile/lib/src/store_capture.dart) and [camera diagnostics](../../mobile/android/stationprobe/README.md) remain separate. This does not grant store access or validate measurement on any model.

[CameraX](https://developer.android.com/media/camera/camerax) supports multiple manufacturers. [Android SDK requirements](https://developer.android.com/guide/topics/manifest/uses-sdk-element) and [ARCore device support](https://developers.google.com/ar/devices) have separate limits. Recommend capability checks and explicit manual fallback on unverified camera setups. No new trial, build or deployment. No session added.

## TUMHARA KAAM

No phone required now. Another Android model would help later for a separate cross-device check.
