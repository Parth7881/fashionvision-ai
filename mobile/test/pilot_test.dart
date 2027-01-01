import 'dart:async';
import 'dart:convert';

import 'package:fashionvision_mobile/fitting.dart';
import 'package:fashionvision_mobile/main.dart';
import 'package:fashionvision_mobile/pilot.dart';
import 'package:fashionvision_mobile/staff_sign_in.dart';
import 'package:fashionvision_mobile/store_session.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

const _channel = MethodChannel('ai.fashionvision.store/installation');
const _store = '3f2a1b4c-5d6e-4f7a-8b9c-0d1e2f3a4b5c';
const _other = '11112222-3333-4444-8555-666677778888';
const _device = '9e8d7c6b-5a4f-4321-9abc-def012345678';
const _staffUrl = 'https://auth.example';
const _apiUrl = 'https://api.example';
const _key = 'sb_publishable_abcdefgh12345678';
const _email = ValueKey('owner-logout-email');
const _password = ValueKey('owner-logout-password');
const _confirm = ValueKey('owner-logout-confirm');
const _cancel = ValueKey('owner-logout-cancel');
final _spki = base64.encode(<int>[0x30, ...List<int>.filled(90, 7)]);
final _chal = base64.encode(List<int>.filled(32, 9));
final _der = base64.encode(<int>[0x30, 0x44, ...List<int>.filled(68, 3)]);
final _jwt = 'J' * 43;
final _bearer = 'D' * 43;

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
  int open = 0;
  int closed = 0;
  DeviceTransport make(Uri origin, String bearer) => _Wire(this, bearer);
}

class _Wire implements DeviceTransport {
  _Wire(this.net, this.bearer) {
    net.open++;
  }
  final _Net net;
  final String bearer;

  @override
  Future<Json> send(String path, {Json? body, String? key}) async {
    net.calls.add(_Call(bearer, path, body, key));
    final reply = net.replies.removeAt(0);
    if (reply is Exception) throw reply;
    return reply as Json;
  }

  @override
  void close() => net.closed++;
}

/// Stands in for the real adapter: the chooser decides, exactly as it does
/// once memberships come back, and a single branch is never offered.
class _Owner {
  final String password = 'secret';
  final List<Branch> branches = <Branch>[
    (storeId: _store, name: 'Mall', role: 'owner'),
    (storeId: _other, name: 'Market', role: 'owner'),
  ];

  /// Set after adoption to answer for a branch this device is not enrolled
  /// for; setup itself must still succeed for the enrolled store.
  String? proofStore;
  int attempts = 0;

  Future<OwnerProof?> call(
    String email,
    String password,
    StoreChooser choose,
  ) async {
    attempts++;
    if (password != this.password) return null;
    final picked = proofStore ?? await choose(branches);
    if (picked == null || !branches.any((b) => b.storeId == picked)) {
      return null;
    }
    return (storeId: picked, jwt: _jwt);
  }
}

late _Net net;
late List<MethodCall> native;
late DateTime clock;

String _iso(Duration left) => clock.add(left).toUtc().toIso8601String();

Json _window() => <String, Object?>{
  'challenge': _chal,
  'expires_at': _iso(const Duration(minutes: 2)),
};

Json _grant() => <String, Object?>{
  'device_id': _device,
  'store_id': _store,
  'access_token': _bearer,
  'token_type': 'bearer',
  'expires_at': _iso(const Duration(minutes: 15)),
};

Json _receipt({String device = _device, bool revoked = true}) =>
    <String, Object?>{
      'revoked': revoked,
      'store_id': _store,
      'device_id': device,
    };

Future<StoreApp> boot(WidgetTester t, _Owner owner) async {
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
  addTearDown(
    () => t.binding.defaultBinaryMessenger.setMockMethodCallHandler(
      _channel,
      null,
    ),
  );
  t.view.devicePixelRatio = 1;
  t.view.physicalSize = const Size(390, 844);
  addTearDown(t.view.reset);
  t.binding.handleAppLifecycleStateChanged(AppLifecycleState.resumed);
  final app = pilotApp(
    staffUrl: _staffUrl,
    apiUrl: _apiUrl,
    publishableKey: _key,
    signIn: owner.call,
    transport: net.make,
    now: () => clock,
  );
  await t.pumpWidget(app);
  await t.pumpAndSettle();
  return app;
}

Future<StoreGrant> enrolDevice(StoreApp app) async {
  net.replies.addAll(<Object>[_window(), _grant()]);
  final grant = await app.enrolWithBranchChoice!(
    'owner@store.test',
    'secret',
    (branches) async => _store,
  );
  return grant!;
}

