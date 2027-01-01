part of '../fitting.dart';

/// Keep errors independent of credentials, request bodies and server traces.
final class ApiFailure implements Exception {
  final int status;
  const ApiFailure(this.status);
}

final class NetworkFailure implements Exception {
  const NetworkFailure();
}

abstract interface class DeviceTransport {
  Future<Json> send(String path, {Json? body, String? key});
  void close();
}

final class DeviceHttp implements DeviceTransport {
  final Uri _origin;
  final String _token;
  final HttpClient _client;

  /// [context], supplied by the supervised USB pilot alone, narrows trust to
  /// one certificate. Validation is never relaxed here or globally, and a
  /// caller that omits it keeps the platform roots exactly as before.
  DeviceHttp(this._origin, this._token, {SecurityContext? context})
    : _client = HttpClient(context: context) {
    _client.connectionTimeout = const Duration(seconds: 5);
    // Retire idle USB sockets before the local server's 5 s keep-alive.
    // Active requests and non-loopback store connections are unaffected.
    if (_origin.host == '127.0.0.1') {
      _client.idleTimeout = const Duration(seconds: 3);
    }
    _require(
      _origin.scheme == 'https' ||
          (_origin.scheme == 'http' && _origin.host == '127.0.0.1'),
    );
    _require(
      _origin.host.isNotEmpty &&
          _origin.userInfo.isEmpty &&
          !_origin.hasQuery &&
          !_origin.hasFragment &&
          (_origin.path.isEmpty || _origin.path == '/'),
    );
    _require(RegExp(r'^[a-zA-Z0-9._~-]+$').hasMatch(_token));
    _client.findProxy = (_) => 'DIRECT';
  }

  @override
  Future<Json> send(String path, {Json? body, String? key}) async {
    final uri = _origin.resolve(path);
    _require(
      path.startsWith('/') &&
          uri.origin == _origin.origin &&
          uri.userInfo.isEmpty &&
          !uri.hasFragment &&
          ((body == null) == (key == null)),
    );
    HttpClientRequest? active;
    var cancelled = false;
    Future<Json> run() async {
      final request = await _client.openUrl(body == null ? 'GET' : 'POST', uri);
      active = request;
      if (cancelled) {
        request.abort();
        throw const NetworkFailure();
      }
      request.followRedirects = false;
      request.headers.set(HttpHeaders.authorizationHeader, 'Bearer $_token');
      request.headers.set(HttpHeaders.acceptHeader, 'application/json');
      request.headers.set(HttpHeaders.cacheControlHeader, 'no-store');
      if (body != null) {
        request.headers.contentType = ContentType.json;
        request.headers.set('Idempotency-Key', _id(key));
        // Send an explicit byte length for bounded requests at the gateway.
        final payload = utf8.encode(jsonEncode(body));
        request.contentLength = payload.length;
        request.add(payload);
      }
      final response = await request.close();
      if (response.statusCode == 204 && path.endsWith('/finish')) {
        await response.drain<void>();
        return const {};
      }
      if (response.statusCode != 200 || path.endsWith('/finish')) {
        await response.listen(null).cancel();
        throw ApiFailure(response.statusCode);
      }
      if (response.headers.contentType?.mimeType != 'application/json') {
        await response.listen(null).cancel();
        throw const FormatException('Unexpected response type');
      }
      final data = <int>[];
      await for (final part in response) {
        _require(data.length + part.length <= 8 * 1024 * 1024);
        data.addAll(part);
      }
      return jsonDecode(utf8.decode(data)) as Json;
    }

    try {
      return await run().timeout(
        const Duration(seconds: 10),
        onTimeout: () {
          cancelled = true;
          active?.abort();
          throw const NetworkFailure();
        },
      );
    } on IOException {
      throw const NetworkFailure();
    }
  }

  @override
  void close() => _client.close(force: true);
}

String _key() {
  final random = Random.secure();
  final bytes = List<int>.generate(16, (_) => random.nextInt(256));
  bytes[6] = (bytes[6] & 15) | 64;
  bytes[8] = (bytes[8] & 63) | 128;
  final h = bytes.map((v) => v.toRadixString(16).padLeft(2, '0')).join();
  return '${h.substring(0, 8)}-${h.substring(8, 12)}-${h.substring(12, 16)}-${h.substring(16, 20)}-${h.substring(20)}';
}

