/// Installation setup and device session renewal for the shared store phone.
///
/// Owner proof is injected, used once for the transient setup channel and
/// never stored. The private key stays in the platform keystore: this layer
/// only ever holds its public SubjectPublicKeyInfo.
library;

import 'dart:async';
import 'dart:convert';
import 'dart:math';

import 'package:flutter/services.dart';

import 'fitting.dart';
import 'main.dart';

/// A verified branch owner supplied by the host's identity provider.
typedef OwnerProof = ({String storeId, String jwt});

/// Non-exportable P-256 key, guarded natively by exact current SPKI match.
const MethodChannel _installation = MethodChannel(
  'ai.fashionvision.store/installation',
);

/// Server limits. Local checks never widen a window, only refuse a wider one.
const Duration _attemptWindow = Duration(minutes: 2);
const Duration _grantWindow = Duration(minutes: 15);
const Duration _renewAt = Duration(seconds: 90);
const Duration _tolerance = Duration(seconds: 5);

Never _invalid() => throw const FormatException('Invalid device contract');

void _check(bool valid) {
  if (!valid) _invalid();
}

String _string(Object? value) {
  if (value is! String || value.isEmpty) _invalid();
  return value;
}

/// Standard padded Base64 only. A re-encode mismatch rejects any other form.
List<int> _canonical(Object? value) {
  final text = _string(value);
  final data = base64.decode(text);
  _check(base64.encode(data) == text);
  return data;
}

String _publicKeyText(Object? value) {
  final text = _string(value);
  final data = _canonical(text);
  _check(data.length == 91 && data[0] == 0x30);
  return text;
}

String _challengeText(Object? value) {
  final text = _string(value);
  _check(_canonical(text).length == 32);
  return text;
}

String _signatureText(Object? value) {
  final text = _string(value);
  final data = _canonical(text);
  _check(
    data.length >= 8 &&
        data.length <= 72 &&
        data[0] == 0x30 &&
        data[1] == data.length - 2,
  );
  return text;
}

/// Canonical lowercase UUID identities only. A missing or lax identity can
/// never mint credentials.
String _uuidText(Object? value) {
  final text = _string(value);
  _check(
    RegExp(
      r'^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$',
    ).hasMatch(text),
  );
  return text;
}

String _bearerText(Object? value) {
  final text = _string(value);
  _check(RegExp(r'^[A-Za-z0-9_-]{43}$').hasMatch(text));
  return text;
}

DateTime _instant(Object? value) {
  final time = DateTime.parse(_string(value));
  _check(time.isUtc);
  return time;
}

DateTime _windowOf(Object? value, DateTime now) {
  final expiry = _instant(value);
  // A reused attempt may return an earlier stamp, never a longer window.
  _check(
    expiry.isAfter(now) &&
        !expiry.isAfter(now.add(_attemptWindow + _tolerance)),
  );
  return expiry;
}

({String bearer, DateTime expiry}) _grantOf(Json data, DateTime now) {
  _check(_string(data['token_type']).toLowerCase() == 'bearer');
  final bearer = _bearerText(data['access_token']);
  final expiry = _instant(data['expires_at']);
  // TTL counts from server execution, so the cap is receipt-relative.
  _check(
    expiry.isAfter(now) && !expiry.isAfter(now.add(_grantWindow + _tolerance)),
  );
  return (bearer: bearer, expiry: expiry);
}

String _uuid() {
  final random = Random.secure();
  final bytes = List<int>.generate(16, (_) => random.nextInt(256));
  bytes[6] = (bytes[6] & 0x0f) | 0x40;
  bytes[8] = (bytes[8] & 0x3f) | 0x80;
  final hex = bytes.map((v) => v.toRadixString(16).padLeft(2, '0')).join();
  return '${hex.substring(0, 8)}-${hex.substring(8, 12)}-'
      '${hex.substring(12, 16)}-${hex.substring(16, 20)}-${hex.substring(20)}';
}

