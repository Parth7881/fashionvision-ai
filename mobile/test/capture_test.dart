import 'dart:async';
import 'dart:io';
import 'dart:ui' as ui;
import 'package:flutter/rendering.dart' show RenderRepaintBoundary;
import 'package:fashionvision_mobile/store_phone.dart';
import 'package:fashionvision_mobile/store_screens.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:video_player_platform_interface/video_player_platform_interface.dart';
import 'analysis_test.dart' show TestPlayer;
import 'screens_test.dart' show Sample, mount, tap, save, code, frame;

class Camera implements CaptureSession {
  Camera({this.needsSide = false});
  @override
  bool needsSide;
  @override
  final Image preview = Image.memory(
    File('test/gallery/4.jpg').readAsBytesSync(),
    fit: BoxFit.contain,
  );
  @override
  final ValueNotifier<CaptureSignal> signal = ValueNotifier(
    CaptureSignal.frontReady,
  );
  final shots = <bool>[];
  bool closed = false;
  int releases = 0;
  Completer<bool>? shutter;
  @override
  Future<bool> take({required bool side}) {
    shots.add(side);
    return shutter?.future ?? Future.value(true);
  }

  @override
  void dispose() {
    closed = true;
    releases++;
  }
}

Future<StorePhone> reach(
  WidgetTester t,
  Sample sample,
  Camera? camera, {
  bool women = false,
  bool? pairOffer,
  void Function()? opened,
}) async {
  final phone = await mount(
    t,
    sample,
    openCamera: camera == null
        ? null
        : (_) {
            opened?.call();
            return camera;
          },
    pairOffer: pairOffer ?? camera?.needsSide ?? false,
  );
  await phone.connect();
  await t.pumpAndSettle();
  await tap(t, women ? 'home-women' : 'home-men');
  await tap(
    t,
    women ? 'occasion-party_wedding' : 'occasion-traditional_festive',
  );
  await tap(t, women ? 'garment-lehenga' : 'garment-kurta');
  expect(phone.page, PhonePage.input);
  expect(
    sample.device.requests.last.body!['requested_type'],
    women ? 'lehenga' : 'kurta',
  );
  expect(find.text('Next'), findsNothing);
  return phone;
}