/// Mutations own their UUID and immutable input for the duration of one action.
final class _Api {
  final DeviceTransport io;
  _Api(this.io);

  Future<Json> _write(
    String path,
    Json body, {
    bool Function()? canRetry,
  }) async {
    final key = _key();
    try {
      return await io.send(path, body: body, key: key);
    } on NetworkFailure {
      if (canRetry == null || !canRetry()) rethrow;
      return io.send(path, body: body, key: key);
    }
  }

  Future<Catalogue> catalogue() async =>
      Catalogue._(await io.send('/v1/catalogue'));

  Future<_Active?> active() async {
    final data = await io.send('/v2/device/active-fitting');
    _require(data.containsKey('active'));
    return data['active'] == null ? null : _Active(data['active'] as Json);
  }

  Future<_Active> start(Selection selection, bool Function() valid) async {
    final visit = _Active(
      await _write('/v2/fittings', selection._json(), canRetry: valid),
    );
    _require(visit.revision == 1 && visit.display == 0);
    return visit;
  }

  String _path(_Active v) => '/v2/fittings/${v.id}';
  Future<_Active> revise(
    _Active v,
    Selection selection,
    bool Function() valid,
  ) async {
    final visit = _Active(
      await _write('${_path(v)}/revise', {
        'revision': v.revision,
        ...selection._json(),
      }, canRetry: valid),
    );
    _require(
      visit.id == v.id &&
          visit.revision == v.revision + 1 &&
          visit.display == 0 &&
          visit.expires == v.expires,
    );
    return visit;
  }

  Future<_Active> activity(_Active v, bool Function() valid) async {
    final visit = _Active(
      await _write('${_path(v)}/activity', {
        'revision': v.revision,
      }, canRetry: valid),
    );
    _require(
      visit.id == v.id &&
          visit.revision == v.revision &&
          visit.display == v.display &&
          visit.expires == v.expires,
    );
    return visit;
  }

  Future<Summary> rank(
    _Active v,
    Inputs inputs,
    bool Function() valid,
    OutfitPreferences? prefs,
  ) async => Summary._(
    await _write(
      '${_path(v)}/${prefs == null ? 'recommendations' : 'outfit-recommendations'}',
      {
        'revision': v.revision,
        'observations': inputs._json(),
        if (prefs != null) 'preferences': prefs._json(),
      },
      canRetry: valid,
    ),
    v,
    inputs,
  );

  Future<Summary> rankCamera(
    _Active v,
    CameraSections sections,
    bool Function() valid,
    OutfitPreferences? prefs,
  ) async => Summary._(
    await _write(
      '${_path(v)}/${prefs == null ? 'camera-recommendations' : 'camera-outfit-recommendations'}',
      {
        'revision': v.revision,
        ...sections._json(),
        if (prefs != null) 'preferences': prefs._json(),
      },
      canRetry: valid,
    ),
    v,
    const Inputs(),
    fromCamera: true,
    requireDepth: sections.requiresDepth,
  );

  Future<void> choose(_Active v, bool allow, bool Function() valid) async {
    final result = await _write('${_path(v)}/display-choice', {
      'revision': v.revision,
      'display_version': v.display,
      'show_on_device': allow,
    }, canRetry: allow ? null : valid);
    _require(
      result['fitting_id'] == v.id &&
          _counter(result['revision']) == v.revision &&
          _counter(result['display_version']) == v.display + 1 &&
          result['show_on_device'] == allow,
    );
  }

  Future<Results> details(_Active v, Summary summary) async => Results._(
    await io.send(
      '${_path(v)}/shortlist?revision=${v.revision}&display_version=${v.display}',
    ),
    v,
    summary,
  );

  Future<void> finish(_Active v, bool Function() valid) async {
    await _write('${_path(v)}/finish', {
      'revision': v.revision,
    }, canRetry: valid);
  }
}