/// The adopted grant a shopper's session would be holding.
Future<PendingGrant> adopted(StoreApp app) async =>
    (await enrolDevice(app) as PendingGrant)..accepted();

Future<void> openPrompt(WidgetTester t) async {
  await t.pumpAndSettle();
  expect(find.byKey(_password), findsOneWidget);
}

Future<void> typeOwner(WidgetTester t, String password) async {
  await t.enterText(find.byKey(_email), 'owner@store.test');
  await t.enterText(find.byKey(_password), password);
  await t.tap(find.byKey(_confirm));
  await t.pumpAndSettle();
}

void main() {
  testWidgets('missing or malformed configuration stays locked', (t) async {
    final cases = <(String, String, String)>[
      ('', _apiUrl, _key),
      (_staffUrl, '', _key),
      (_staffUrl, _apiUrl, ''),
      (_staffUrl, _staffUrl, _key),
      ('http://auth.example', _apiUrl, _key),
      ('https://auth.example/auth/v1', _apiUrl, _key),
      ('https://user:pw@auth.example', _apiUrl, _key),
      (_staffUrl, _apiUrl, 'legacy-anon-key'),
    ];
    for (var i = 0; i < cases.length; i++) {
      final app = pilotApp(
        staffUrl: cases[i].$1,
        apiUrl: cases[i].$2,
        publishableKey: cases[i].$3,
      );
      expect(app.enrolWithBranchChoice, isNull, reason: 'case $i');
      expect(app.enrol, isNull, reason: 'case $i');
    }
    expect(
      pilotApp(
        staffUrl: _staffUrl,
        apiUrl: _apiUrl,
        publishableKey: _key,
      ).enrolWithBranchChoice,
      isNotNull,
    );
  });

  testWidgets('enrolment signs the challenge with the owner bearer', (t) async {
    final app = await boot(t, _Owner());
    final grant = await enrolDevice(app);
    expect(native.first.method, 'create');
    expect(net.calls[0].path, '/v2/devices/challenge');
    expect(net.calls[0].bearer, _jwt);
    expect(net.calls[0].body, <String, Object?>{
      'store_id': _store,
      'public_key': _spki,
    });
    expect(net.calls[1].path, '/v2/devices/enrol');
    expect(net.calls[1].body!['signature'], _der);
    net.replies.add(<String, Object?>{'ok': 1});
    await grant.send('/v1/catalogue');
    expect(net.calls[2].bearer, _bearer);
    grant.close();
  });

  testWidgets('an overlapping enrolment is refused', (t) async {
    final owner = _Owner();
    final app = await boot(t, owner);
    net.replies.addAll(<Object>[_window(), _grant()]);
    final gate = Completer<String?>();
    final first = app.enrolWithBranchChoice!(
      'owner@store.test',
      'secret',
      (branches) => gate.future,
    );
    await t.pump();
    final second = await app.enrolWithBranchChoice!(
      'owner@store.test',
      'secret',
      (branches) async => _store,
    );
    expect(second, isNull);
    expect(owner.attempts, 1);
    gate.complete(_store);
    final grant = await first;
    expect(grant, isNotNull);
    grant!.close();
  });

  testWidgets('an abandoned enrolment is discarded with the setup proof', (
    t,
  ) async {
    final app = await boot(t, _Owner());
    final grant = await enrolDevice(app);
    net.replies.add(_receipt());
    await grant.revoke();
    final logout = net.calls.last;
    expect(logout.path, '/v2/devices/$_device/owner-logout');
    expect(logout.bearer, _jwt);
    expect(logout.body, <String, Object?>{'store_id': _store});
    expect(logout.key, isNotNull);
    expect(net.closed, net.open, reason: 'a transport outlived the call');
    expect(find.byType(AlertDialog), findsNothing);
  });

  testWidgets('an adopted grant no longer holds the setup proof', (t) async {
    final app = await boot(t, _Owner());
    final grant = await adopted(app);
    final before = net.calls.length;
    await grant.revoke();
    expect(net.calls.length, before, reason: 'a late discard used the proof');
    expect(grant.live, isFalse);
  });

  testWidgets('a failed discard of an abandoned device stays local', (t) async {
    final app = await boot(t, _Owner());
    final grant = await enrolDevice(app);
    net.replies.add(const NetworkFailure());
    net.replies.add(const NetworkFailure());
    await grant.revoke();
    await expectLater(
      grant.send('/v1/catalogue'),
      throwsA(isA<ApiFailure>().having((e) => e.status, 'status', 401)),
    );
  });

  testWidgets('owner cancel leaves the device signed in', (t) async {
    final owner = _Owner();
    final app = await boot(t, owner);
    final grant = await adopted(app);
    final result = grant.confirmAndRevoke();
    await openPrompt(t);
    final before = net.calls.length;
    await t.tap(find.byKey(_cancel));
    await t.pumpAndSettle();
    expect(find.byType(AlertDialog), findsNothing);
    expect(await result, isFalse);
    expect(owner.attempts, 1, reason: 'only the enrolment ever signed in');
    expect(net.calls.length, before);
    net.replies.add(<String, Object?>{'ok': 1});
    expect(await grant.send('/v1/catalogue'), <String, Object?>{'ok': 1});
    grant.close();
  });

  testWidgets('wrong credentials offer a retry, then sign out', (t) async {
    final owner = _Owner();
    final app = await boot(t, owner);
    final grant = await adopted(app);
    final result = grant.confirmAndRevoke();
    await openPrompt(t);
    final before = net.calls.length;
    await typeOwner(t, 'wrong');
    expect(find.byKey(_password), findsOneWidget);
    expect(
      find.text('Those credentials do not open this store.'),
      findsOneWidget,
    );
    expect(net.calls.length, before);
    net.replies.add(_receipt());
    await typeOwner(t, 'secret');
    expect(await result, isTrue);
    expect(
      owner.attempts,
      3,
      reason: 'enrolment, the wrong try, then the right one',
    );
    final logout = net.calls.last;
    expect(logout.path, '/v2/devices/$_device/owner-logout');
    expect(logout.bearer, _jwt);
    expect(logout.body, <String, Object?>{'store_id': _store});
    expect(grant.live, isFalse);
    expect(net.closed, net.open, reason: 'a transport outlived the call');
  });

  testWidgets('an owner of another branch cannot sign this store out', (
    t,
  ) async {
    final owner = _Owner();
    final app = await boot(t, owner);
    final grant = await adopted(app);
    owner.proofStore = _other;
    final result = grant.confirmAndRevoke();
    await openPrompt(t);
    final before = net.calls.length;
    await typeOwner(t, 'secret');
    expect(
      find.text('Those credentials do not open this store.'),
      findsOneWidget,
    );
    expect(net.calls.length, before, reason: 'a mismatch reached the API');
    await t.tap(find.byKey(_cancel));
    await t.pumpAndSettle();
    expect(await result, isFalse);
    expect(grant.live, isTrue);
    grant.close();
  });

  testWidgets('a receipt for another device is never a sign out', (t) async {
    final app = await boot(t, _Owner());
    final grant = await adopted(app);
    final result = grant.confirmAndRevoke();
    final checked = expectLater(result, throwsA(isA<FormatException>()));
    await openPrompt(t);
    net.replies.add(_receipt(device: _other));
    await typeOwner(t, 'secret');
    await checked;
    // An uncertain logout locks rather than claiming a confirmed sign out.
    await expectLater(
      grant.send('/v1/catalogue'),
      throwsA(isA<ApiFailure>().having((e) => e.status, 'status', 401)),
    );
  });

  testWidgets('system Back leaves the prompt and the access alone', (t) async {
    final owner = _Owner();
    final app = await boot(t, owner);
    final grant = await adopted(app);
    final result = grant.confirmAndRevoke();
    await openPrompt(t);
    final before = net.calls.length;
    await t.binding.handlePopRoute();
    await t.pumpAndSettle();
    expect(find.byType(AlertDialog), findsNothing);
    expect(await result, isFalse);
    expect(owner.attempts, 1, reason: 'the prompt never re-authenticated');
    expect(net.calls.length, before);
    expect(grant.live, isTrue);
    grant.close();
  });

  testWidgets('leaving the foreground abandons the prompt', (t) async {
    final app = await boot(t, _Owner());
    final grant = await adopted(app);
    final result = grant.confirmAndRevoke();
    await openPrompt(t);
    await t.enterText(find.byKey(_password), 'secret');
    final before = net.calls.length;
    t.binding.handleAppLifecycleStateChanged(AppLifecycleState.inactive);
    await t.pumpAndSettle();
    expect(find.byType(AlertDialog), findsNothing);
    expect(await result, isFalse);
    expect(net.calls.length, before);
    expect(grant.live, isTrue);
    grant.close();
  });

  testWidgets('expiry while prompting dismisses and revokes nothing', (
    t,
  ) async {
    final app = await boot(t, _Owner());
    final grant = await adopted(app);
    final result = grant.confirmAndRevoke();
    await openPrompt(t);
    final before = net.calls.length;
    clock = clock.add(const Duration(minutes: 16));
    await t.pump(const Duration(minutes: 16));
    await t.pumpAndSettle();
    expect(find.byType(AlertDialog), findsNothing);
    expect(await result, isFalse);
    expect(net.calls.length, before);
    expect(grant.live, isFalse);
  });
}
