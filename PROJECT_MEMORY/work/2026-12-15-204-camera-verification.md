# 204 · Continue Part 2 verification · 15 December 2026

Continued the [depth and camera work](2026-12-15-203-depth-camera.md) in the same work block. The source review, alternatives and Claude costs are recorded there. Part 1 remains a supervised pilot. Part 2 is active and seven delivery streams remain.

## Local evidence

* The default measurement run passed 114 tests with two explicit SDK skips. The opt-in run passed all 116 tests in 31.482 s with approved public or synthetic fixtures. Two failed Clearcut send messages appeared in the Windows SDK run. A failed send does not prove offline operation. No personal media used. Dependency and Ruff checks passed.
* The 18 height review tests passed. A separate synthetic stdin check with a 170 cm reference, predictions of 172.5 and 170 cm, and one refused second subject returned two accepted out of three, one subject without an accepted result, 1.25 cm mean absolute error and 2.5 cm maximum error as expected. This checks arithmetic only.
* The separate debug app passed all 13 JVM tests. The final offline Gradle run passed assembly, tests and lint. Eight warnings cover SDK levels, four dependency updates, data extraction rule compatibility and the default icon. No release tasks observed. No Flutter camera integration. Existing store tests and loopback results are in the preceding note.
* The [Station Probe debug APK](../../output/android/FashionVision-StationProbe-debug.apk) is 4,703,184 bytes. SHA-256 `6A58D13AF5D75DD5F36E0ACEC009FEE29EEF167F637CAD694879FEEC16A6B8D4` matches the verified build. APK signature v2 passed. The packaged manifest includes CAMERA and an app-specific signature permission. No INTERNET, audio recording, storage or media permissions. Backup disabled. Only the launcher is exported. Verified that the ProfileInstallReceiver targeted by the manifest removal is absent after the narrow lint exception on that entry.
* CameraX preview and analysis report sparse light and change samples. The app has explicit start, stop, a stalled-frame check and foreground teardown. Tests of the logic do not establish physical camera behaviour. No MediaPipe or body estimator in this APK.

## Live trial and deployment

ADB reported zero connected devices at the final check. No phone installation, live frames, human measurements, cloud changes or deployment. Follow the [empty-scene checklist](../../mobile/android/stationprobe/README.md#empty-scene-trial) next. Stop on preview persistence, unexpected capture or stale readings.

Plan one more combined block for device checks and investigation of the two biased completions. Do not promise closure in that block. Codex owns verification and Claude Code Opus High owns source changes. Independent floor or depth evidence, reviewed Android inference and privacy, consent, real height comparisons, provider evaluation, fit validation and store integration remain open. Use manual input until validated.

## TUMHARA KAAM

When available, connect the unlocked Vivo for an empty-scene check. Keep people, screens and personal items away from the rear camera. No board retake, photos or video needed.
