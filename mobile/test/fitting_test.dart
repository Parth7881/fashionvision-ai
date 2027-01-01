import 'package:fashionvision_mobile/fitting.dart';
import 'package:fashionvision_mobile/store_phone.dart';
import 'package:flutter/widgets.dart';
import 'package:flutter_test/flutter_test.dart';

import 'device_stub.dart';

void main() {
  late DeviceStub stub;
  late FittingCoordinator flow;
  late List<Phase> seen;

  setUp(() {
    stub = DeviceStub();
    seen = [];
    flow = FittingCoordinator(
      stub,
      now: () => now,
      onChange: () => seen.add(flow.phase),
    );
  });
  tearDown(() => flow.dispose());
  test(
    'features fail closed across disconnects and legacy v2 reconnects',
    () async {
      final enabled = FittingCoordinator(stub, previews: true, paired: true);
      addTearDown(enabled.dispose);
      await enabled.connect();
      expect(enabled.previews && enabled.paired && enabled.allowsOutfits, true);
      expect(enabled.cameraSupported(depth: false), true);
      expect(enabled.cameraSupported(depth: true), false);
      await enabled.background();
      expect(enabled.previews, false);
      stub.featureError = 404;
      await enabled.connect();
      expect(enabled.phase, Phase.home);
      expect(
        enabled.previews ||
            enabled.paired ||
            enabled.allowsOutfits ||
            enabled.cameraSupported(),
        false,
      );
      await enabled.begin(shirt);
      await enabled.rank();
      expect(enabled.phase, Phase.choice);
    },
  );
  test(
    'incompatible version, forbidden or unavailable capability cannot unlock',
    () async {
      stub.features['fitting_version'] = 3;
      await flow.connect();
      expect(flow.issue, Issue.invalidResponse);
      stub.featureError = 503;
      await flow.connect();
      expect(flow.issue, Issue.service);
      stub.featureError = 403;
      await flow.connect();
      expect(flow.phase, Phase.locked);
      expect(stub.paths, isNot(contains('/v1/catalogue')));
    },
  );
  test('build flags bound negotiated features', () async {
    await flow.connect();
    expect(flow.previews || flow.paired, false);
    expect(flow.allowsOutfits, true);
  });

  Future<void> ranked() async {
    await flow.connect();
    await flow.begin(shirt);
    await flow.rank(Inputs(waist: WaistLabel('32', 'waist-us')));
  }

  test(
    'a camera reading is single-use across fittings even after HTTP retry',
    () async {
      final reading = CameraSections.fromNative({
        'station': '2000,2000,1,1,500',
        'spans': [3600, 3000, 3600, 3000, 2600, 2150, 2600, 2150],
      });
      await flow.connect();
      await flow.begin(shirt);
      stub.loseAfterCommit = 'camera-recommendations';
      await flow.rankCamera(reading);
      expect(flow.phase, Phase.choice);
      final sent = stub.requests.where(
        (r) => r.path.endsWith('/camera-recommendations'),
      );
      expect(sent.length, 2);
      expect(sent.first.key, sent.last.key);
      await flow.finish();
      await flow.begin(shirt);
      expect(flow.phase, Phase.input);
      await flow.rankCamera(reading);
      expect(flow.issue, Issue.invalidResponse);
      expect(sent.length, 2);
      expect(flow.results, isNull);
    },
  );

  for (final version in ['camera-depth-v2', 'camera-chart-v1']) {
    test(
      'registered store capture requires the depth response $version',
      () async {
        stub.features['camera'] = 'registered';
        stub.cameraVersion = version;
        await flow.connect();
        await flow.begin(shirt);
        final reading = CameraSections.fromNative({
          'station': '2040,1820,1,12,500',
          'spans': [4050, 3355, 4050, 3350, 2905, 2415, 2905, 2415],
          'exposures_ns': [5000000001, 5500000001, 7000000001, 7500000001],
        }, requireDepth: true);
        await flow.rankCamera(reading);
        final body = stub.requests.last.body!;
        expect(body['source'], 'two_view_depth_v2');
        expect(body['exposures_ns'], [
          5000000001,
          5500000001,
          7000000001,
          7500000001,
        ]);
        expect(
          body.keys,
          unorderedEquals([
            'revision',
            'source',
            'station',
            'front',
            'side',
            'exposures_ns',
          ]),
        );
        if (version == 'camera-chart-v1') {
          expect(flow.issue, Issue.invalidResponse);
          expect(flow.summary, isNull);
        } else {
          expect(flow.phase, Phase.choice);
          await flow.showOnPhone();
          expect(flow.results!.camera, isTrue);
        }
      },
    );
  }
  for (final version in ['camera-depth-v2', 'camera-depth-unknown']) {
    test('camera response and display contract for $version', () async {
      stub.cameraVersion = version;
      await flow.connect();
      await flow.begin(shirt);
      await flow.rankCamera(
        CameraSections.fromNative({
          'station': '2040,1820,1,12,500',
          'spans': [4050, 3355, 4050, 3350, 2905, 2415, 2905, 2415],
        }),
      );
      expect(flow.results, isNull);
      if (version == 'camera-depth-unknown') {
        expect(flow.issue, Issue.invalidResponse);
        return;
      }
      expect(flow.phase, Phase.choice);
      await flow.showOnPhone();
      expect(flow.results!.camera, isTrue);
      stub.cameraVersion = 'camera-chart-v1';
      await flow.refreshStock();
      expect(flow.results, isNull);
      expect(flow.issue, Issue.invalidResponse);
    });
  }

  test('locked initially, no selections until device authorization', () async {
    await flow.begin(shirt);
    expect(stub.paths, isEmpty);
    stub.deny = true;
    await flow.connect();
    expect(flow.phase, Phase.locked);
    expect(flow.issue, Issue.denied);
    expect(flow.catalogue, isNull);
  });

  test('No never downloads results or calls a legacy QR operation', () async {
    await ranked();
    expect(flow.summary?.count, 1);
    await flow.privateOnly();
    expect(flow.phase, Phase.privatePlaceholder);
    expect(flow.results, isNull);
    expect(flow.summary, isNull);
    expect(
      stub.paths.where((p) => p.contains('shortlist') || p.contains('handoff')),
      isEmpty,
    );
    expect(stub.allowed, isFalse);
    expect(stub.paths.where((p) => p.startsWith('/v1/')), ['/v1/catalogue']);
  });

  test(
    'fresh selection, lost response and duplicate taps keep a single write identity',
    () async {
      await flow.connect();
      stub.loseAfterCommit = 'fittings';
      await Future.wait([flow.begin(shirt), flow.begin(shirt)]);
      expect(flow.phase, Phase.input);
      stub.loseAfterCommit = 'recommendations';
      await Future.wait([flow.rank(), flow.rank()]);
      stub.loseAfterCommit = 'revise';
      await flow.revise(pant);
      expect(stub.revision, 2);
      expect(flow.phase, Phase.input);
      stub.loseAfterCommit = 'finish';
      await flow.finish();
      expect(flow.phase, Phase.home);
      final writes = stub.requests.where((r) => r.body != null).toList();
      expect(writes.length, 8);
      expect(writes.map((r) => r.key).toSet().length, 4);
      for (var i = 0; i < writes.length; i += 2) {
        expect(
          writes[i].key,
          matches(
            RegExp(
              r'^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$',
            ),
          ),
        );
        expect(writes[i], writes[i + 1]);
      }
    },
  );

  test(
    'label, measured waist and missing waist have distinct payloads',
    () async {
      await ranked();
      await flow.revise(pant);
      await flow.rank(Inputs(waist: Measurement(32, Unit.inches)));
      await flow.revise(shirt);
      await flow.rank();
      final calls = stub.requests
          .where((r) => r.path.endsWith('/recommendations'))
          .toList();
      expect(calls[0].body!['observations'], [
        {
          'dimension': 'waist',
          'source': 'label',
          'size_label': '32',
          'size_system': 'waist-us',
        },
      ]);
      expect(calls[1].body!['observations'], [
        {'dimension': 'waist', 'source': 'manual', 'amount': 32, 'unit': 'in'},
      ]);
      expect(calls[2].body!['observations'], isEmpty);
      expect(() => Measurement(double.nan, Unit.cm), throwsFormatException);
      expect(() => Measurement(-1, Unit.cm), throwsFormatException);
    },
  );

  for (final scenario in [
    'skipped',
    'wrong dimension',
    'camera',
    'wrong label',
    'wrong system',
    'stale refresh',
  ]) {
    test('reject unsupported size evidence: $scenario', () async {
      await flow.connect();
      await flow.begin(shirt);
      final label =
          scenario.startsWith('wrong ') && scenario != 'wrong dimension';
      await flow.rank(
        label
            ? Inputs(waist: WaistLabel('32', 'waist-us'))
            : scenario == 'camera'
            ? Inputs(chest: Measurement(98, Unit.cm))
            : scenario == 'wrong dimension'
            ? Inputs(waist: Measurement(80, Unit.cm))
            : const Inputs(),
      );
      if (scenario == 'stale refresh') {
        await flow.showOnPhone();
        expect(flow.results, isNotNull);
      }
      stub.pieceOverride = {
        'garment_type': label ? 'trousers' : 'shirt',
        'size_label': scenario == 'wrong label' ? '34' : '32',
        'size_system': scenario == 'wrong system' ? 'eu' : 'waist-us',
        'recommended_size': scenario == 'wrong label' ? '34' : '32',
        'reason': label
            ? 'requested_label'
            : scenario == 'camera'
            ? 'camera_estimate'
            : 'within_body_range',
        'fit_status': label ? 'label_match' : 'chart_match',
      };
      if (scenario == 'stale refresh') {
        await flow.refreshStock();
      } else {
        await flow.showOnPhone();
      }
      expect(flow.issue, Issue.invalidResponse);
      expect(flow.results, isNull);
      expect(flow.phase, Phase.blocked);
    });
  }

  test('a private choice supersedes a pending chart check', () async {
    await ranked();
    await flow.showOnPhone();
    stub.pause('shortlist');
    final check = flow.recheckDetails();
    await stub.waiting!.future;
    final hide = flow.privateOnly();
    expect(flow.results, isNull);
    stub.release!.complete();
    await Future.wait([check, hide]);
    expect(flow.phase, Phase.privatePlaceholder);
    expect(flow.results, isNull);
    final count = stub.paths.length;
    await flow.recheckDetails();
    expect(stub.paths.length, count);
  });

  test('a failed chart check hides the previous recommendation', () async {
    stub.pieceOverride = {
      'fit_status': 'chart_match',
      'reason': 'within_body_range',
      'recommended_size': 'M',
    };
    await flow.connect();
    await flow.begin(shirt);
    await flow.rank(Inputs(chest: Measurement(98, Unit.cm)));
    await flow.showOnPhone();
    expect(flow.results!.looks.single.items.single.recommendedSize, 'M');
    stub.offline = true;
    await flow.recheckDetails();
    expect(flow.results, isNull);
    expect(flow.issue, Issue.offline);
    expect(flow.phase, Phase.blocked);
  });

  for (final manual in [true, false]) {
    test('Stock cannot roll back between reads, manual=$manual', () async {
      await ranked();
      await flow.showOnPhone();
      stub.stockRevision = 8;
      await flow.recheckDetails();
      expect(flow.results!.currentStockRevision, 8);
      stub.stockRevision = 7;
      await (manual ? flow.refreshStock() : flow.recheckDetails());
      expect(flow.issue, Issue.invalidResponse);
      expect(flow.results, isNull);
    });
  }

  test('a chart check cannot substitute another edition', () async {
    await ranked();
    await flow.showOnPhone();
    stub.pieceOverride = {'revision': 2};
    await flow.recheckDetails();
    expect(flow.issue, Issue.invalidResponse);
    expect(flow.results, isNull);
  });

  test('empty summary stays private', () async {
    stub.count = 0;
    await ranked();
    await flow.showOnPhone();
    expect(flow.phase, Phase.empty);
    expect(flow.summary?.emptyReason, 'no_eligible_stock');
    expect(stub.display, 0);
  });

  for (final action in ['display-choice', 'shortlist']) {
    test('No during $action cannot flash stale results', () async {
      await ranked();
      stub.pause(action);
      final yes = flow.showOnPhone();
      await stub.waiting!.future;
      final hide = flow.privateOnly();
      expect(flow.phase, Phase.revoking);
      expect(flow.results, isNull);
      stub.release!.complete();
      await Future.wait([yes, hide]);
      expect(flow.phase, Phase.privatePlaceholder);
      expect(stub.allowed, isFalse);
      expect(seen, isNot(contains(Phase.shared)));
      if (action == 'display-choice') {
        expect(stub.paths.where((p) => p.contains('shortlist')), isEmpty);
      }
    });
  }

  test('lost Yes is never replayed, next connect closes the orphan', () async {
    await ranked();
    stub.loseAfterCommit = 'display-choice';
    await flow.showOnPhone();
    expect(stub.display, 1);
    expect(flow.phase, Phase.blocked);
    expect(flow.results, isNull);
    await flow.connect();
    expect(stub.revision, 0);
    expect(flow.phase, Phase.home);
  });

  test(
    'Back hides details now, resolves a conflicting No, then allows a fresh Yes',
    () async {
      await ranked();
      await flow.showOnPhone();
      expect(flow.results!.looks.single.items.single.recommendedSize, isNull);
      stub.conflictOnNo = true;
      final back = flow.backToChoice();
      expect(flow.results, isNull);
      await back;
      expect(flow.phase, Phase.choice);
      expect(stub.allowed, isFalse);
      await flow.showOnPhone();
      expect(flow.phase, Phase.shared);
      expect(stub.paths.last, '$path/shortlist?revision=1&display_version=4');
    },
  );

  test('offline Finish blocks the next shopper until reconciliation', () async {
    await ranked();
    await flow.showOnPhone();
    stub.offline = true;
    final close = flow.finish();
    expect(flow.results, isNull);
    await close;
    expect(flow.phase, Phase.blocked);
    await flow.begin(pant);
    expect(stub.paths.where((p) => p == '/v2/fittings').length, 1);
    stub.offline = false;
    await flow.connect();
    expect(flow.phase, Phase.home);
    expect(stub.revision, 0);
    expect(flow.summary, isNull);
  });

  test(
    'wrong display version and malformed active response fail closed',
    () async {
      await ranked();
      stub.malformed = true;
      await flow.showOnPhone();
      expect(flow.phase, Phase.blocked);
      expect(flow.results, isNull);
      stub.missingState = true;
      await flow.connect();
      expect(flow.phase, Phase.blocked);
      expect(flow.issue, Issue.invalidResponse);
    },
  );

  test(
    'process restart closes the old shopper without fetching results',
    () async {
      await ranked();
      await flow.showOnPhone();
      flow.dispose();
      stub.requests.clear();
      flow = FittingCoordinator(stub, now: () => now);
      await flow.connect();
      expect(stub.paths, [
        '/v2/device/active-fitting',
        '$path/finish',
        '/v2/device/active-fitting',
        '/v3/capabilities',
        '/v1/catalogue',
      ]);
      expect(flow.results, isNull);
      expect(flow.phase, Phase.home);
    },
  );

  test(
    'Finish while creation is pending closes the eventual server visit',
    () async {
      await flow.connect();
      stub.pause('fittings');
      final sending = flow.begin(shirt);
      await stub.waiting!.future;
      final finish = flow.finish();
      stub.release!.complete();
      await Future.wait([sending, finish]);
      expect(stub.revision, 0);
      expect(flow.phase, Phase.home);
      expect(seen, isNot(contains(Phase.input)));
    },
  );

  test(
    'loss of device authorization while showing results locks the phone',
    () async {
      await ranked();
      await flow.showOnPhone();
      stub.deny = true;
      await flow.refreshStock();
      expect(flow.phase, Phase.locked);
      expect(flow.results, isNull);
      expect(flow.catalogue, isNull);
    },
  );

  test(
    'offline revocation clears details and reconnect closes server access',
    () async {
      await ranked();
      await flow.showOnPhone();
      stub.offline = true;
      final reply = flow.privateOnly();
      expect(flow.results, isNull);
      await reply;
      expect(flow.phase, Phase.blocked);
      expect(stub.allowed, isTrue);
      stub.offline = false;
      await flow.connect();
      expect(stub.allowed, isFalse);
      expect(stub.revision, 0);
      expect(flow.phase, Phase.home);
    },
  );

  test('non-loopback HTTP is rejected before any credentials are sent', () {
    expect(
      () => DeviceHttp(Uri.parse('http://store.invalid'), 'fake'),
      throwsFormatException,
    );
  });

  testWidgets(
    'clock timeout hides details without a new request from the user',
    (tester) async {
      // Construct the command queue in the test binding's clock zone.
      flow.dispose();
      flow = FittingCoordinator(stub, now: () => now);
      await ranked();
      await flow.showOnPhone();
      expect(flow.phase, Phase.shared);
      await tester.pump(const Duration(minutes: 2));
      expect(flow.results, isNull);
      expect(flow.phase, Phase.home);
      expect(stub.allowed, isFalse);
    },
  );

  testWidgets(
    'background during analysis and resume never restore the visitor',
    (tester) async {
      final phone = StorePhone(stub);
      addTearDown(phone.dispose);
      phone.didChangeAppLifecycleState(AppLifecycleState.resumed);
      await phone.connect();
      await phone.fitting.begin(shirt);
      stub.pause('recommendations');
      final pending = phone.fitting.rank();
      await stub.waiting!.future;
      phone.didChangeAppLifecycleState(AppLifecycleState.inactive);
      expect(phone.fitting.phase, Phase.closing);
      stub.release!.complete();
      await pending;
      await tester.pump();
      phone.didChangeAppLifecycleState(AppLifecycleState.resumed);
      expect(phone.fitting.phase, Phase.locked);
      expect(stub.revision, 0);
      expect(phone.fitting.summary, isNull);
    },
  );
}
