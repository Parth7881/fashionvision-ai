# 777 · P1 and P5 verification · 27 December 2026

## TUMHARA KAAM

No action today. Do not install the rehearsal files. Real company signing, approved settings and version floors, trial devices and deployment are separate.

## Status

The two release integration gaps from [756](2026-12-26-756-production-gaps.md) are implemented locally. No further known code gap in that scoped pair. Follow [776](2026-12-27-776-native.md) for the design and [managed release](../../release/NATIVE.md) for the operating procedure. Codex direct implementation and review. No other model invoked. GPT-6 High recommended for the next cross-platform release review.

## Reproduction and remedy

The first x64 compilation succeeded. Tauri failed during NSIS extraction with Windows access denied. The subsequent attempt found makensis and failed on the missing zlib-x86-unicode stub. Direct fresh extraction also reproduced a permission error creating Plugins/x86-ansi/TypeLib.dll. The OS reason is unknown. No security controls were disabled. Reviewed the [Tauri bundler source](https://github.com/tauri-apps/tauri/blob/dev/crates/tauri-bundler/src/bundle/windows/nsis/mod.rs), [release repository](https://github.com/tauri-apps/binary-releases) and [3.13 asset](https://github.com/tauri-apps/binary-releases/releases/tag/nsis-3.13). Source digest matched and 441 entries were checked against the prior local tool cache. Completed the interrupted rehearsal from verified archive bytes, rebuilt, and checked fresh hashes. The [cache helper](../../release/nsis_cache.py) now checks a fixed SHA-256, prepares and reads back tools in scratch, then publishes a complete directory by rename. Refuse existing caches. Tested a new long candidate path, preflight and a simulated interrupted write with no published cache. Signed builds require this archive. Rehearsals can opt in. Refuse missing certificate settings before extraction. No claim of upstream reliability on a different host.

## Local results

- Mobile analyzer clean. Flutter 178 passed, depth flag suite 8 passed in separate configuration, 2 loopback cases passed. No physical camera. [Entry tests](../../mobile/test/store_release_test.dart) are counted in the Flutter suite. Staff Node 31 passed, TypeScript, Vite, Rust and NSIS succeeded.
- [Native integration](../../release/test_native.py) 12, [release regression](../../release/test_release.py) 6, [manifest](../../mobile/tool/test_apk_manifest.py) 6 passed. Ruff clean. Total 243 passing suite executions including feature variants, excluding reruns and separate tool checks. The positive signed-pair assembly and dispatch tests simulate signer and build dependencies. Real Windows missing publisher, wrong platform, invalid file, modified manifest, rehearsal evidence and unsigned binaries were rejected. Microsoft SignTool 10.0.26100.9457 verified the Microsoft-signed SHA-256 timestamped tool and rejected a changed copy. No real publisher signing or installation. The Windows 5.15 MiB rehearsal installer SHA-256 was 76cfa33257776bdd149fd2d892e01385d91c73e35c29f63935569fb44d645f46 and executable 882ebb412ff8bc7ec9c30b78e164b50a257058f2caec2d5190b2c7dbd952f5d9. Node and Python configuration digests matched.
- APK rehearsal built twice, last Gradle build 30 seconds. Confirmed compiled rehearsal binding, temporary signer, version 1, ARM64 payload checks, alignment and refusal of stale versions, wrong certificate and modified bytes. Gradle reports legacy features to review before Gradle 10. No real service connection or signing identity. A successful run cannot demonstrate production compatibility with the actual authorities or real user fit. No paid external service needed. No live human testing, hardware claims, Docker stack run, app installation or deployment.

## NEXT KAAM

Codex on next start should review P8 against the current native manifest and backend compatibility controls. First map builder identity, source revision, OS and native dependencies and independent approval evidence. Add policy checks and test altered inputs, missing provenance, stale approvals and rollback compatibility in isolation. Keep production credentials, actual independent witnesses, notification routing, offsite recovery infrastructure and deployment out of a local rehearsal. P2.1 physical depth integration still depends on the selected hardware and SDK.
