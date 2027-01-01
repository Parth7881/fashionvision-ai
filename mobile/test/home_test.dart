import 'dart:async';
import 'dart:io';
import 'dart:ui' as ui;
import 'package:fashionvision_mobile/fitting.dart';
import 'package:fashionvision_mobile/store_home.dart';
import 'package:fashionvision_mobile/store_phone.dart';
import 'package:flutter/rendering.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'device_stub.dart';

const exportPreviews = bool.fromEnvironment('FV_HOME_PREVIEWS');
const frame = ValueKey('frame');
final women = find.byKey(const ValueKey('home-women'));
final men = find.byKey(const ValueKey('home-men'));
final access = find.byKey(const ValueKey('home-access'));

Future<StorePhone> mount(
  WidgetTester tester, {
  Size size = const Size(390, 844),
  double scale = 1,
  Future<bool> Function()? signOut,
}) async {
  tester.view.devicePixelRatio = 3;
  tester.view.physicalSize = size * 3;
  addTearDown(tester.view.reset);
  final phone = StorePhone(DeviceStub());
  phone.didChangeAppLifecycleState(AppLifecycleState.resumed);
  addTearDown(phone.dispose);
  await tester.pumpWidget(
    MaterialApp(
      debugShowCheckedModeBanner: false,
      home: Scaffold(
        body: MediaQuery(
          data: MediaQueryData(
            size: size,
            devicePixelRatio: 3,
            textScaler: TextScaler.linear(scale),
          ),
          child: RepaintBoundary(
            key: frame,
            child: StoreHome(
              phone: phone,
              confirmAndRevoke: signOut ?? () async => false,
            ),
          ),
        ),
      ),
    ),
  );
  await tester.pumpAndSettle();
  return phone;
}

Future<void> preview(WidgetTester tester, String name) async {
  if (!exportPreviews) return;
  final context = tester.element(find.byKey(frame));
  await tester.runAsync(() async {
    for (final item in [
      'brand',
      'sky',
      'models',
      'headline',
      'women',
      'men',
      'signin',
    ]) {
      await precacheImage(AssetImage('assets/welcome/$item.png'), context);
    }
  });
  await tester.pumpAndSettle();
  final boundary = tester.renderObject<RenderRepaintBoundary>(
    find.byKey(frame),
  );
  await tester.runAsync(() async {
    final image = await boundary.toImage(pixelRatio: 3);
    final bytes = await image.toByteData(format: ui.ImageByteFormat.png);
    image.dispose();
    await Directory('../output/home').create(recursive: true);
    await File(
      '../output/home/$name.png',
    ).writeAsBytes(bytes!.buffer.asUint8List());
  });
}

void main() {
  if (exportPreviews) {
    setUpAll(() async {
      final root = Platform.environment['FLUTTER_ROOT']!;
      final file = File(
        '$root/bin/cache/artifacts/material_fonts/roboto-regular.ttf',
      );
      final font = FontLoader('Roboto')
        ..addFont(file.readAsBytes().then((b) => ByteData.sublistView(b)));
      await font.load();
    });
  }
  testWidgets('owner layout, locked taps and staff access page', (
    tester,
  ) async {
    final phone = await mount(tester);
    expect(tester.getRect(women), const Rect.fromLTWH(20, 715, 169, 58));
    expect(tester.getRect(men), const Rect.fromLTWH(201, 715, 169, 58));
    expect(tester.getSize(access).height, greaterThanOrEqualTo(48));
    for (final button in [women, men]) {
      expect(tester.widget<FilledButton>(button).onPressed, isNull);
      await tester.tap(button);
      expect(phone.page, PhonePage.home);
    }
    expect(find.bySemanticsLabel('Sign in'), findsOneWidget);
    await preview(tester, 'flutter-locked');
    await tester.tap(access);
    await tester.pump();
    expect(phone.page, PhonePage.access);
    await phone.back();
    await tester.pumpAndSettle();
    expect(phone.canChooseCollection, isFalse);
  });
  for (final option in Collection.values) {
    testWidgets(
      'authorized ${option.name} opens category and preserves the connection',
      (tester) async {
        final phone = await mount(tester);
        await phone.connect();
        await tester.pumpAndSettle();
        expect(find.text('Sign out'), findsOneWidget);
        if (option == Collection.women)
          await preview(tester, 'flutter-connected');
        await tester.tap(option == Collection.women ? women : men);
        expect(phone.page, PhonePage.category);
        await phone.back();
        expect(phone.canChooseCollection, isTrue);
      },
    );
  }
  testWidgets(
    'Sign out requires staff approval, retires the old session and locks both buttons',
    (tester) async {
      var requests = 0;
      final approval = Completer<bool>();
      final phone = await mount(
        tester,
        signOut: () {
          requests++;
          return approval.future;
        },
      );
      await phone.connect();
      await tester.pumpAndSettle();
      await tester.tap(access);
      await tester.pump();
      await tester.tap(women);
      expect(phone.page, PhonePage.home);
      expect(phone.canChooseCollection, isFalse);
      approval.complete(true);
      await tester.pumpAndSettle();
      expect(requests, 1);
      expect(phone.fitting.phase, Phase.locked);
      await phone.connect();
      expect(phone.canChooseCollection, isFalse);
      expect(find.bySemanticsLabel('Sign in'), findsOneWidget);
      await tester.tap(access);
      expect(phone.page, PhonePage.access);
    },
  );
  testWidgets('cancelled sign out preserves access', (tester) async {
    final phone = await mount(tester);
    await phone.connect();
    await tester.pumpAndSettle();
    await tester.tap(access);
    await tester.pumpAndSettle();
    expect(phone.canChooseCollection, isTrue);
  });
  testWidgets('lost sign out response prevents old login reuse', (
    tester,
  ) async {
    final phone = await mount(
      tester,
      signOut: () async => throw const NetworkFailure(),
    );
    await phone.connect();
    await tester.pumpAndSettle();
    await tester.tap(access);
    await tester.pumpAndSettle();
    expect(phone.canChooseCollection, isFalse);
    expect(find.textContaining('Could not confirm sign out'), findsOneWidget);
    await phone.connect();
    expect(phone.fitting.phase, Phase.locked);
  });
  testWidgets('unknown sign out failure retires access and hides detail', (
    tester,
  ) async {
    final phone = await mount(
      tester,
      signOut: () async => throw StateError('revoke bookkeeping broke'),
    );
    await phone.connect();
    await tester.pumpAndSettle();
    await tester.tap(access);
    await tester.pumpAndSettle();
    expect(tester.takeException(), isNull);
    expect(phone.signingOut, isFalse);
    expect(phone.retired, isTrue);
    expect(phone.canChooseCollection, isFalse);
    expect(find.textContaining('Could not confirm sign out'), findsOneWidget);
    expect(find.textContaining('revoke bookkeeping'), findsNothing);
    expect(find.textContaining('Bad state'), findsNothing);
    await phone.connect();
    expect(phone.fitting.phase, Phase.locked);
    expect(phone.canChooseCollection, isFalse);
  });
  testWidgets('compact portrait and accessible type keep controls usable', (
    tester,
  ) async {
    final phone = await mount(tester, size: const Size(320, 568), scale: 1.6);
    expect(tester.takeException(), isNull);
    expect(tester.getSize(men).height, greaterThanOrEqualTo(48));
    expect(find.text('WOMEN'), findsOneWidget);
    await tester.ensureVisible(access);
    await tester.pumpAndSettle();
    await tester.tap(access);
    expect(phone.page, PhonePage.access);
  });
}
