# Store phone · fitting client

[Managed Android release](../release/NATIVE.md) uses [store_release.dart](lib/store_release.dart) for the ARM64 store APK. Public staff configuration and plan binding are required. Camera experiments and depth are excluded. The pilot app bundle is for rehearsal only.

[Private guest handoff](../backend/GUEST.md) is available only after positive server negotiation and an active fitting with a display choice. Check Get QR, compare codes, approve or reject on the issuing device and Finish. For transport changes also run the TLS guest harness with the camera Python. It exercises fixed byte lengths with the actual Dart client.

[Capability check](../backend/STOCK_SYNC.md) runs on connect after clearing a prior fitting. Only an absent endpoint on a working legacy v2 service enables manual-only fallback. Optional features require matching build options and server support.

## Android availability

The [store menu](lib/store_phone.dart) rechecks the catalogue every ten seconds while browsing categories and garments before starting a fitting. Home is idle. A menu can be out of date until the next response. Starting a visit freezes its input options. The service checks current stock again when ranking. A vanished category returns to the category list.

The [shared gallery](lib/src/store_result.dart) rechecks the authorized shortlist when details or a stock-dependent shirt action are visible. It also checks when that action is temporarily unavailable. A sale can end an open try-on. An inspected return restores eligibility and requires a new tap. The [coordinator](lib/src/coordinator.dart) rejects older stock revisions and changed look identities. It never renews the fitting from a stock check. See [Session 96](../PROJECT_MEMORY/work/2026-12-26-746-android-stock.md) for the distinct widget and local HTTP checks.

## Paired try-on

Use the normal authenticated store host in lib/pilot.dart with the configured service origins and --dart-define=FV_PAIRED_TRY_ON=true. This switch uses [paired service routes](../backend/TRY_ON.md), separate from the earlier FV_PREVIEW replay. Keep FV_PREVIEW off. The customer uses their own browser. The app displays a code only after a tap and requires confirmation of matching digits. Private sessions reject result bytes. The shared mode displays reviewed images only. Stop, leaving the page and background events close the panel. Run python -B backend/test_try_browser.py at the root for the paired loopback.

## Instrumented store sizing

