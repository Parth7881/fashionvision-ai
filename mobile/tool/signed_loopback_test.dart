/// One real store session against a local API, PostgreSQL and P-256 signer.
///
/// Deliberately outside the normal suite: it needs Python and a disposable
/// cluster. Run `flutter test tool/signed_loopback_test.dart` from mobile/.
/// Tokens never reach assertions, logs or disk; only milestones are printed.
library;

import 'dart:async';
import 'dart:convert';
import 'dart:io';
import 'dart:math';

import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import '../lib/fitting.dart';
import '../lib/store_phone.dart';
import '../lib/store_screens.dart';
import '../lib/store_session.dart';

part 'signed_ui.dart';

const _channel = MethodChannel('ai.fashionvision.store/installation');
const _prefix = 'FVSIGN1 ';
const _selection = {
  'collection': 'men',
  'category': 'formal',
  'requested_type': 'shirt',
};

void _note(String milestone) => stderr.writeln('[signed_loopback] $milestone');

String _uuid() {
  final random = Random.secure();
  final bytes = List<int>.generate(16, (_) => random.nextInt(256));
  bytes[6] = (bytes[6] & 0x0f) | 0x40;
  bytes[8] = (bytes[8] & 0x3f) | 0x80;
  final h = bytes.map((v) => v.toRadixString(16).padLeft(2, '0')).join();
  return '${h.substring(0, 8)}-${h.substring(8, 12)}-${h.substring(12, 16)}'
      '-${h.substring(16, 20)}-${h.substring(20)}';
}

/// Keeps the DER structure intact so the client accepts it and the server
/// must be the one to reject the possession proof.
String _corrupt(String signature) {
  final bytes = base64.decode(signature);
  bytes[bytes.length - 1] ^= 0x01;
  return base64.encode(bytes);
}

final class _Switch {
  bool on = false;
}

final class _Clock {
  Duration shift = Duration.zero;
  DateTime now() => DateTime.now().add(shift);
}

final class _Call {
  // The body is snapshotted on entry so later caller-side mutation of a
  // reused map cannot rewrite what was actually sent.
  _Call(this.path, this.bearer, this.key, Json? body)
    : body = body == null ? null : jsonDecode(jsonEncode(body)) as Json;
  final String path;
  final String bearer;
  final String? key;
  final Json? body;
  Json? response;
  int? status;
  bool dropped = false;
}

/// Real HTTP, plus the one lost reply the renewal contract has to survive.
final class _Recorder implements DeviceTransport {
  _Recorder(this._inner, this._bearer, this._log, this._drop);
  final DeviceTransport _inner;
  final String _bearer;
  final List<_Call> _log;
  final _Switch _drop;

  @override
  Future<Json> send(String path, {Json? body, String? key}) async {
    final entry = _Call(path, _bearer, key, body);
    _log.add(entry);
    try {
      final reply = await _inner.send(path, body: body, key: key);
      entry
        ..response = reply
        ..status = 200;
      if (path == '/v2/devices/renew' && _drop.on) {
        _drop.on = false;
        entry.dropped = true;
        // Committed on the server, never delivered to the client.
        throw const NetworkFailure();
      }
      return reply;
    } on ApiFailure catch (failure) {
      entry.status = failure.status;
      rethrow;
    }
  }

  @override
  void close() => _inner.close();
}

/// Real sockets, loopback only, and never the binding's fake 400 client.
final class _LoopbackOverrides extends HttpOverrides {
  @override
  HttpClient createHttpClient(SecurityContext? context) {
    final client = super.createHttpClient(context);
    client.connectionFactory = (uri, proxyHost, proxyPort) {
      if (uri.host != '127.0.0.1' || proxyHost != null) {
        throw const SocketException('Blocked a non-loopback connection');
      }
      return Socket.startConnect(InternetAddress.loopbackIPv4, uri.port);
    };
    return client;
  }
}

/// Private stdio channel to the Python fixture. Requests are serialized, so a
/// late discard reply can never be mistaken for the next answer.
final class _Fixture {
  _Fixture(this._child) {
    _out = _child.stdout
        .transform(utf8.decoder)
        .transform(const LineSplitter())
        .listen(_accept, onDone: () => _fail('fixture output ended'));
    _err = _child.stderr.listen((_) {});
    unawaited(_child.exitCode.then((_) => _fail('fixture exited')));
  }

