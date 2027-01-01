import 'dart:async';
import 'dart:convert';

import 'package:fashionvision_mobile/fitting.dart';
import 'package:fashionvision_mobile/main.dart';
import 'package:fashionvision_mobile/store_session.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';

const _channel = MethodChannel('ai.fashionvision.store/installation');
final _spki = base64.encode(<int>[
  0x30,
  0x59,
  0x30,
  0x13,
  0x06,
  0x07,
  0x2a,
  0x86,
  0x48,
  0xce,
  0x3d,
  0x02,
  0x01,
  0x06,
  0x08,
  0x2a,
  0x86,
  0x48,
  0xce,
  0x3d,
  0x03,
  0x01,
  0x07,
  0x03,
  0x42,
  0x00,
  0x04,
  ...List<int>.filled(64, 7),
]);
final _chal = base64.encode(List<int>.filled(32, 9));
final _der = base64.encode(<int>[
  0x30,
  0x44,
  0x02,
  0x20,
  ...List<int>.filled(32, 3),
  0x02,
  0x20,
  ...List<int>.filled(32, 5),
]);
String _tok(String c) => c * 43;
String _iso(DateTime d) => d.toUtc().toIso8601String();

class _Call {
  _Call(this.bearer, this.path, this.body, this.key);
  final String bearer;
  final String path;
  final Json? body;
  final String? key;
}

class _Net {
  final calls = <_Call>[];
  final replies = <Object>[];
  DeviceTransport make(Uri origin, String bearer) => _Wire(this, bearer);
}

class _Wire implements DeviceTransport {
  _Wire(this.net, this.bearer);
  final _Net net;
  final String bearer;
  @override
  Future<Json> send(String path, {Json? body, String? key}) async {
    net.calls.add(_Call(bearer, path, body, key));
    final r = net.replies.removeAt(0);
    if (r is Completer<Json>) return r.future;
    if (r is Exception) throw r;
    return r as Json;
  }

  @override
  void close() {}
}

late _Net net;
late List<MethodCall> native;
late DateTime clock;

StoreSessions boot(
  WidgetTester t, {
  Future<bool> Function(String, String, bool)? revoke,
  Future<void> Function(OwnerProof, String)? abandon,
}) {
  net = _Net();
  native = <MethodCall>[];
  clock = DateTime.utc(2026, 1, 1, 9);
  t.binding.defaultBinaryMessenger.setMockMethodCallHandler(_channel, (
    c,
  ) async {
    native.add(c);
    if (c.method == 'create') return _spki;
    if (c.method == 'sign') return _der;
    return null;
  });
  return StoreSessions(
    origin: Uri.parse('https://store.example'),
    authenticate: (e, p) async =>
        (storeId: '3f2a1b4c-5d6e-4f7a-8b9c-0d1e2f3a4b5c', jwt: _tok('J')),
    revoke: revoke ?? (s, d, c) async => true,
    abandon: abandon,
    transport: net.make,
    now: () => clock,
  );
}

Json _grant(String token, DateTime exp) => <String, Object?>{
  'device_id': '9e8d7c6b-5a4f-4321-9abc-def012345678',
  'store_id': '3f2a1b4c-5d6e-4f7a-8b9c-0d1e2f3a4b5c',
  'access_token': token,
  'token_type': 'bearer',
  'expires_at': _iso(exp),
};

Json _window(Duration left) => <String, Object?>{
  'challenge': _chal,
  'expires_at': _iso(clock.add(left)),
};

Future<StoreGrant> enrol(StoreSessions s) async {
  net.replies.addAll(<Object>[
    _window(const Duration(minutes: 2)),
    _grant(_tok('D'), clock.add(const Duration(minutes: 15))),
  ]);
  return (await s.enrol('owner@store.test', 'pw'))!;
}

