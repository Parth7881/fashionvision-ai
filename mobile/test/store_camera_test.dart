import 'dart:async';
import 'dart:typed_data';
import 'package:fashionvision_mobile/fitting.dart';
import 'package:fashionvision_mobile/store_phone.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'screens_test.dart' show Sample, mount;

void main() {
  const depth = bool.fromEnvironment('FV_STORE_DEPTH');
  const stamps = [5000000001, 5500000001, 7000000001, 7500000001];
  const name = 'fashionvision/store-camera';
  const station = '2000,2000,1,1,500';
  Map<String, Object> payload() => {
    if (depth) 'exposures_ns': Int64List.fromList(stamps),
    'station': station,
    'spans': Int32List.fromList([
      3600,
      3000,
      3600,
      3000,
      2600,
      2150,
      2600,
      2150,
    ]),
  };
  test('section transport rejects extras, drift and incomplete samples', () {
    for (final data in [
      {...payload(), 'label': 'M'},
      {
        ...payload(),
        'spans': [3600, 3000, 3600, 3000, 2600, 2150, 2600, 2220],
      },
      {
        ...payload(),
        'spans': [3600, 3000],
      },
      {...payload(), 'station': ''},
    ]) {
      expect(() => CameraSections.fromNative(data), throwsFormatException);
    }
  });

  test('four exposure ids required for independent depth', () {
    for (final ids in [
      null,
      [1, 2, 3],
      [1, 1, 3, 4],
      [3, 2, 4, 5],
      [0, 2, 3, 4],
      [1, 2, 26000000000, 26000000001],
    ]) {
      expect(
        () => CameraSections.fromNative({
          ...(payload()..remove('exposures_ns')),
          if (ids != null) 'exposures_ns': ids,
        }, requireDepth: true),
        throwsFormatException,
      );
    }
    expect(
      () => CameraSections.fromNative({
        ...payload(),
        'exposures_ns': [1, 2, 3, 4],
      }, requireDepth: false),
      throwsFormatException,
    );
  });

  for (final scenario in [
    'no survey',
    'complete',
    'back',
    'pause',
    'timeout',
    'invalid',
  ]) {
    testWidgets('Supervised store camera $scenario', (tester) async {
      final messenger = tester.binding.defaultBinaryMessenger;
      final answer = Completer<Map<String, Object>>();
      var captures = 0;
      var cancels = 0;
      messenger.setMockMethodCallHandler(const MethodChannel(name), (
        call,
      ) async {
        expect(call.method, 'prepare');
        if (scenario == 'no survey') throw PlatformException(code: 'station');
        return 'Survey checked';
      });
      messenger.setMockMethodCallHandler(SystemChannels.platform_views, (
        call,
      ) async {
        if (call.method == 'create') {
          final id = call.arguments['id'];
          messenger.setMockMethodCallHandler(MethodChannel('$name/$id'), (
            method,
          ) async {
            if (method.method == 'cancel') {
              cancels++;
              return null;
            }
            expect(method.method, 'capture');
            captures++;
            return answer.future;
          });
          return 1;
        }
        return null;
      });
      final sample = Sample();
      if (depth) {
        sample.device.cameraVersion = 'camera-depth-v2';
        sample.device.features['camera'] = 'registered';
      }
      sample.device.stock.add({
        ...sample.device.stock.first,
        'collection': 'men',
        'category': 'formal',
        'garment_type': 'shirt',
      });
      final phone = await mount(tester, sample, cameraTrial: true, demo: false);
      await phone.connect();
      phone.chooseCollection(Collection.men);
      phone.chooseCategory('formal');
      await phone.select('shirt');
      await tester.pumpAndSettle();
      expect(find.byType(TextField), findsNothing);
      final prepare = find.text('Check camera access');
      await tester.ensureVisible(prepare);
      await tester.tap(prepare);
      await tester.pumpAndSettle();
      expect(captures, 0);
      if (scenario == 'no survey') {
        expect(find.textContaining('Station unavailable'), findsOneWidget);
        expect(find.text('I consent and start'), findsNothing);
        await phone.back();
        await tester.pumpWidget(const SizedBox());
        return;
      }
      final start = find.text('I consent and start');
      await tester.ensureVisible(start);
      await tester.tap(start);
      await tester.pumpAndSettle();
      expect(captures, 1);
      if (scenario == 'back') await phone.back();
      if (scenario == 'pause')
        phone.didChangeAppLifecycleState(AppLifecycleState.paused);
      if (scenario == 'timeout') await tester.pump(const Duration(seconds: 61));
      answer.complete(
        scenario == 'invalid'
            ? {...payload(), 'spans': Int32List(8)}
            : payload(),
      );
      await tester.pumpAndSettle();
      final ranks = sample.device.requests.where(
        (r) => r.path.endsWith('recommendations'),
      );
      expect(cancels, 1);
      if (scenario == 'complete') {
        expect(phone.page, PhonePage.choice);
        if (depth) {
          expect(ranks.single.body!['source'], 'two_view_depth_v2');
          expect(ranks.single.body!['exposures_ns'], stamps);
        }
        expect(ranks.single.path, endsWith('/camera-recommendations'));
        expect(
          ranks.single.body!.keys,
          unorderedEquals([
            'revision',
            'source',
            'station',
            'front',
            'side',
            if (depth) 'exposures_ns',
          ]),
        );
        expect(ranks.single.body!['front'], [
          [3600, 3000],
          [3600, 3000],
        ]);
        expect(phone.fitting.results, isNull);
      } else {
        expect(ranks, isEmpty);
        if (scenario == 'invalid' || scenario == 'timeout') {
          expect(find.text('I consent and start'), findsNothing);
          expect(find.text('Check camera access'), findsOneWidget);
        }
      }
      await tester.pumpWidget(const SizedBox());
    });
  }
}
