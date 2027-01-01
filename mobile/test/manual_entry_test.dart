import 'package:fashionvision_mobile/fitting.dart';
import 'package:fashionvision_mobile/store_phone.dart';
import 'package:fashionvision_mobile/store_screens.dart' show CaptureSignal;
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import 'capture_test.dart' show Camera;
import 'screens_test.dart' show Sample, mount, save;

Future<StorePhone> open(
  WidgetTester t,
  Sample store, {
  Camera? camera,
  double scale = 1,
  String type = 'full_set',
  String trouserLabel = '32',
}) async {
  final items = store.device.stock;
  for (final kind in ['shirt', 'trousers']) {
    items.add({
      ...items.first,
      'collection': 'men',
      'category': 'formal',
      'garment_type': kind,
      'size_label': kind == 'shirt' ? 'M' : trouserLabel,
      'size_system': kind == 'shirt' ? 'alpha' : 'waist-us',
    });
  }
  items.add({...items.last, 'size_label': '34', 'quantity': 0});
  items.add({
    ...items.last,
    'size_label': '36',
    'quantity': 1,
    'collection': 'women',
  });
  final phone = await mount(
    t,
    store,
    scale: scale,
    openCamera: camera == null ? null : (_) => camera,
  );
  await phone.connect();
  phone.chooseCollection(Collection.men);
  phone.chooseCategory('formal');
  await phone.select(type);
  await t.pumpAndSettle();
  return phone;
}

Future<void> press(WidgetTester t, String label) async {
  final button = find.text(label);
  await t.ensureVisible(button);
  await t.pumpAndSettle();
  await t.tap(button);
  await t.pumpAndSettle();
}

List<Object?> observations(Sample store) =>
    store.device.requests
            .singleWhere((r) => r.path.endsWith('/recommendations'))
            .body!['observations']
        as List<Object?>;