The registered camera path is compiled into the store application only with `--dart-define=FV_STORE_DEPTH=true` and the Gradle property `fvStation` containing an approved five-field survey. Use `lib/pilot.dart` with the existing staff and API settings. Use a secured, independently commissioned [registered station](../backend/STATION.md#registered-store-mode). Do not combine this switch with FV_STORE_CAMERA or the walkthrough. A missing setup keeps access locked. Ordinary builds omit the camera. The legacy trial remains debug-only.

The release variant uses the normal store consent flow and rear CameraX stream. Keep the surveyed pink reference visible. The operator does not enter ranges, garment sizes or body values. The app sends apparent spans and all four accepted exposure IDs with the station revision inputs. The backend checks independently associated instrument observations before returning a recommendation. A station without this hardware cannot use registered sizing. Missing depth never authorizes a fixed-plane estimate. Cancel and background disposal still unbind the app camera. The installation must also stop independent sensors and erase partial data on cancellation. Do not assume a physical interlock from app lifecycle callbacks.

Local checks include `flutter test --no-pub --dart-define=FV_STORE_DEPTH=true test/store_camera_test.dart` and `python -B backend/test_registered.py` from their respective project roots. The unsigned build used synthetic station values with no live service settings. Signing, installation and store operation remain on hold.

[Outfit ranking](../backend/OUTFITS.md) adds optional colours and exact editions for a single fitting. The default build keeps the existing ranking routes. The local loopback checks both protocols.

[Part 3 shared shirt preview](../backend/PREVIEW.md) requires an opted-in API and build. The default stays off. Local widget checks use fictional images.

## Automatic camera trial · Part 2, Session 69

The [opt-in input screen](lib/src/store_camera.dart) replaces the form in the existing staff pilot for this supervised build. Use the normal pilot settings and `--debug --target lib/pilot.dart --target-platform android-arm64 --dart-define=FV_STORE_CAMERA=true`. It builds a separate `.cameratrial` identity. It has no camera permission without a station survey. The standard app keeps the manual path. Release builds of this trial are disabled.

For an approved, independently surveyed station only, set the Gradle property `fvStation` and backend environment variable `FV_TRIAL_STATION` to the same comma-separated five positive integers. In order these are lens to reference distance in mm, lens to torso plane in mm, reference distance error in mm, standing plane error in mm, and residual scale bound in ppm. See [StationScale](android/stationprobe/linkprobe/src/main/java/ai/fashionvision/inferenceprobe/StationScale.java). Do not reuse simulation geometry. The fixed rear lens and upright stream require validated optical geometry and three solid magenta markers with 500 mm centre spacing on the left. Gold wall strips alone cannot establish this geometry. Do not activate for customers.

After selecting a supported garment, check camera access. A permission prompt can end the visit through the existing background policy. Re-select the garment if necessary. Confirm consent, face front, then turn when SIDE appears. Two stable samples per view are collected automatically. Auto-stop, Back, pause, cancellation and timeout discard any incomplete pair. The display decision still belongs to the wearer. Only structured numeric spans and the survey go to the [camera API](../backend/MANUAL_V2.md). The API does not receive images.

For the synthetic integration run, first run the linkprobe debug JVM tests with `-PfvSupervisedTrial=true -PfvMetricLab=true` in the stationprobe project. Then from the project root run `python -B mobile/tool/test_loopback.py --camera-replay` with JAVA_HOME, local test PostgreSQL dependencies and the isolated LiteRT installation in tmp/fv214/site. The standard loopback command also exercises the full-set numeric control. The separate [device runner](android/app/src/storeCameraTest/java/ai/fashionvision/inferenceprobe/StoreReplay.java) is only for the unsurveyed debug variant. Its generated RGB fixtures belong exclusively to the instrumentation APK.

## Local release packaging

From this folder, use the local SDK to run `flutter build appbundle --release --no-pub --target lib/pilot.dart` and then `python -B tool/check_android.py --release-bundle build/app/outputs/bundle/release/app-release.aab`. Check immediately after the build. The tool verifies the archive, three Android architectures, store assets and Material icons. It separately checks the local merged release manifest, which must come from the same build. Without service defines the pilot opens locked. The unsigned result is for packaging checks only. Keep release signing outside the workspace. See [session 48](../PROJECT_MEMORY/work/2026-12-20-470-release-check.md) for limits.

## Capture cancellation

The optional [capture adapter](lib/src/store_capture.dart) is owned by one active selection in the input phase. A phone state change that leaves that phase cancels timers, invalidates the shutter and calls the adapter's dispose method immediately, even if the next Flutter frame never runs. The [widget tests](test/capture_test.dart) cover Back and four lifecycle interruptions before a new frame, including late shutter completions. The adapter must actually release its native resources. A terminated process may receive no callback. Native release, permissions and data retention still require a separate device check. The store entry point supplies no live camera.

Use the [manual v2 contract](../backend/MANUAL_V2.md) with the [Android page map](../architecture/02-android.md). This Flutter package supplies the client, transitions and lifecycle adapter and [StoreScreens](lib/store_screens.dart) for Home, staff access, selection, analysis and results. The [Android host](android/app/src/main/AndroidManifest.xml) and [Flutter entry point](lib/main.dart) are local development code. The default build stays locked and disables credential entry without a store enrolment provider. An [ARM64 debug APK](../output/android/FashionVision-debug-arm64.apk) is available. Live device enrolment, camera capture, prediction, QR issuance and customer credentials remain outside this build.

The isolated [Station Probe](android/stationprobe/README.md) is a separate native debug project for empty-scene checks. It is outside the Flutter build graph. Never feed a light level or stillness reading into `CaptureSignal`.

The [inference probe](android/inferenceprobe/README.md) is a second standalone debug project. It invokes two raw LiteRT models on constant tensors through Android instrumentation. It does not accept camera frames, customer input or model downloads. The APK stays in the local build directory.

## Supervised Android fitting rehearsal

Use the [rehearsal host](tool/device_rehearsal.py) only on a trusted development machine and one supervised, unlocked ARM64 Android device on USB, primary profile. It builds a temporary copy of the store client under `tmp`, never the store package. It uses a mock phone grant and synthetic stock with the real local v2 API and a disposable database. It checks three visits, skip isolation and a shared size boundary. No credential entry, camera, or body inference is exercised.

With the local Flutter environment below, JDK 17, Android SDK and test database prerequisites configured, run from the root. The last command installs and then removes only the dedicated test app. Keep USB connected throughout.

```powershell
& '.\tmp\flutter\bin\cache\dart-sdk\bin\dart.exe' mobile/tool/check_usb_idle.dart
python -B mobile/tool/test_device_rehearsal.py
python -B mobile/tool/device_rehearsal.py --prepare
python -B mobile/tool/device_rehearsal.py --run
```

Preparation is optional. Each invocation uses a new workspace. The [device test](tool/device_rehearsal.dart.in) sends simulated text and taps through the fitting screens. Only a public TLS certificate and port are compiled into the app. The first caller to the temporary loopback fixture can claim its single synthetic session. Never point this host at real data. A pass requires a private app verdict and a separate database audit. If USB disconnects, check for a leftover `ai.fashionvision.fittingcheck.debug` from this run and remove only that temporary install before retrying. The runner refuses an existing installation. Do not ship this APK.

## Reproduce on this Windows workspace

An optional camera adapter must declare its scope before opening. Set `pairOffer` only for a reviewed front-and-side session. The shopper sees the number of photos and can skip. Each view has a 15 s limit including its countdown and shutter. A scope mismatch closes the session. A cancelled or expired attempt cannot complete a later one. The locked store entry point still has no opener. Neither the prompt nor the mock adapter authorizes participant tests.

The [signed screen test](tool/signed_ui.dart) now includes visits ten and eleven. A missing side view must time out locally. A completed synthetic pair must still produce zero manual observations. Both paths check unconfirmed fit, closed visit cleanup and denied reads. See [the session record](../PROJECT_MEMORY/work/2026-12-19-452-signed-pairs.md).

From the project root use the official SDK under `tmp/flutter`. Keep the local SDK, its cache and generated build directories outside the source bundle. The environment changes below affect the current PowerShell session.

```powershell
$env:FLUTTER_ROOT = (Resolve-Path .\tmp\flutter).Path
$env:PUB_CACHE = Join-Path $env:FLUTTER_ROOT '.pub-cache'
$env:Path = "$env:FLUTTER_ROOT\bin;$env:Path"
$env:FLUTTER_SUPPRESS_ANALYTICS = 'true'
$env:DART_SUPPRESS_ANALYTICS = 'true'
Push-Location .\mobile
flutter pub get
flutter analyze --no-pub
flutter test --no-pub --reporter expanded
Pop-Location
python -B .\mobile\tool\test_loopback.py
```

The last command depends on the [backend](../backend/README.md) and [PostgreSQL test setup](../database/README.md). It recreates fixtures and starts a temporary HTTP service bound to 127.0.0.1. Python passes a temporary device token to Dart over a local pipe. The Python fixture sells a piece with a separate staff session. The client checks the refreshed list, changes selection, restarts without a stored fitting and handles an empty list. No user input or external account is needed.

## Android host · local development

Android source uses the temporary application ID `ai.fashionvision.store`, with a separate `.debug` suffix. Release signing is intentionally unconfigured. [MainActivity](android/app/src/main/kotlin/ai/fashionvision/store/MainActivity.kt) requests a protected window and disables Flutter state restoration. Check the merged manifest, backups, snapshots, process death and plugin playback on the actual device.

Use the commands below at the project root after returning from the setup block. Environment changes are session-local. The JDK and Gradle cache here are local build tools. A different machine may supply its own JDK 17. The Flutter debug bundle can be checked without Android Studio.

```powershell
$env:JAVA_HOME = (Resolve-Path '.\tmp\jdk145\jdk-17.0.21.1+2').Path
$env:GRADLE_USER_HOME = Join-Path (Get-Location) 'tmp\gradle145'
$env:ANDROID_HOME = Join-Path (Get-Location) 'tmp\android-sdk'
$env:ANDROID_SDK_ROOT = $env:ANDROID_HOME
$env:ANDROID_USER_HOME = Join-Path (Get-Location) 'tmp\android-user'
$env:Path = "$env:JAVA_HOME\bin;$env:ANDROID_HOME\platform-tools;$env:ANDROID_HOME\cmdline-tools\latest\bin;$env:Path"
Push-Location .\mobile
flutter --no-version-check pub get --offline --enforce-lockfile
flutter --no-version-check build bundle --debug --no-pub --target-platform android-arm64
python -B .\tool\check_android.py
Pop-Location
```

The owner confirmed acceptance of the [Android SDK licence](https://developer.android.com/studio#downloads). [SDK setup](https://docs.flutter.dev/platform-integration/android/setup) is local under tmp. Flutter specifies compile and target SDK 36, and NDK 28.2.13676358. From mobile, with the environment above, run the following checks. A debug build is for development only. The USB device trial is separate.

```powershell
flutter --no-version-check doctor -v
flutter --no-version-check build apk --debug --no-pub --target-platform android-arm64
$apk = 'build\app\outputs\flutter-apk\app-debug.apk'
python -B tool\check_android.py --apk $apk
python -B tool\test_apk_manifest.py -v
python -B tool\check_android.py --store-debug
& "$env:ANDROID_HOME\build-tools\36.0.0\apksigner.bat" verify --verbose $apk
& "$env:ANDROID_HOME\build-tools\36.0.0\aapt.exe" dump permissions $apk
```

## Device session adapter

[StoreSessions](lib/store_session.dart) is available for explicit injection into StoreApp through its enrol callback. The shipped default entry remains locked. The walkthrough keeps its own offline grant. The [session suite](test/store_session_test.dart) uses a fake channel and transport. [Host tests](test/store_app_test.dart) cover locked Home, delayed login and expiry after login.

* Configure a trusted HTTPS origin in the host. Supply an authenticate callback returning a verified staff JWT and the selected owner branch UUID. The [server](../backend/README.md#android-installation-proof) decides authority. Setup uses a separate temporary transport. The resulting fitting transport receives only the opaque device credential.
* The [pilot host](lib/pilot.dart) asks the owner to authenticate for the current branch on sign-out. The [API](../backend/README.md#owner-logout-from-android) must acknowledge the exact store and device. If the login is abandoned while the grant arrives, the phone attempts to revoke that device with the transient setup proof. Adopting the grant drops this proof. Failed cleanup closes local access and leaves remote status uncertain.
* [MainActivity](android/app/src/main/kotlin/ai/fashionvision/store/MainActivity.kt) registers the [installation channel](android/app/src/main/kotlin/ai/fashionvision/store/InstallationChannel.kt). Android creates one P-256 signing alias per app installation, replaced at setup. It returns the public key and signs decoded 32-byte challenges. Stale key references cannot sign or delete a newer key. Dart keeps no private key. Key cleanup on close is best effort. Process death may leave a key until the next setup.
* One active login attempt at a time. Before ordinary traffic in the final 90 seconds, the client attempts [renewal](../backend/README.md#device-session-renewal) and serializes pending sends. Setup and rotation may repeat a lost step once under the same UUID. The session timer locks an idle phone without making a network request. This means no automatic all-day login for an unattended phone.
* The [supervised Vivo trial](../PROJECT_MEMORY/work/2026-12-14-186-vivo-lock.md) used the [debug USB entry](tool/usb_pilot.dart) with the [local host](tool/usb_pilot.py) and a dedicated staff login. Sign-in, garment navigation after USB recovery, cancel, confirmed logout, background lock and signed-out cold restart passed. [Expiry, remote revocation, retry and abandoned setup](../PROJECT_MEMORY/work/2026-12-14-198-pilot-complete.md) passed on Vivo. Keep credentials and generated bearers out of logs.

### Staff sign-in and branch selection

The opt-in [staff sign-in adapter](lib/staff_sign_in.dart) supplies the authenticate callback for StoreSessions. Configure distinct HTTPS origins for the dedicated staff Supabase project and the Fashion Vision API, plus the provider's publishable project key. The adapter sends the password to the provider and sends only the access bearer to the API membership endpoint. One eligible owner branch is automatic. The host supplies a chooser when several owner branches are available. A cancelled choice returns to the locked flow.

The [staff adapter tests](test/staff_sign_in_test.dart) use synthetic responses. The [pilot tests](test/pilot_test.dart) exercise the configured host with an injected identity provider. The [host tests](test/store_app_test.dart) cover confirmation, Back, stale sign-in attempts and large text. See the [live acceptance checks](../PROJECT_MEMORY/work/2026-12-14-163-staff-sign-in.md#live-acceptance-sequence).

For the enrolled Android pilot, target `lib/pilot.dart` with three build-time Dart defines. Use the Supabase HTTPS origin for `FV_STAFF_URL`, its publishable key for `FV_STAFF_PUBLISHABLE_KEY` and the distinct trusted HTTPS backend origin for `FV_API_URL`. Both origins must be bare. Missing or invalid settings launch the locked flow. Keep server credentials outside the app. Verify the pilot server has migration 010, a matching staff issuer and key, and a pre-linked test owner before a supervised Vivo run.

### Signed device loopback

The command below runs two independent local scenarios. The [screen test](tool/signed_ui.dart) mounts StoreScreens after synthetic enrolment, taps through eleven full-set visits and checks the actual v2 service and database. The bridge can delay a request or hold a response after the server commits. This lets the test verify that Back and loss of focus blank details before the server responds. The second scenario focuses on renewal and revocation. Each uses a fresh disposable cluster.

Visit eight withholds the completed ranking response after verifying one saved observation. Focus loss and resume precede delivery. The phone must stay locked without reading the shortlist. Visit nine pauses the editor with a partially filled draft. Check the first frame, including offstage text, then check database cleanup. Access between visits is simulated. See [Session 31](../PROJECT_MEMORY/work/2026-12-18-424-pilot-decision.md) for the scope of the APK checks. The optional `--store-debug` check uses the SDK under `ANDROID_HOME` to read the manifest from the standard debug APK. Its package and permission list are specific to that build. Signing and the chosen Dart entry point require separate verification.

The screen test uses reduced motion, a simulated camera and navigation channel, and no QR provider. Device gestures, real camera behaviour, the Android keystore and a hosted service need separate checks. The [fixture](tool/signed_fixture.py) checks aggregate counts. Only current observations may remain. No retired shortlist or rank fingerprint may survive revision or closure. While results are shown the test also checks that both are present. After each visit the stored counts must be zero and an authorized read from that visit must fail.

Visits one to five cover display permission, revised units, skipped measurements, shared boundaries and review withdrawal. At the shared 101 cm shirt boundary the trouser label remains independent. Withdrawing the synthetic M review while details are open must remove the shirt match and prevent it on a new visit. A label correction in visit five must make just the old shirt unavailable. Visit six rejects malformed decimals and interrupts the countdown. Only an explicit choice to proceed without photos submits the corrected manual waist. Visit seven checks empty inputs and loss of focus during display. Resuming must leave the phone locked. See [the original finding](../PROJECT_MEMORY/work/2026-12-17-298-signed-ui.md) and [cleanup limits](../database/README.md#manual-v2-retention).

Details refresh when opened and ten seconds after each completed check while visible. A pending check displays Checking stock. Closing stops checks unless a shared shirt preview or pairing action depends on stock. No stock is reserved. Use the v5 matcher with migrations through [018](../database/migrations/018_chart_scope.sql). The phone also suppresses chart advice if an older server reports that a matched item is unavailable. A requested trouser label remains historical input.

The [manual fields](lib/src/manual_entry.dart) describe the underarm chest and natural waist measurements. Select cm or inches explicitly. Changing an already assigned unit with a value present requires editing the reading, returning to the original unit or clearing the field to skip. No automatic conversion or rounding occurs. The [result](lib/src/store_result.dart) keeps Fit unconfirmed visible and directs the shopper to staff when size charts conflict or a neighbouring label cannot be ruled out.

From `mobile/` with the local Flutter SDK on PATH and the same [API](../backend/README.md#local-verification) and [database](../database/README.md) prerequisites as the fitting loopback, run this opt-in test separately.

```powershell
flutter --no-version-check test --no-pub --reporter expanded --concurrency=1 tool/signed_loopback_test.dart
```

The [Flutter test](tool/signed_loopback_test.dart) starts a [Python fixture](tool/signed_fixture.py) with a disposable PostgreSQL cluster. The app client uses real HTTP on 127.0.0.1. An ephemeral software key answers the test installation channel via process pipes. The synthetic linked owner and key replace the identity provider and hardware only for this run. Keep real credentials out of this test. No change to the default Android entry point.

Expect invalid proof rejection, successful enrolment and a fitting. A client-only clock offset triggers renewal. The test drops the first successful rotation reply and checks retry, unchanged fitting deadlines, spent-token rejection and access after owner revocation. The ordinary Flutter suite excludes this test. Run the separate manual fitting loopback for stock and selection changes.

### Optional offline walkthrough

Build with `flutter --no-version-check build apk --debug --no-pub --target-platform android-arm64 --target tool/walkthrough.dart` and verify the package ID ends in `.walkthrough`. Copy the previous APK before switching targets. Flutter writes both targets to app-debug.apk. The [walkthrough entry](tool/walkthrough.dart) is isolated from lib/main.dart. Its Sign in link opens an explicit demo store choice without credentials. It uses an in-memory catalogue, the existing occasion artwork for a simulated lens, a three-second sample wait, one illustrative outfit and an unavailable QR. No real grant, physical camera or customer photos. Check Home → Sign in → Open demo store → Men → Traditional & Festive → Kurta → Start → Yes → Return. The [widget test](test/walkthrough_test.dart) exercises this flow. Never distribute this test target as a live store build.

## Optional manual fitting on page 4

For the pilot garment IDs `shirt`, `trousers` and `full_set`, open **Add measurements** on [page 4](../output/capture/capture-fit-start.png). The [editor](../output/capture/capture-fit-input.png) offers dimensions for the selected garment and its available companion. Use positive decimal amounts with at most three decimal places and choose cm or in for each. A trouser label and size system come from the available menu for the current collection and occasion. Availability may change before ranking. Use body tape or skip when a label is missing.

**Use measurements** applies the draft to this selection. The editor arrow discards changes. **Skip measurements** removes applied inputs. Continue without photos or finish the injected capture to submit. A camera failure returns to the same selection. Leaving page 4 discards the editor. The result check uses the submitted input kinds and requested label for the current revision. The server owns chart arithmetic. A requested label, a size chart match and unconfirmed fit have distinct messages. This does not establish how accurately a person measured themselves.

The [widget tests](test/manual_entry_test.dart) include camera failure, successful simulated capture, unit validation, edit cancellation and background cleanup. The [loopback](tool/loopback.dart) tests 32 inches versus 32 cm and the wrong label system. The [runner](tool/test_loopback.py) also checks a two-view counterexample against a synthetic trouser chart. The API must reject unsupported measurement sources, allow browsing without a size and respect independent manual inputs. The [signed pilot check](tool/signed_loopback_test.dart) verifies that a revised fitting with no measurements returns two unconfirmed items.

## Bind the screens

Bind [StoreScreens](lib/store_screens.dart) to the active StorePhone. It listens for route changes and renders Home, staff access, collection and garment choices, analysis, shared results or the private screen. [Pages 4 and 6](lib/src/store_capture.dart) are part of StoreScreens. Supply `openCamera` for a fresh CaptureSession only after permissions and purpose disclosure. The host must recheck each still, enforce pose freshness, cancel on lifecycle changes and release buffers. Use one front photo for preview. A separate measurement trial may request a side view with additional consent. Absent an adapter, the fallback skips photos. [Manual entry](lib/src/manual_entry.dart) is optional for shirt, trousers and their full set. Both the camera-free path and an accepted simulated capture use only explicitly applied inputs. Only synthetic capture adapters exist. A successful `verifyStaff` callback must mean the server has authorized the phone transport for that store. Never supply an always-successful callback in the app. Use a fresh StorePhone for a new login after logout. For `confirmAndRevoke`, return true after confirmed revocation, false on cancellation and throw on uncertain revocation. The [owner revocation API](../backend/README.md#owner-device-access) is tested locally. Real staff verification, enrolment and phone integration remain pending.

[Sign-in and categories](../output/collection/design-qa.md) · [Current results and analysis](../output/gallery/design-qa.md). The [occasion labels](lib/src/occasion.dart) match the owner’s designs. Only the store catalogue creates selectable options. Full set still follows the supported shirt and trouser pair. The optional builders for authorized media and protected QR have no production provider. Keep them unset until current-visit authorization, expiry, consumption and media removal are enforced. The top Return button calls Finish and keeps staff connected after successful cleanup. System Back goes to display choice. No 15-second timer.

To regenerate the first 15 PNGs from `mobile` with the environment above, run `flutter --no-version-check test --no-pub --dart-define=FV_COLLECTION_PREVIEWS=true test/screens_test.dart --reporter expanded`. The full stock fixture, synthetic look and text QR are test-only. Include the [Outfit licence](assets/fonts/OFL.txt) with the app distribution. These are widget renders at 390 × 844 logical pixels, pending native validation.

Page 5 uses [AnalysisScreen](lib/src/analysis_screen.dart) only during ranking. The local [MP4](assets/motion/thinking.mp4) loops muted, with a [still](assets/motion/poster.jpg) during preparation, for reduced motion and on playback failure. Leaving the page disposes the player. Current local ranking is manual. Do not infer elapsed time, a production rendering service or readiness from the clip.

Run `flutter --no-version-check test --no-pub --dart-define=FV_CAPTURE_PREVIEWS=true test/capture_test.dart --timeout 60s` to export the Start, countdown and display choice screens to [output/capture](../output/capture/preview.png) and 60 countdown frames under tmp/count143. The [demo](../output/capture/flow.mp4) stitches these to a sample loop. Video duration is illustrative. No example photos or QR tokens ship in the package.

[Page 7](lib/src/store_result.dart) takes a full-body preview and a separate small thumbnail per authorized look. Supply images that preserve the whole subject. Keep any future derivative cache scoped to the current visit and evict on exit. The selected image fills the gallery, with a corner QR and Details for its pieces. Page 8 uses the private QR, scan instructions, Back and Return without invoking either photo builder. Run `flutter --no-version-check test --no-pub --dart-define=FV_GALLERY_PREVIEWS=true test/screens_test.dart test/analysis_test.dart --concurrency=1` to export ten example views, private QR and the waiting still. Add `--dart-define=FV_GALLERY_MOTION=true` for the first two page turns under `tmp/turns141`. These fixtures and QR do not ship in the app.

[Home artwork](../output/home/fashion-vision-welcome-clean@3x.png) · [Locked](../output/home/flutter-locked.png) · [Connected](../output/home/flutter-connected.png) · [Home tests](test/home_test.dart). From mobile run `flutter test --no-pub --dart-define=FV_HOME_PREVIEWS=true test/home_test.dart` with FLUTTER_ROOT set to regenerate just the two Flutter captures. The OS owns the navigation and status bars.

- Create one [StorePhone](lib/store_phone.dart) per authorized device login. Get its credential from the device access layer when available. Never ship a developer key, a staff token, a provider secret or a test bypass in the app. Only loopback permits plain HTTP in this client.
- Use `openAccess()` for page 9. From authorized Home call `chooseCollection`, `chooseCategory` and `select` in order. Read `page` for navigation and `canChooseCollection` for the Home guard. Route system Back through `back()`. Bind `connect()` only to a confirmed device session. [Navigation tests](test/routes_test.dart) demonstrate both display choices.
- Listen to changes. Read `fitting.phase` and current getters at render time. Keep Home locked until `connect()` reaches `home`. Show available catalogue items scoped to collection and category. The backend alone selects available looks and sizes.
- Call `begin`, then `rank` with optional manual inputs. Use `revise` before changing any submitted inputs. A label requires its size system. An unknown fit stays unknown. Use `activity` only for genuine interaction.
- On `choice`, a tap may call `showOnPhone` or `privateOnly`. Render details only in `shared`. Page 8 is `privatePlaceholder` with no generated link. Never issue v1 handoffs. Use `backToChoice` to revoke before returning. Refresh availability with `refreshStock`.
- Remove old widgets and navigation data synchronously on exit. Keep results out of mutable page caches, restoration, logs and analytics. Neither a code-level state change nor a server response erases pixels already drawn. Verify the app switcher, native screen protection, process death and navigation on hardware.
- Call `finish` for ordinary exit. Backgrounding closes the visit and locks the coordinator. On `blocked` offer reconnect to close outstanding state. On denial obtain fresh authorization. Dispose the old binding on logout. Reconnection never restores a visitor.

[Coordinator](lib/src/coordinator.dart) · [Transport](lib/src/api.dart) · [Models](lib/src/models.dart) · [Fault tests](test/fitting_test.dart) · [Loopback runner](tool/test_loopback.py)
