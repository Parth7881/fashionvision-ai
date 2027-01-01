/// Opt-in owner-only staff sign-in adapter for the shared store phone.
///
/// The password reaches the dedicated Supabase Auth origin and nothing else:
/// it never enters backend traffic, retained state, logs or exception
/// messages. Only the short-lived access JWT survives one attempt; the refresh
/// token is read past and dropped. No authority is granted on the phone: the
/// API re-verifies issuer, claims, pinned ES256 key and SQL memberships.
library;

import 'dart:convert';
import 'dart:io';

import 'fitting.dart';
import 'store_session.dart';

typedef Branch = ({String storeId, String name, String role});
typedef StoreChooser = Future<String?> Function(List<Branch> owned);

final class StaffSignIn {
  static const _ownerRole = 'owner';
  static const _tokenPath = '/auth/v1/token?grant_type=password';
  static const _membershipsPath = '/v2/memberships';
  static const _maxBytes = 64 * 1024;
  static final _uuid = RegExp(
    r'^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$',
  );
  static final _jwt = RegExp(
    r'^[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+$',
  );
  static final _publishable = RegExp(r'^sb_publishable_[A-Za-z0-9_-]{8,}$');

  final Uri _provider;
  final Uri _backend;
  final String _apiKey;
  final StoreChooser _chooseStore;
  final HttpClient Function() _newClient;
  final DeviceTransport Function(Uri, String) _newTransport;

  StaffSignIn({
    required Uri provider,
    required Uri backend,
    required String publishableKey,
    required StoreChooser chooseStore,
    HttpClient Function() clientFactory = HttpClient.new,
    DeviceTransport Function(Uri, String) transportFactory = DeviceHttp.new,
  }) : _provider = _origin(provider),
       _backend = _origin(backend),
       _apiKey = publishableKey,
       _chooseStore = chooseStore,
       _newClient = clientFactory,
       _newTransport = transportFactory {
    if (!_publishable.hasMatch(publishableKey)) {
      throw ArgumentError('Expected a modern sb_publishable_ project key');
    }
    if (_provider.origin == _backend.origin) {
      throw ArgumentError('Provider and backend must be distinct origins');
    }
  }

  /// A trusted origin carries no credentials, query, fragment or path.
  static Uri _origin(Uri value) {
    final bare =
        value.isScheme('https') &&
        value.host.isNotEmpty &&
        value.userInfo.isEmpty &&
        !value.hasQuery &&
        !value.hasFragment &&
        (value.path.isEmpty || value.path == '/');
    if (!bare) throw ArgumentError('Expected a bare https origin');
    return Uri(
      scheme: 'https',
      host: value.host,
      port: value.hasPort ? value.port : null,
    );
  }

  /// Matches `StoreSessions.authenticate`. Empty, failed, cancelled,
  /// unauthorized or malformed outcomes all collapse to null.
  Future<OwnerProof?> authenticate(String email, String password) async {
    if (email.isEmpty || password.isEmpty) return null;
    final jwt = await _signIn(email, password);
    if (jwt == null) return null;
    final io = _newTransport(_backend, jwt);
    try {
      final owned = await _ownedBranches(io);
      if (owned.isEmpty) return null;
      final picked = owned.length == 1
          ? owned.single.storeId
          : await _chooseStore(owned);
      if (picked == null || !owned.any((b) => b.storeId == picked)) return null;
      return (storeId: picked, jwt: jwt);
    } on Object {
      return null;
    } finally {
      io.close();
    }
  }

  /// Only the bearer travels here; the owner role stays exactly as the API.
  Future<List<Branch>> _ownedBranches(DeviceTransport io) async {
    final rows = (await io.send(_membershipsPath))['branches'];
    if (rows is! List) throw const FormatException('branches');
    final owned = <Branch>[];
    for (final row in rows) {
      if (row is! Map) throw const FormatException('branch');
      final id = row['store_id'];
      final name = row['name'];
      final role = row['staff_role'];
      if (id is! String ||
          name is! String ||
          role is! String ||
          !_uuid.hasMatch(id)) {
        throw const FormatException('branch');
      }
      if (role == _ownerRole) owned.add((storeId: id, name: name, role: role));
    }
    return List.unmodifiable(owned);
  }

  Future<String?> _signIn(String email, String password) async {
    final client = _newClient()
      ..connectionTimeout = const Duration(seconds: 5)
      ..findProxy = ((_) => 'DIRECT');
    HttpClientRequest? active;
    var cancelled = false;
    try {
      return await _token(client, email, password, (request) {
        active = request;
        if (cancelled) request.abort();
        return !cancelled;
      }).timeout(
        const Duration(seconds: 10),
        onTimeout: () {
          cancelled = true;
          active?.abort();
          return null;
        },
      );
    } on Object {
      return null;
    } finally {
      client.close(force: true);
    }
  }

  Future<String?> _token(
    HttpClient client,
    String email,
    String password,
    bool Function(HttpClientRequest) live,
  ) async {
    final request = await client.openUrl('POST', _provider.resolve(_tokenPath));
    if (!live(request)) return null;
    request.followRedirects = false;
    request.headers.set('apikey', _apiKey);
    request.headers.set(HttpHeaders.acceptHeader, 'application/json');
    request.headers.set(HttpHeaders.cacheControlHeader, 'no-store');
    request.headers.contentType = ContentType.json;
    request.add(
      utf8.encode(jsonEncode({'email': email, 'password': password})),
    );
    final response = await request.close();
    if (response.statusCode != 200) {
      await response.listen(null).cancel();
      return null;
    }
    final bytes = <int>[];
    await for (final part in response) {
      bytes.addAll(part);
      if (bytes.length > _maxBytes) return null;
    }
    final data = jsonDecode(utf8.decode(bytes));
    if (data is! Map) return null;
    final token = data['access_token'];
    return token is String && token.length <= 4096 && _jwt.hasMatch(token)
        ? token
        : null;
  }
}