/// Exactly one repeat of a lost setup or renewal step, with the same UUID,
/// bearer and body, and only inside the original window.
Future<Json> _post(
  DeviceTransport io,
  String path,
  Json body,
  String key,
  DateTime deadline,
  DateTime Function() now, {
  void Function()? guard,
}) async {
  guard?.call();
  if (!now().toUtc().isBefore(deadline)) throw const ApiFailure(401);
  try {
    return await io.send(path, body: body, key: key);
  } on NetworkFailure {
    if (!now().toUtc().isBefore(deadline)) rethrow;
  } on ApiFailure catch (failure) {
    if (failure.status != 503 || !now().toUtc().isBefore(deadline)) rethrow;
  }
  guard?.call();
  return io.send(path, body: body, key: key);
}

Future<String> _sign(String publicKey, String challenge) async =>
    _signatureText(
      await _installation.invokeMethod<String>('sign', {
        'public_key': publicKey,
        'challenge': challenge,
      }),
    );

/// A key without a live grant is useless. A failed discard must never block
/// lockout, and the platform ignores a request for a superseded key.
Future<void> _discard(String publicKey) async {
  try {
    await _installation.invokeMethod<void>('discard', {
      'public_key': publicKey,
    });
  } on PlatformException {
    return;
  } on MissingPluginException {
    return;
  }
}

/// Administrative revocation of one enrolled device by a re-authenticated
/// branch owner. The provider JWT is the only bearer here: a device token can
/// never revoke itself, and the temporary transport never outlives the call.
/// Returns only on a receipt that names this exact store and device.
Future<void> ownerLogout(
  Uri origin,
  OwnerProof proof,
  String deviceId, {
  DeviceTransport Function(Uri origin, String bearer) transport =
      DeviceHttp.new,
  DateTime Function() now = DateTime.now,
}) async {
  final storeId = _uuidText(proof.storeId);
  final device = _uuidText(deviceId);
  final io = transport(origin, _string(proof.jwt));
  try {
    final receipt = await _post(
      io,
      '/v2/devices/$device/owner-logout',
      {'store_id': storeId},
      _uuid(),
      now().toUtc().add(_attemptWindow),
      now,
    );
    _check(
      receipt['revoked'] == true &&
          receipt['store_id'] == storeId &&
          receipt['device_id'] == device,
    );
  } finally {
    io.close();
  }
}

/// Enrols this installation for one branch. The owner proof is injected per
/// attempt, never persisted, and reaches the resulting grant only when the
/// host supplied an abandonment callback that can spend it on an unadopted
/// device. It is released the moment the host adopts the grant.
class StoreSessions {
  final Uri _origin;
  final Future<OwnerProof?> Function(String email, String password)
  _authenticate;
  final Future<bool> Function(String storeId, String deviceId, bool confirm)
  _revoke;
  final Future<void> Function(OwnerProof proof, String deviceId)? _abandon;
  final DeviceTransport Function(Uri origin, String bearer) _transport;
  final DateTime Function() _now;
  bool _busy = false;

  StoreSessions({
    required Uri origin,
    required Future<OwnerProof?> Function(String email, String password)
    authenticate,
    required Future<bool> Function(
      String storeId,
      String deviceId,
      bool confirm,
    )
    revoke,
    Future<void> Function(OwnerProof proof, String deviceId)? abandon,
    DeviceTransport Function(Uri origin, String bearer)? transport,
    DateTime Function()? now,
  }) : _origin = origin,
       _authenticate = authenticate,
       _revoke = revoke,
       _abandon = abandon,
       _transport = transport ?? DeviceHttp.new,
       _now = now ?? DateTime.now {
    if (origin.scheme != 'https' ||
        origin.host.isEmpty ||
        origin.userInfo.isNotEmpty ||
        origin.hasQuery ||
        origin.hasFragment ||
        (origin.path.isNotEmpty && origin.path != '/')) {
      throw ArgumentError.value(origin, 'origin', 'Expected an https origin');
    }
  }

  /// One login at a time. Any failure leaves the phone locked and discards
  /// the key created for the attempt.
  Future<StoreGrant?> enrol(String email, String password) async {
    if (_busy) return null;
    _busy = true;
    try {
      return await _setUp(email, password);
    } on Exception {
      return null;
    } finally {
      _busy = false;
    }
  }