const second = Duration(seconds: 1);
Future<void> start(WidgetTester t) async {
  final pair = find.text('Start front and side');
  await t.tap(pair.evaluate().isEmpty ? find.text('Start') : pair);
  await t.pump();
}

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();
  setUpAll(() async {
    await (FontLoader(
      'Outfit',
    )..addFont(rootBundle.load('assets/fonts/Outfit.ttf'))).load();
  });

  for (final state in [
    AppLifecycleState.inactive,
    AppLifecycleState.paused,
    AppLifecycleState.hidden,
    AppLifecycleState.detached,
  ]) {
    testWidgets('Release before the next frame on ${state.name}', (t) async {
      final camera = Camera(needsSide: true)..shutter = Completer<bool>();
      final sample = Sample();
      final phone = await reach(t, sample, camera);
      await start(t);
      await t.pump(const Duration(seconds: 3));
      expect(camera.shots, [false]);
      phone.didChangeAppLifecycleState(state);
      // A paused app may never draw another frame.
      expect(camera.releases, 1);
      camera.shutter!.complete(true);
      phone.didChangeAppLifecycleState(AppLifecycleState.resumed);
      camera.signal.value = CaptureSignal.sideReady;
      await t.pumpAndSettle();
      expect(camera.releases, 1);
      expect(camera.shots, [false]);
      expect(phone.page, PhonePage.home);
      expect(
        sample.device.paths.any((p) => p.endsWith('/recommendations')),
        isFalse,
      );
    });
  }

  testWidgets('Back releases the adapter before navigation renders', (t) async {
    final camera = Camera();
    final phone = await reach(t, Sample(), camera);
    await start(t);
    await phone.back();
    expect(camera.releases, 1);
    await t.pumpAndSettle();
    expect(camera.releases, 1);
    expect(camera.shots, isEmpty);
  });

  testWidgets('Pair scope is visible before opening and optional', (t) async {
    var opens = 0;
    await reach(t, Sample(), Camera(needsSide: true), opened: () => opens++);
    expect(find.textContaining('two photos'), findsOneWidget);
    expect(find.text('Start front and side'), findsOneWidget);
    await save(t, 'capture-pair-offer');
    await t.tap(find.text('Continue without photos'));
    await t.pumpAndSettle();
    expect(opens, 0);
  });

  testWidgets('Unexpected second view closes before preview or shutter', (
    t,
  ) async {
    final camera = Camera(needsSide: true);
    await reach(t, Sample(), camera, pairOffer: false);
    await start(t);
    expect(camera.closed, isTrue);
    expect(find.byWidget(camera.preview), findsNothing);
    expect(camera.shots, isEmpty);
    expect(find.text('Continue without photos'), findsOneWidget);
  });

  testWidgets('Pair cannot be added during a pending front shutter', (t) async {
    final camera = Camera()..shutter = Completer<bool>();
    final phone = await reach(t, Sample(), camera);
    await start(t);
    await t.pump(const Duration(seconds: 3));
    camera.needsSide = true;
    camera.shutter!.complete(true);
    await t.pumpAndSettle();
    expect(camera.closed, isTrue);
    expect(camera.shots, [false]);
    expect(phone.page, PhonePage.input);
    expect(find.text('Try again'), findsOneWidget);
  });

  testWidgets('First view timeout closes a camera that never aligns', (
    t,
  ) async {
    final camera = Camera()..signal.value = CaptureSignal.aligning;
    await reach(t, Sample(), camera);
    await start(t);
    await t.pump(const Duration(seconds: 16));
    expect(camera.closed, isTrue);
    expect(camera.shots, isEmpty);
    expect(find.text('Continue without photos'), findsOneWidget);
  });

  testWidgets(
    'A cancelled shutter cannot finish a new attempt on a reused adapter',
    (t) async {
      final late = Completer<bool>();
      final camera = Camera()..shutter = late;
      final phone = await reach(t, Sample(), camera);
      await start(t);
      await t.pump(const Duration(seconds: 3));
      await t.tap(find.text('Cancel'));
      await t.pump();
      camera.signal.value = CaptureSignal.aligning;
      await start(t);
      late.complete(true);
      await t.pumpAndSettle();
      expect(phone.page, PhonePage.input);
      expect(find.text('Cancel'), findsOneWidget);
      await t.tap(find.text('Cancel'));
      await t.pump();
    },
  );

  testWidgets('Front timer cannot cut short a valid late side view', (t) async {
    final camera = Camera(needsSide: true)
      ..signal.value = CaptureSignal.aligning;
    await reach(t, Sample(), camera);
    await start(t);
    await t.pump(const Duration(seconds: 10));
    camera.signal.value = CaptureSignal.frontReady;
    await t.pump(const Duration(seconds: 3));
    camera.signal.value = CaptureSignal.sideReady;
    await t.pump(const Duration(seconds: 3));
    await t.pumpAndSettle();
    expect(camera.shots, [false, true]);
    expect(camera.closed, isTrue);
  });

  testWidgets(
    'Kurta → one Start, two checked views, wait for server then private QR',
    (t) async {
      final saved = VideoPlayerPlatform.instance;
      final player = TestPlayer();
      VideoPlayerPlatform.instance = player;
      addTearDown(() => VideoPlayerPlatform.instance = saved);
      final sample = Sample(count: 10);
      final camera = Camera(needsSide: true);
      final phone = await reach(t, sample, camera);
      await save(t, 'capture-start');
      expect(camera.shots, isEmpty);
      sample.device.pause('recommendations');
      await start(t);
      await t.pump(const Duration(milliseconds: 250));

      expect(find.text('3'), findsOneWidget);
      await t.pump(const Duration(milliseconds: 750));
      expect(find.text('2'), findsOneWidget);
      await t.pump(second);
      expect(find.text('1'), findsOneWidget);
      await t.pump(second);
      await t.pump();
      expect(camera.shots, [false]);
      expect(phone.page, PhonePage.input);
      camera.signal.value = CaptureSignal.sideReady;
      await t.pump(const Duration(seconds: 3));
      await t.pump();
      expect(camera.shots, [false, true]);
      expect(camera.closed, isTrue);
      expect(phone.page, PhonePage.analysis);
      await t.pump(const Duration(seconds: 21));
      expect(find.text('Finding your looks…'), findsOneWidget);
      expect(player.calls, contains('loop true'));
      sample.device.release!.complete();
      await t.pumpAndSettle();
      expect(phone.page, PhonePage.choice);
      expect(sample.photos, 0);
      await save(t, 'capture-choice');
      await t.tap(find.text('No, QR only'));
      await t.pumpAndSettle();
      expect(find.byKey(code), findsOneWidget);
      expect(phone.page, PhonePage.privatePlaceholder);
      expect(sample.photos, 0);
      expect(sample.device.paths.any((p) => p.contains('shortlist')), isFalse);
    },
  );

  testWidgets('Lehenga → loss of alignment resets countdown, Back aborts', (
    t,
  ) async {
    final camera = Camera();
    final phone = await reach(t, Sample(), camera, women: true);
    await start(t);
    await t.pump(second);
    camera.signal.value = CaptureSignal.aligning;
    await t.pump(const Duration(seconds: 4));
    expect(camera.shots, isEmpty);
    camera.signal.value = CaptureSignal.frontReady;
    await t.pump();
    expect(find.text('3'), findsOneWidget);
    await phone.back();
    await t.pumpAndSettle();
    await t.pump(const Duration(seconds: 5));
    expect(camera.closed, isTrue);
    expect(camera.shots, isEmpty);
    expect(phone.page, PhonePage.garment);
  });

  testWidgets('Cancel ignores a late shutter and offers a fresh attempt', (
    t,
  ) async {
    final camera = Camera()..shutter = Completer<bool>();
    final phone = await reach(t, Sample(), camera);
    await start(t);
    await t.pump(const Duration(seconds: 3));
    await t.tap(find.text('Cancel'));
    camera.shutter!.complete(true);
    await t.pumpAndSettle();
    expect(camera.closed, isTrue);
    expect(phone.page, PhonePage.input);
    expect(find.text('Start'), findsOneWidget);
  });

  testWidgets('No side evidence clears front attempt and offers retry', (
    t,
  ) async {
    final camera = Camera(needsSide: true);
    final phone = await reach(t, Sample(), camera);
    await start(t);
    await t.pump(const Duration(seconds: 3));
    await t.pump(const Duration(seconds: 16));
    expect(camera.closed, isTrue);
    expect(phone.page, PhonePage.input);
    expect(find.text('Retry front and side'), findsOneWidget);
    expect(find.textContaining('two photos'), findsOneWidget);
  });

  testWidgets('Single preview still goes straight to choice on a fast result', (
    t,
  ) async {
    final camera = Camera();
    final phone = await reach(t, Sample(), camera);
    await start(t);
    if (const bool.fromEnvironment('FV_CAPTURE_PREVIEWS')) {
      final boundary = t.renderObject<RenderRepaintBoundary>(find.byKey(frame));
      final context = t.element(find.byKey(frame));
      await t.runAsync(() async {
        await precacheImage(camera.preview.image, context);
      });
      for (int i = 0; i < 60; i++) {
        await t.pump(Duration(milliseconds: i == 0 ? 0 : 50));
        if (i == 5) await save(t, 'capture-count');
        await t.runAsync(() async {
          final raster = await boundary.toImage(pixelRatio: 2);
          final data = await raster.toByteData(format: ui.ImageByteFormat.png);
          raster.dispose();
          final dir = await Directory(
            '../tmp/count143',
          ).create(recursive: true);
          await File(
            '${dir.path}/$i.png',
          ).writeAsBytes(data!.buffer.asUint8List());
        });
      }
      await t.pump(const Duration(milliseconds: 50));
    } else {
      await t.pump(const Duration(seconds: 3));
    }
    await t.pumpAndSettle();
    expect(camera.shots, [false]);
    expect(camera.closed, isTrue);
    expect(phone.page, PhonePage.choice);
  });

  testWidgets(
    'Full set opens Start immediately and background cancels camera',
    (t) async {
      final sample = Sample();
      final stock = sample.device.stock;
      for (final type in ['shirt', 'trousers']) {
        stock.add({...stock.first, 'garment_type': type});
      }
      final camera = Camera();
      final phone = await mount(t, sample, openCamera: (_) => camera);
      await phone.connect();
      await t.pumpAndSettle();
      await tap(t, 'home-men');
      await tap(t, 'occasion-formal');
      await tap(t, 'garment-full_set');
      expect(phone.currentSelection!.requestedType, 'full_set');
      await start(t);
      phone.didChangeAppLifecycleState(AppLifecycleState.inactive);
      await t.pumpAndSettle();
      await t.pump(const Duration(seconds: 5));
      expect(camera.shots, isEmpty);
      expect(camera.closed, isTrue);
      expect(phone.page, PhonePage.home);
    },
  );

  for (final count in [0, 1]) {
    testWidgets(
      'No camera, manual recommendation with $count eligible look(s)',
      (t) async {
        final sample = Sample(count: count);
        final phone = await reach(t, sample, null);
        expect(find.text('Start'), findsNothing);
        await t.tap(find.text('Continue without photos'));
        await t.pumpAndSettle();
        expect(sample.photos, 0);
        if (count == 0) {
          expect(find.text('No matching pieces'), findsOneWidget);
          expect(find.byKey(code), findsNothing);
        } else {
          await t.tap(find.text('Yes, show my looks'));
          await t.pumpAndSettle();
          expect(phone.page, PhonePage.results);
          expect(sample.photos, greaterThan(0));
        }
      },
    );
  }
}