  final Process _child;
  late final StreamSubscription<String> _out;
  late final StreamSubscription<List<int>> _err;
  final Map<int, Completer<Json>> _pending = {};
  final Completer<Json> _ready = Completer<Json>();
  Future<void> _tail = Future<void>.value();
  int _next = 0;
  bool stopped = false;

  static Future<_Fixture> start() async {
    if (!File('tool/signed_fixture.py').existsSync()) {
      fail('Run this check from the mobile package root');
    }
    final python =
        Platform.environment['FV_PYTHON'] ??
        (Platform.isWindows ? 'python' : 'python3');
    return _Fixture(
      await Process.start(python, const [
        '-B',
        '-u',
        'tool/signed_fixture.py',
      ], workingDirectory: Directory.current.path),
    );
  }

  Future<Json> get ready => _ready.future.timeout(const Duration(seconds: 150));

  void _accept(String line) {
    if (!line.startsWith(_prefix)) return;
    final data = jsonDecode(line.substring(_prefix.length)) as Json;
    if (data['event'] == 'ready') {
      if (!_ready.isCompleted) _ready.complete(data);
      return;
    }
    _pending.remove(data['id'])?.complete(data);
  }

  void _fail(String reason) {
    final waiting = List<Completer<Json>>.of(_pending.values);
    _pending.clear();
    if (!_ready.isCompleted) _ready.completeError(StateError(reason));
    for (final waiter in waiting) {
      waiter.completeError(StateError(reason));
    }
  }

  Future<Json> call(String op, [Json extra = const {}]) {
    final result = _tail.then((_) async {
      if (stopped) throw StateError('fixture stopped');
      final id = ++_next;
      final reply = Completer<Json>();
      _pending[id] = reply;
      _child.stdin.writeln(jsonEncode({'id': id, 'op': op, ...extra}));
      await _child.stdin.flush();
      final data = await reply.future.timeout(const Duration(seconds: 60));
      if (data['ok'] != true) {
        throw StateError('fixture refused $op: ${data['error']}');
      }
      return data;
    });
    _tail = result.then((_) {}, onError: (Object _) {});
    return result;
  }

  Future<void> stop() async {
    if (stopped) return;
    // Queued work (late discards) must reach the fixture before EOF.
    await _tail;
    stopped = true;
    try {
      await _child.stdin.close();
    } on Object {
      // Already gone.
    }
    var forced = false;
    final code = await _child.exitCode.timeout(
      const Duration(seconds: 45),
      onTimeout: () {
        forced = true;
        _child.kill();
        return _child.exitCode.timeout(
          const Duration(seconds: 15),
          onTimeout: () => -1,
        );
      },
    );
    await _out.cancel();
    await _err.cancel();
    _fail('fixture stopped');
    _note('fixture exit $code');
    if (forced) {
      fail('the fixture had to be terminated');
    }
    if (code != 0) {
      fail('the fixture exited with $code');
    }
  }
}

void _installSigner(
  TestWidgetsFlutterBinding binding,
  _Fixture fixture,
  _Switch tamper,
) {
  final messenger = binding.defaultBinaryMessenger;
  messenger.setMockMethodCallHandler(_channel, (call) async {
    try {
      switch (call.method) {
        case 'create':
          return (await fixture.call('create'))['public_key']! as String;
        case 'sign':
          final args = (call.arguments as Map).cast<String, Object?>();
          final reply = await fixture.call('sign', {
            'public_key': args['public_key'],
            'challenge': args['challenge'],
          });
          final signature = reply['signature']! as String;
          if (!tamper.on) return signature;
          tamper.on = false;
          return _corrupt(signature);
        case 'discard':
          if (fixture.stopped) return null;
          final args = (call.arguments as Map).cast<String, Object?>();
          await fixture.call('discard', {'public_key': args['public_key']});
          return null;
      }
      throw PlatformException(code: 'unimplemented');
    } on PlatformException {
      rethrow;
    } on Object {
      // The platform layer only ever reports a plain keystore failure.
      throw PlatformException(code: 'keystore');
    }
  });
  addTearDown(() => messenger.setMockMethodCallHandler(_channel, null));
}