  Future<StoreGrant?> _setUp(String email, String password) async {
    final proof = await _authenticate(email, password);
    if (proof == null) return null;
    final storeId = _uuidText(proof.storeId);
    final jwt = _string(proof.jwt);
    final publicKey = _publicKeyText(
      await _installation.invokeMethod<String>('create'),
    );
    DeviceTransport? setup;
    var issued = false;
    try {
      setup = _transport(_origin, jwt);
      final grant = await _issue(setup, (
        storeId: storeId,
        jwt: jwt,
      ), publicKey);
      issued = true;
      return grant;
    } finally {
      setup?.close();
      if (!issued) unawaited(_discard(publicKey));
    }
  }

  Future<StoreGrant> _issue(
    DeviceTransport setup,
    OwnerProof proof,
    String publicKey,
  ) async {
    final storeId = proof.storeId;
    final key = _uuid();
    final start = _now().toUtc();
    final opened = await _post(
      setup,
      '/v2/devices/challenge',
      {'store_id': storeId, 'public_key': publicKey},
      key,
      start.add(_attemptWindow),
      _now,
    );
    final challenge = _challengeText(opened['challenge']);
    final window = _windowOf(opened['expires_at'], _now().toUtc());
    final signature = await _sign(publicKey, challenge);
    final granted = await _post(
      setup,
      '/v2/devices/enrol',
      {'store_id': storeId, 'public_key': publicKey, 'signature': signature},
      key,
      window,
      _now,
    );
    _check(granted['store_id'] == storeId);
    final session = _grantOf(granted, _now().toUtc());
    return _DeviceGrant(
      origin: _origin,
      transport: _transport,
      revoke: _revoke,
      abandon: _abandon,
      // A host with no abandonment callback can never spend this proof, so
      // the grant does not retain it.
      proof: _abandon == null ? null : proof,
      now: _now,
      storeId: storeId,
      deviceId: _uuidText(granted['device_id']),
      publicKey: publicKey,
      bearer: session.bearer,
      expiry: session.expiry,
    );
  }
}

/// One device session. Sends and renewals are serialized, the hard expiry is
/// independent of the shopper clock, and nothing reopens access after close.
final class _DeviceGrant implements ExpiringGrant, PendingGrant {
  _DeviceGrant({
    required Uri origin,
    required DeviceTransport Function(Uri origin, String bearer) transport,
    required Future<bool> Function(
      String storeId,
      String deviceId,
      bool confirm,
    )
    revoke,
    required Future<void> Function(OwnerProof proof, String deviceId)? abandon,
    required OwnerProof? proof,
    required DateTime Function() now,
    required this.storeId,
    required this.deviceId,
    required this.publicKey,
    required String bearer,
    required DateTime expiry,
  }) : _origin = origin,
       _transport = transport,
       _revoke = revoke,
       _abandon = abandon,
       _proof = proof,
       _now = now,
       _expiry = expiry,
       _io = transport(origin, bearer) {
    _watch();
  }

  final Uri _origin;
  final DeviceTransport Function(Uri origin, String bearer) _transport;
  final Future<bool> Function(String storeId, String deviceId, bool confirm)
  _revoke;
  final Future<void> Function(OwnerProof proof, String deviceId)? _abandon;
  final DateTime Function() _now;
  final String storeId;
  final String deviceId;
  final String publicKey;
  final List<void Function()> _listeners = [];
  DeviceTransport _io;
  OwnerProof? _proof;
  DateTime _expiry;
  Timer? _timer;
  Future<void> _tail = Future<void>.value();
  bool _closed = false;
  bool _expired = false;
  bool _capped = false;

  @override
  bool get live => !_closed && !_expired && _now().toUtc().isBefore(_expiry);

  /// The host adopted this grant, so the setup proof is released at once: a
  /// later abandonment can no longer reach the branch owner's token.
  @override
  void accepted() => _proof = null;

  @override
  void onExpired(void Function() listener) {
    if (_expired) {
      scheduleMicrotask(listener);
      return;
    }
    _listeners.add(listener);
  }