final chest = find.byKey(const ValueKey('manual-chest'));
final waist = find.byKey(const ValueKey('manual-waist'));

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();
  setUpAll(() async {
    await (FontLoader(
      'Outfit',
    )..addFont(rootBundle.load('assets/fonts/Outfit.ttf'))).load();
  });
  testWidgets('Unit changes cannot reinterpret a typed measurement', (t) async {
    final store = Sample();
    await open(t, store);
    await press(t, 'Add measurements');
    await t.enterText(chest, '98');
    await t.tap(find.text('cm').first);
    await t.enterText(waist, '32');
    await t.tap(find.text('in').last);
    await press(t, 'Use measurements');
    await press(t, 'Edit measurements');
    await t.tap(find.text('cm').last);
    await press(t, 'Use measurements');
    expect(waist, findsOneWidget);
    expect(find.textContaining('Re-enter'), findsOneWidget);
    await t.enterText(waist, '81.28');
    await press(t, 'Use measurements');
    await press(t, 'Continue without photos');
    expect(observations(store), [
      {'source': 'manual', 'dimension': 'chest', 'amount': 98, 'unit': 'cm'},
      {'source': 'manual', 'dimension': 'waist', 'amount': 81.28, 'unit': 'cm'},
    ]);
  });
  testWidgets(
    'Switching back restores a reading and a cleared field stays optional',
    (t) async {
      final store = Sample();
      await open(t, store);
      await press(t, 'Add measurements');
      await t.enterText(chest, '98');
      await t.tap(find.text('cm').first);
      await t.tap(find.text('in').first);
      await t.pumpAndSettle();
      expect(find.textContaining('Re-enter'), findsOneWidget);
      await t.tap(find.text('cm').first);
      await t.enterText(waist, '32');
      await t.tap(find.text('in').last);
      await t.tap(find.text('cm').last);
      await t.enterText(waist, '');
      await press(t, 'Use measurements');
      await press(t, 'Continue without photos');
      expect(observations(store), [
        {'source': 'manual', 'dimension': 'chest', 'amount': 98, 'unit': 'cm'},
      ]);
    },
  );
  testWidgets('Tape landmarks match the two supported body charts', (t) async {
    await open(t, Sample(), scale: 1.6);
    await press(t, 'Add measurements');
    expect(find.textContaining('under your arms'), findsOneWidget);
    expect(find.textContaining('natural waist'), findsOneWidget);
    await press(t, 'Trouser label');
    expect(find.textContaining('natural waist'), findsNothing);
    await press(t, 'Body tape');
    expect(find.textContaining('natural waist'), findsOneWidget);
  });
  testWidgets('manual pair without camera preserves two explicit units', (
    t,
  ) async {
    final store = Sample();
    await open(t, store);
    await save(t, 'capture-fit-start');
    await press(t, 'Add measurements');
    await save(t, 'capture-fit-input');
    await t.enterText(chest, '98.5');
    await t.enterText(waist, '32');
    await press(t, 'Use measurements');
    expect(find.text('Choose cm or in.'), findsNWidgets(2));
    await t.tap(find.text('cm').first);
    await t.tap(find.text('in').last);
    await press(t, 'Use measurements');
    expect(find.text('98.5'), findsNothing);
    await press(t, 'Continue without photos');
    expect(observations(store), [
      {'source': 'manual', 'dimension': 'chest', 'amount': 98.5, 'unit': 'cm'},
      {'source': 'manual', 'dimension': 'waist', 'amount': 32, 'unit': 'in'},
    ]);
  });
  testWidgets(
    'catalogue label replaces measurement and survives a failed camera',
    (t) async {
      final store = Sample();
      final camera = Camera();
      await open(t, store, camera: camera);
      await press(t, 'Add measurements');
      await t.enterText(waist, '80');
      await t.tap(find.text('cm').last);
      await press(t, 'Trouser label');
      await press(t, 'Use measurements');
      expect(
        find.text('Select a label or switch to Body tape.'),
        findsOneWidget,
      );
      expect(find.text('34 · waist-us'), findsNothing);
      expect(find.text('36 · waist-us'), findsNothing);
      await press(t, '32 · waist-us');
      await press(t, 'Use measurements');
      await t.tap(find.text('Start'));
      await t.pump();
      camera.signal.value = CaptureSignal.failed;
      await t.pumpAndSettle();
      expect(camera.closed, isTrue);
      expect(find.text('Try again'), findsOneWidget);
      await press(t, 'Continue without photos');
      expect(observations(store), [
        {
          'source': 'label',
          'dimension': 'waist',
          'size_label': '32',
          'size_system': 'waist-us',
        },
      ]);
    },
  );
  testWidgets(
    'bad decimals cannot submit and skip clears saved input at large text',
    (t) async {
      final store = Sample();
      await open(t, store, scale: 1.6);
      await press(t, 'Add measurements');
      await t.ensureVisible(find.text('cm').first);
      await t.tap(find.text('cm').first);
      for (final value in [
        '0',
        '-12',
        'NaN',
        '1e2',
        '12.1234',
        '12 cm',
        '32,1.2',
      ]) {
        await t.enterText(chest, value);
        await press(t, 'Use measurements');
        expect(chest, findsOneWidget);
        expect(find.textContaining('positive number'), findsOneWidget);
      }
      await t.enterText(chest, '98');
      await press(t, 'Use measurements');
      await press(t, 'Edit measurements');
      expect(find.text('98'), findsOneWidget);
      await press(t, 'Skip measurements');
      await press(t, 'Continue without photos');
      expect(observations(store), isEmpty);
    },
  );
  testWidgets('unusable label cannot suppress manual waist input', (t) async {
    final store = Sample();
    await open(t, store, type: 'trousers', trouserLabel: '32 ');
    await press(t, 'Add measurements');
    expect(find.text('Trouser label'), findsNothing);
    await t.enterText(waist, '81.28');
    await t.tap(find.text('cm').last);
    await press(t, 'Use measurements');
    await press(t, 'Continue without photos');
    expect(observations(store), [
      {'dimension': 'waist', 'source': 'manual', 'amount': 81.28, 'unit': 'cm'},
    ]);
  });

  testWidgets('shirt keeps the applied chest value after cancelling edits', (
    t,
  ) async {
    final store = Sample();
    final phone = await open(t, store, type: 'shirt');
    await press(t, 'Add measurements');
    await t.enterText(chest, '97');
    await t.tap(find.text('cm').first);
    await press(t, 'Use measurements');
    await press(t, 'Edit measurements');
    await t.enterText(chest, '103');
    await t.tap(find.byTooltip('Cancel changes'));
    await t.pumpAndSettle();
    await press(t, 'Continue without photos');
    expect(phone.page, PhonePage.choice);
    expect(observations(store), [
      {'dimension': 'chest', 'source': 'manual', 'amount': 97, 'unit': 'cm'},
    ]);
  });
  testWidgets('successful camera cannot replace manual input', (t) async {
    final store = Sample();
    final camera = Camera();
    await open(t, store, camera: camera);
    await press(t, 'Add measurements');
    await t.enterText(chest, '99');
    await t.tap(find.text('cm').first);
    await press(t, 'Use measurements');
    await t.tap(find.text('Start'));
    await t.pump(const Duration(seconds: 3));
    await t.pumpAndSettle();
    expect(camera.shots, [false]);
    expect(observations(store), [
      {'dimension': 'chest', 'source': 'manual', 'amount': 99, 'unit': 'cm'},
    ]);
  });
  testWidgets('leaving a selection or backgrounding drops the editor', (
    t,
  ) async {
    final store = Sample();
    final phone = await open(t, store);
    await press(t, 'Add measurements');
    await t.enterText(waist, '88');
    await phone.back();
    await t.pumpAndSettle();
    await phone.select('full_set');
    await t.pumpAndSettle();
    await press(t, 'Add measurements');
    expect(find.text('88'), findsNothing);
    await t.enterText(waist, '91');
    phone.didChangeAppLifecycleState(AppLifecycleState.paused);
    await t.pumpAndSettle();
    expect(waist, findsNothing);
    expect(find.text('91'), findsNothing);
    expect(
      store.device.paths.any((p) => p.endsWith('/recommendations')),
      isFalse,
    );
  });
}