void main() {
  final binding = TestWidgetsFlutterBinding.ensureInitialized();

  _registerUiTest(binding);

  test('real signed store session over loopback', () async {
    final log = <_Call>[];
    final drop = _Switch();
    final tamper = _Switch();
    final clock = _Clock();
    final localRevokes = <String>[];

    final fixture = await _Fixture.start();
    addTearDown(fixture.stop);

    _installSigner(binding, fixture, tamper);

    final ready = await fixture.ready;
    final storeId = ready['store_id']! as String;
    final owner = (storeId: storeId, jwt: ready['owner']! as String);
    final loopback = Uri.parse('http://127.0.0.1:${ready['port']! as int}');
    _note('fixture ready');

    await HttpOverrides.runWithHttpOverrides(() async {
      final sessions = StoreSessions(
        origin: Uri.parse('https://device.fv.test.invalid'),
        authenticate: (_, _) async => owner,
        revoke: (store, device, confirm) async {
          localRevokes.add(device);
          return true;
        },
        transport: (_, bearer) =>
            _Recorder(DeviceHttp(loopback, bearer), bearer, log, drop),
        now: clock.now,
      );

      tamper.on = true;
      expect(await sessions.enrol('', ''), isNull);
      expect(tamper.on, isFalse, reason: 'the signer was never called');
      final refused = log.where((c) => c.path == '/v2/devices/enrol').toList();
      expect(refused, hasLength(1));
      expect(refused.single.status, 401);
      log.clear();
      _note('tampered signature refused with 401');

      final grant = await sessions.enrol('', '');
      expect(grant, isNotNull, reason: 'real enrolment failed');
      final session = grant!;
      addTearDown(session.close);
      final enrolled = log.firstWhere((c) => c.path == '/v2/devices/enrol');
      expect(enrolled.status, 200);
      expect(enrolled.response!['store_id'], storeId);
      final deviceId = enrolled.response!['device_id']! as String;
      _note('enrolled');

      final catalogue = await session.send('/v1/catalogue');
      expect(catalogue['items'], isA<List<Object?>>());
      expect(
        (catalogue['items']! as List<Object?>).isNotEmpty,
        isTrue,
        reason: 'the catalogue has no items',
      );
      expect(catalogue.containsKey('stock_revision'), isTrue);

      // Use the enrolled pilot transport. The coordinator and service must
      // agree even after a revision without any manual or camera evidence.
      final flow = FittingCoordinator(session);
      addTearDown(flow.dispose);
      await flow.connect();
      final pair = Selection(Collection.men, 'formal', 'full_set');
      await flow.begin(pair);
      await flow.rank(
        Inputs(
          chest: Measurement(98, Unit.cm),
          waist: WaistLabel('32', 'waist-us'),
        ),
      );
      await flow.showOnPhone();
      expect(flow.phase, Phase.shared);
      final pieces = flow.results!.looks.single.items;
      expect(pieces.first.status, FitStatus.chartMatch);
      expect(pieces.first.recommendedSize, 'M');
      expect(pieces.last.status, FitStatus.labelMatch);
      expect(pieces.last.recommendedSize, '32');
      await flow.backToChoice();
      await flow.revise(pair);
      await flow.rank();
      await flow.showOnPhone();
      expect(flow.phase, Phase.shared);
      final skipped = flow.results!.looks.single.items;
      expect(skipped, hasLength(2));
      for (final item in skipped) {
        expect(item.status, FitStatus.unconfirmed);
        expect(item.recommendedSize, isNull);
      }
      await flow.finish();
      expect(flow.phase, Phase.home);
      _note('manual chart, requested label and skipped revision verified');

      final started = await session.send(
        '/v2/fittings',
        body: _selection,
        key: _uuid(),
      );
      expect(started['fitting_id'], isA<String>());
      final before = await session.send('/v2/device/active-fitting');
      expect(before['active'], isNotNull);
      final active = (before['active']! as Map).cast<String, Object?>();
      expect(
        active['fitting_id'] == started['fitting_id'],
        isTrue,
        reason: 'the active fitting is not the one just started',
      );
      for (final field in const [
        'revision',
        'display_version',
        'idle_expires_at',
        'expires_at',
      ]) {
        expect(active.containsKey(field), isTrue, reason: 'missing $field');
      }
      _note('fitting active');

      // Inside the renewal threshold on the client clock only; the server and
      // its fitting deadlines keep running at real time.
      clock.shift = const Duration(seconds: 80);
      drop.on = true;
      final after = await session.send('/v2/device/active-fitting');
      expect(drop.on, isFalse, reason: 'no renewal reply was dropped');
      expect(
        jsonEncode(after) == jsonEncode(before),
        isTrue,
        reason: 'the active fitting changed across the lost renewal',
      );

      final renews = log.where((c) => c.path == '/v2/devices/renew').toList();
      expect(renews, hasLength(2));
      expect(renews[0].dropped, isTrue);
      expect(
        renews[1].key == renews[0].key,
        isTrue,
        reason: 'the retry changed the idempotency key',
      );
      expect(
        renews[1].bearer == renews[0].bearer,
        isTrue,
        reason: 'the retry changed the bearer',
      );
      expect(
        jsonEncode(renews[1].body) == jsonEncode(renews[0].body),
        isTrue,
        reason: 'the retry changed the renewal body',
      );
      expect(
        jsonEncode(renews[1].response) == jsonEncode(renews[0].response),
        isTrue,
        reason: 'the replayed renewal returned a different response',
      );

      final spent = renews[0].bearer;
      final rotated = log
          .lastWhere((c) => c.path == '/v2/device/active-fitting')
          .bearer;
      expect(rotated != spent, isTrue, reason: 'the bearer did not rotate');
      expect(
        rotated == renews[1].response!['access_token'],
        isTrue,
        reason: 'the rotated bearer is not the renewed access token',
      );
      _note('renewal recovered and rotated');

      final probe = DeviceHttp(loopback, spent);
      try {
        await probe.send('/v2/device/active-fitting');
        fail('the spent bearer was still accepted');
      } on ApiFailure catch (failure) {
        expect(failure.status, 401);
      } finally {
        probe.close();
      }

      final revoked = await fixture.call('revoke', {'device_id': deviceId});
      expect(revoked['live_before'], 1);
      expect(revoked['live_after'], 0);
      final sent = log.length;
      try {
        await session.send('/v2/device/active-fitting');
        fail('the revoked successor was still served');
      } on ApiFailure catch (failure) {
        expect(failure.status, 401);
      }
      final denied = log
          .skip(sent)
          .where((c) => c.path == '/v2/device/active-fitting')
          .toList();
      expect(denied, hasLength(1));
      expect(denied.single.status, 401);
      expect(
        denied.single.bearer == rotated,
        isTrue,
        reason: 'the denial was not served to the rotated bearer',
      );
      expect(localRevokes, isEmpty);
      _note('remote revocation denied the successor');

      // A second enrolment, signed out through the real owner route with the
      // synthetic owner's own token.
      final extra = await sessions.enrol('', '');
      expect(extra, isNotNull, reason: 'the extra enrolment failed');
      final second = extra!;
      addTearDown(second.close);
      final issued = log.lastWhere((c) => c.path == '/v2/devices/enrol');
      final extraId = issued.response!['device_id']! as String;
      final extraBearer = issued.response!['access_token']! as String;
      expect(extraId != deviceId, isTrue, reason: 'the device was reused');
      expect(await second.send('/v2/device/active-fitting'), isNotNull);

      // A device bearer is not an operator credential, so it cannot drive the
      // owner route against its own device.
      final selfProbe = DeviceHttp(loopback, extraBearer);
      try {
        await selfProbe.send(
          '/v2/devices/$extraId/owner-logout',
          body: {'store_id': storeId},
          key: _uuid(),
        );
        fail('a device token revoked itself');
      } on ApiFailure catch (failure) {
        expect(failure.status, 401);
      } finally {
        selfProbe.close();
      }

      final sentBefore = log.length;
      await ownerLogout(
        Uri.parse('https://device.fv.test.invalid'),
        owner,
        extraId,
        transport: (_, bearer) =>
            _Recorder(DeviceHttp(loopback, bearer), bearer, log, drop),
        now: clock.now,
      );
      final logout = log.skip(sentBefore).single;
      expect(logout.path, '/v2/devices/$extraId/owner-logout');
      expect(logout.status, 200);
      expect(logout.body, {'store_id': storeId});
      expect(logout.response!['revoked'], isTrue);
      expect(logout.response!['store_id'], storeId);
      expect(logout.response!['device_id'], extraId);
      expect(
        logout.bearer == owner.jwt,
        isTrue,
        reason: 'the owner route was not driven by the owner token',
      );

      try {
        await second.send('/v2/device/active-fitting');
        fail('the signed out device was still served');
      } on ApiFailure catch (failure) {
        expect(failure.status, 401);
      }
      expect(localRevokes, isEmpty);
      _note('owner logout revoked the extra device');
    }, _LoopbackOverrides());
  }, timeout: const Timeout(Duration(seconds: 180)));
}