void main() {
  final locked = throwsA(
    isA<ApiFailure>().having((e) => e.status, 'status', 401),
  );

  testWidgets('enrol wires key and challenge, device bearer separate', (
    t,
  ) async {
    final g = await enrol(boot(t));
    expect(native.first.method, 'create');
    expect(net.calls[0].bearer, _tok('J'));
    expect(net.calls[0].path, '/v2/devices/challenge');
    expect(net.calls[0].body, <String, Object?>{
      'store_id': '3f2a1b4c-5d6e-4f7a-8b9c-0d1e2f3a4b5c',
      'public_key': _spki,
    });
    expect(native[1].method, 'sign');
    expect(native[1].arguments, <String, Object?>{
      'public_key': _spki,
      'challenge': _chal,
    });
    expect(net.calls[1].path, '/v2/devices/enrol');
    expect(net.calls[1].body, <String, Object?>{
      'store_id': '3f2a1b4c-5d6e-4f7a-8b9c-0d1e2f3a4b5c',
      'public_key': _spki,
      'signature': _der,
    });
    expect(net.calls[1].key, net.calls[0].key);
    net.replies.add(<String, Object?>{'ok': 1});
    await g.send('/v1/catalogue');
    expect(net.calls[2].bearer, _tok('D'));
    g.close();
  });

  testWidgets('concurrent sends near expiry rotate once, serialized', (
    t,
  ) async {
    final g = await enrol(boot(t));
    clock = clock.add(const Duration(minutes: 13, seconds: 40));
    net.replies.addAll(<Object>[
      _window(const Duration(seconds: 80)),
      _grant(_tok('E'), clock.add(const Duration(minutes: 15))),
      <String, Object?>{'a': 1},
      <String, Object?>{'b': 2},
    ]);
    final f1 = g.send('/v1/catalogue');
    final f2 = g.send('/v2/device/active-fitting');
    expect(await f1, <String, Object?>{'a': 1});
    expect(await f2, <String, Object?>{'b': 2});
    expect(net.calls.map((c) => c.path).skip(2).toList(), <String>[
      '/v2/devices/renew/challenge',
      '/v2/devices/renew',
      '/v1/catalogue',
      '/v2/device/active-fitting',
    ]);
    expect(net.calls[2].bearer, _tok('D'));
    expect(net.calls[2].body, <String, Object?>{'public_key': _spki});
    expect(net.calls[3].key, net.calls[2].key);
    expect(net.calls[4].bearer, _tok('E'));
    expect(net.calls[5].bearer, _tok('E'));
    g.close();
  });

  testWidgets('lost renewal retried identically once, never callers', (
    t,
  ) async {
    final g = await enrol(boot(t));
    clock = clock.add(const Duration(minutes: 14));
    net.replies.addAll(<Object>[
      _window(const Duration(minutes: 1)),
      const NetworkFailure(),
      _grant(_tok('E'), clock.add(const Duration(minutes: 15))),
      <String, Object?>{'ok': 1},
    ]);
    await g.send('/v1/catalogue');
    final renews = net.calls
        .where((c) => c.path == '/v2/devices/renew')
        .toList();
    expect(renews, hasLength(2));
    expect(renews[1].key, renews[0].key);
    expect(renews[1].bearer, renews[0].bearer);
    expect(renews[1].body, renews[0].body);
    net.replies.add(const NetworkFailure());
    final before = net.calls.length;
    await expectLater(g.send('/v1/catalogue'), throwsA(isA<NetworkFailure>()));
    expect(net.calls.length, before + 1);
    g.close();
  });

  testWidgets('renewal drift locks closed', (t) async {
    final g = await enrol(boot(t));
    clock = clock.add(const Duration(minutes: 14));
    net.replies.addAll(<Object>[
      _window(const Duration(minutes: 1)),
      _grant(_tok('E'), clock.subtract(const Duration(seconds: 1))),
    ]);
    await expectLater(g.send('/v1/catalogue'), locked);
    final before = net.calls.length;
    await expectLater(g.send('/v1/catalogue'), locked);
    expect(net.calls.length, before);
    g.close();
  });

  testWidgets('channel failure during renewal locks closed', (t) async {
    final g = await enrol(boot(t));
    t.binding.defaultBinaryMessenger.setMockMethodCallHandler(_channel, (
      c,
    ) async {
      throw PlatformException(code: 'sign');
    });
    clock = clock.add(const Duration(minutes: 14));
    net.replies.add(_window(const Duration(minutes: 1)));
    await expectLater(g.send('/v1/catalogue'), locked);
    await expectLater(g.send('/v1/catalogue'), locked);
    g.close();
  });

  testWidgets('hard expiry fires while idle, no timer rotation', (t) async {
    final g = await enrol(boot(t));
    var expired = false;
    (g as ExpiringGrant).onExpired(() => expired = true);
    clock = clock.add(const Duration(minutes: 14));
    await t.pump(const Duration(minutes: 14));
    expect(net.calls, hasLength(2));
    expect(expired, isFalse);
    clock = clock.add(const Duration(minutes: 1));
    await t.pump(const Duration(minutes: 1));
    expect(expired, isTrue);
    await expectLater(g.send('/v1/catalogue'), locked);
    expect(net.calls, hasLength(2));
    g.close();
  });

  testWidgets('close during renewal never reopens', (t) async {
    final g = await enrol(boot(t));
    clock = clock.add(const Duration(minutes: 14));
    final stale = Completer<Json>();
    net.replies.addAll(<Object>[_window(const Duration(minutes: 1)), stale]);
    final f = g.send('/v1/catalogue');
    await t.pump();
    g.close();
    stale.complete(_grant(_tok('E'), clock.add(const Duration(minutes: 15))));
    await expectLater(f, locked);
    final before = net.calls.length;
    await expectLater(g.send('/v1/catalogue'), locked);
    expect(net.calls.length, before);
  });

  testWidgets('confirm cancel keeps grant, revoke paths distinct', (t) async {
    final log = <(String, String, bool)>[];
    var allow = false;
    final s = boot(
      t,
      revoke: (st, d, c) async {
        log.add((st, d, c));
        return allow;
      },
    );
    final g = await enrol(s);
    expect(await g.confirmAndRevoke(), isFalse);
    expect(log.single, (
      '3f2a1b4c-5d6e-4f7a-8b9c-0d1e2f3a4b5c',
      '9e8d7c6b-5a4f-4321-9abc-def012345678',
      true,
    ));
    net.replies.add(<String, Object?>{'ok': 1});
    await g.send('/v1/catalogue');
    allow = true;
    expect(await g.confirmAndRevoke(), isTrue);
    expect(native.last.method, 'discard');
    expect(native.last.arguments, <String, Object?>{'public_key': _spki});
    await expectLater(g.send('/v1/catalogue'), locked);
    final g2 = await enrol(s);
    await g2.revoke();
    expect(log.last, (
      '3f2a1b4c-5d6e-4f7a-8b9c-0d1e2f3a4b5c',
      '9e8d7c6b-5a4f-4321-9abc-def012345678',
      false,
    ));
    g2.close();
  });

  testWidgets('closed grant reports no confirmed sign out', (t) async {
    final log = <(String, String, bool)>[];
    final g = await enrol(
      boot(
        t,
        revoke: (st, d, c) async {
          log.add((st, d, c));
          return true;
        },
      ),
    );
    g.close();
    await expectLater(g.confirmAndRevoke(), locked);
    expect(log, isEmpty);
    expect(net.calls, hasLength(2));
    await expectLater(g.send('/v1/catalogue'), locked);
    expect(net.calls, hasLength(2));
  });

  testWidgets('expiry crossed before the timer denies a confirmed sign out', (
    t,
  ) async {
    final log = <(String, String, bool)>[];
    final g = await enrol(
      boot(
        t,
        revoke: (st, d, c) async {
          log.add((st, d, c));
          return true;
        },
      ),
    );
    var expired = false;
    (g as ExpiringGrant).onExpired(() => expired = true);
    clock = clock.add(const Duration(minutes: 16));
    await expectLater(g.confirmAndRevoke(), locked);
    expect(expired, isTrue);
    expect(log, isEmpty);
    expect(net.calls, hasLength(2));
    await expectLater(g.send('/v1/catalogue'), locked);
    expect(net.calls, hasLength(2));
    expect(native.last.method, 'discard');
    g.close();
  });

  testWidgets('slow signing accepts grant timed from receipt', (t) async {
    final s = boot(t);
    t.binding.defaultBinaryMessenger.setMockMethodCallHandler(_channel, (
      c,
    ) async {
      native.add(c);
      if (c.method == 'create') return _spki;
      if (c.method == 'sign') {
        clock = clock.add(const Duration(seconds: 10));
        net.replies.add(
          _grant(_tok('D'), clock.add(const Duration(minutes: 15))),
        );
        return _der;
      }
      return null;
    });
    net.replies.add(_window(const Duration(minutes: 2)));
    final g = await s.enrol('owner@store.test', 'pw');
    expect(g, isNotNull);
    net.replies.add(<String, Object?>{'ok': 1});
    expect(await g!.send('/v1/catalogue'), <String, Object?>{'ok': 1});
    g.close();
  });

  testWidgets('slow renewal reply accepted with receipt-based TTL', (t) async {
    final g = await enrol(boot(t));
    clock = clock.add(const Duration(minutes: 13, seconds: 40));
    final slow = Completer<Json>();
    net.replies.addAll(<Object>[_window(const Duration(minutes: 1)), slow]);
    final f = g.send('/v1/catalogue');
    await t.pump();
    clock = clock.add(const Duration(seconds: 10));
    net.replies.add(<String, Object?>{'ok': 1});
    slow.complete(_grant(_tok('E'), clock.add(const Duration(minutes: 15))));
    expect(await f, <String, Object?>{'ok': 1});
    g.close();
  });

  testWidgets('expiry during rotation denies before timer ticks', (t) async {
    final g = await enrol(boot(t));
    clock = clock.add(const Duration(minutes: 14));
    final stale = Completer<Json>();
    net.replies.addAll(<Object>[_window(const Duration(minutes: 1)), stale]);
    final f = g.send('/v1/catalogue');
    await t.pump();
    clock = clock.add(const Duration(minutes: 2));
    stale.complete(_grant(_tok('E'), clock.add(const Duration(minutes: 15))));
    await expectLater(f, locked);
    final before = net.calls.length;
    await expectLater(g.send('/v1/catalogue'), locked);
    expect(net.calls.length, before);
    g.close();
  });

  testWidgets('expiry during signing never sends renew', (t) async {
    final g = await enrol(boot(t));
    t.binding.defaultBinaryMessenger.setMockMethodCallHandler(_channel, (
      c,
    ) async {
      if (c.method == 'sign') clock = clock.add(const Duration(minutes: 2));
      return _der;
    });
    clock = clock.add(const Duration(minutes: 14));
    net.replies.add(_window(const Duration(minutes: 1)));
    await expectLater(g.send('/v1/catalogue'), locked);
    expect(net.calls.where((c) => c.path == '/v2/devices/renew'), isEmpty);
    g.close();
  });

  testWidgets('close while ordinary request waiting denies stale reply', (
    t,
  ) async {
    final g = await enrol(boot(t));
    final stale = Completer<Json>();
    net.replies.add(stale);
    final f = g.send('/v1/catalogue');
    await t.pump();
    g.close();
    stale.complete(<String, Object?>{'secret': 1});
    await expectLater(f, locked);
  });

  testWidgets('abandoned setup proof discards, adoption releases it', (
    t,
  ) async {
    final log = <(String, String, bool)>[];
    final abandoned = <(String, String)>[];
    final s = boot(
      t,
      revoke: (st, d, c) async {
        log.add((st, d, c));
        return true;
      },
      abandon: (proof, device) async => abandoned.add((proof.jwt, device)),
    );
    final first = (await enrol(s)) as PendingGrant;
    expect(first.live, isTrue);
    await first.revoke();
    expect(abandoned.single, (
      _tok('J'),
      '9e8d7c6b-5a4f-4321-9abc-def012345678',
    ));
    expect(log, isEmpty);
    expect(first.live, isFalse);
    final adopted = (await enrol(s)) as PendingGrant;
    adopted.accepted();
    await adopted.revoke();
    // Nothing is left to discard the device with, so that path is gone.
    expect(abandoned, hasLength(1));
    expect(log.single.$3, isFalse);
  });

  testWidgets('a failed discard still closes the abandoned grant', (t) async {
    final s = boot(
      t,
      abandon: (proof, device) async => throw const NetworkFailure(),
    );
    final g = await enrol(s);
    await g.revoke();
    await expectLater(g.send('/v1/catalogue'), locked);
  });

  testWidgets('missing or lax device identity rejects enrolment', (t) async {
    final s = boot(t);
    net.replies.addAll(<Object>[
      _window(const Duration(minutes: 2)),
      _grant(_tok('D'), clock.add(const Duration(minutes: 15)))
        ..remove('device_id'),
    ]);
    expect(await s.enrol('owner@store.test', 'pw'), isNull);
    expect(native.last.method, 'discard');
    net.replies.addAll(<Object>[
      _window(const Duration(minutes: 2)),
      _grant(_tok('D'), clock.add(const Duration(minutes: 15)))
        ..['device_id'] = '9E8D7C6B-5A4F-4321-9ABC-DEF012345678',
    ]);
    expect(await s.enrol('owner@store.test', 'pw'), isNull);
    expect(native.last.method, 'discard');
  });
}