  @override
  Future<Json> send(String path, {Json? body, String? key}) {
    if (_closed || _expired) return Future<Json>.error(const ApiFailure(401));
    final result = _tail.then((_) async {
      _live();
      await _refresh();
      _live();
      // Ordinary caller traffic keeps its own error semantics and retries.
      final reply = await _io.send(path, body: body, key: key);
      // A grant closed or lapsed mid-flight must never yield stale data.
      _live();
      return reply;
    });
    _tail = result.then((_) {}, onError: (Object _) {});
    return result;
  }

  @override
  Future<bool> confirmAndRevoke() async {
    // A grant that is already closed, or that crossed its absolute expiry
    // while the timer was still pending, was never invalidated on the server
    // for this request, so it can never report a confirmed sign out. _live()
    // retires the lapsed grant and fails closed.
    _live();
    final bool done;
    try {
      done = await _revoke(storeId, deviceId, true);
    } catch (_) {
      // An uncertain revocation still ends local access.
      close();
      rethrow;
    }
    if (done) close();
    return done;
  }

  /// Discards a grant the host never adopted. The proof that set this exact
  /// device up is used once and dropped, and a failed discard stays local:
  /// nothing reopens and the grant closes either way.
  @override
  Future<void> revoke() async {
    final proof = _proof;
    final abandon = _abandon;
    try {
      if (_closed || _expired) return;
      if (proof != null && abandon != null) {
        try {
          await abandon(proof, deviceId);
        } on Object {
          // Already unusable here, so a failed discard is handled locally.
        }
      } else {
        await _revoke(storeId, deviceId, false);
      }
    } finally {
      _proof = null;
      close();
    }
  }

  @override
  void close() {
    _listeners.clear();
    _shutdown();
  }

  void _shutdown() {
    if (_closed) return;
    _closed = true;
    _proof = null;
    _timer?.cancel();
    _timer = null;
    _io.close();
    unawaited(_discard(publicKey));
  }

  /// Fires even while idle, and never depends on the shopper timer.
  void _watch() {
    _timer?.cancel();
    final remaining = _expiry.difference(_now().toUtc());
    _timer = Timer(remaining.isNegative ? Duration.zero : remaining, _expire);
  }

  void _expire() {
    if (_expired) return;
    _expired = true;
    final waiting = List<void Function()>.of(_listeners);
    _listeners.clear();
    _shutdown();
    for (final listener in waiting) {
      listener();
    }
  }

  void _live() {
    if (!_closed && !_expired && !_now().toUtc().isBefore(_expiry)) _expire();
    if (_closed || _expired) throw const ApiFailure(401);
  }

  /// Renew on the first send inside the threshold only. A spent bearer cannot
  /// be reused, so an unsuccessful rotation fails closed.
  Future<void> _refresh() async {
    if (_capped || _expiry.difference(_now().toUtc()) > _renewAt) return;
    try {
      await _renew();
    } catch (_) {
      _expire();
      throw const ApiFailure(401);
    }
  }

  Future<void> _renew() async {
    final key = _uuid();
    final start = _now().toUtc();
    final opened = await _post(
      _io,
      '/v2/devices/renew/challenge',
      {'public_key': publicKey},
      key,
      start.add(_attemptWindow),
      _now,
      guard: _live,
    );
    _live();
    final challenge = _challengeText(opened['challenge']);
    final window = _windowOf(opened['expires_at'], _now().toUtc());
    final signature = await _sign(publicKey, challenge);
    _live();
    final granted = await _post(
      _io,
      '/v2/devices/renew',
      {'public_key': publicKey, 'signature': signature},
      key,
      window,
      _now,
      guard: _live,
    );
    _live();
    _check(granted['store_id'] == storeId && granted['device_id'] == deviceId);
    final next = _grantOf(granted, _now().toUtc());
    // A grant closed or lapsed while the exchange ran must stay closed.
    _live();
    final previous = _expiry;
    final old = _io;
    _expiry = next.expiry;
    _io = _transport(_origin, next.bearer);
    old.close();
    _watch();
    // The owner token at setup can cap the stop. Do not spin on renewal.
    _capped =
        !next.expiry.isAfter(previous) ||
        next.expiry.difference(_now().toUtc()) <= _renewAt;
  }
}
