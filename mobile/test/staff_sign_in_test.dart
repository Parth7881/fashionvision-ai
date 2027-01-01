import 'dart:async';
import 'dart:convert';
import 'dart:io';

import 'package:flutter_test/flutter_test.dart';

import '../lib/fitting.dart';
import '../lib/staff_sign_in.dart';

const jwt = 'eyJhbGciOiJFUzI1NiJ9.eyJzdWIiOiJ1In0.sig_test';
const key = 'sb_publishable_localtestkey00';
const ownerA = '11111111-1111-4111-8111-111111111111';
const ownerB = '22222222-2222-4222-8222-222222222222';
const staffC = '33333333-3333-4333-8333-333333333333';
final provider = Uri.parse('https://auth.example.test');
final backend = Uri.parse('https://api.example.test');

String tokens([String t = jwt]) =>
    jsonEncode({'access_token': t, 'refresh_token': 'r_test'});
Json branch(String id, String role) => {
  'store_id': id,
  'name': 'Branch',
  'staff_role': role,
};
Json rows(List<Object?> b) => {'branches': b};

({StaffSignIn signIn, _Client client, _Io io}) make({
  int status = 200,
  String? body,
  Json? reply,
  Object? fail,
  StoreChooser? chooser,
}) {
  final client = _Client(status, body ?? tokens());
  final io = _Io(reply, fail);
  return (
    signIn: StaffSignIn(
      provider: provider,
      backend: backend,
      publishableKey: key,
      chooseStore: chooser ?? (_) async => null,
      clientFactory: () => client,
      transportFactory: (origin, token) {
        io.origin = origin;
        io.token = token;
        return io;
      },
    ),
    client: client,
    io: io,
  );
}

void main() {
  test('password goes only to the provider; backend gets the bearer', () async {
    final f = make(reply: rows([branch(ownerA, 'owner')]));
    expect(await f.signIn.authenticate('a@test.invalid', 'pw-secret'), (
      storeId: ownerA,
      jwt: jwt,
    ));
    final req = f.client.sent.single;
    expect(req.method, 'POST');
    expect(
      req.uri.toString(),
      'https://auth.example.test/auth/v1/token?grant_type=password',
    );
    expect(req.followRedirects, isFalse);
    expect((req.headers as _Hdrs).sent['apikey'], key);
    expect((req.headers as _Hdrs).sent['content-type'], 'application/json');
    expect((req.headers as _Hdrs).sent['cache-control'], 'no-store');
    expect(jsonDecode(utf8.decode(req.body)), {
      'email': 'a@test.invalid',
      'password': 'pw-secret',
    });
    final call = f.io.calls.single;
    expect(call.path, '/v2/memberships');
    expect(call.body, isNull);
    expect(call.key, isNull);
    expect(f.io.token, jwt);
    expect(f.io.origin, backend);
    expect(f.client.closed, isTrue);
    expect(f.io.closes, 1);
  });

  test(
    'provider rejection or bad payload yields null, no backend call',
    () async {
      for (final f in [
        make(status: 400, body: '{"error":"invalid_grant"}'),
        make(body: 'not json'),
        make(body: jsonencodeMissing()),
        make(body: jsonEncode({'access_token': 'not-a-jwt'})),
      ]) {
        expect(await f.signIn.authenticate('a@test.invalid', 'pw'), isNull);
        expect(f.io.calls, isEmpty);
        expect(f.client.closed, isTrue);
      }
    },
  );

  test('oversized provider body is bounded and refused', () async {
    final f = make(body: '"${'x' * (70 * 1024)}"');
    expect(await f.signIn.authenticate('a@test.invalid', 'pw'), isNull);
    expect(f.io.calls, isEmpty);
  });

  test('blank credentials never reach the network', () async {
    final f = make();
    expect(await f.signIn.authenticate('', 'pw'), isNull);
    expect(await f.signIn.authenticate('a@test.invalid', ''), isNull);
    expect(f.client.sent, isEmpty);
  });

  test('single owner among other roles is auto-selected', () async {
    var asked = false;
    final f = make(
      reply: rows([
        branch(staffC, 'manager'),
        branch(ownerA, 'owner'),
        branch(ownerB, 'associate'),
      ]),
      chooser: (_) async {
        asked = true;
        return ownerB;
      },
    );
    expect(await f.signIn.authenticate('a@test.invalid', 'pw'), (
      storeId: ownerA,
      jwt: jwt,
    ));
    expect(asked, isFalse);
  });

  test('no owner, empty or malformed memberships return null', () async {
    for (final reply in [
      rows([]),
      rows([branch(staffC, 'manager')]),
      rows([branch('not-a-uuid', 'owner')]),
      rows([
        {'store_id': ownerA, 'staff_role': 'owner'},
      ]),
      <String, Object?>{'branches': 'nope'},
      <String, Object?>{},
    ]) {
      final f = make(reply: reply);
      expect(await f.signIn.authenticate('a@test.invalid', 'pw'), isNull);
      expect(f.io.closes, 1);
    }
  });

  test('unauthorized or failing backend returns null and closes', () async {
    for (final fail in [const ApiFailure(403), const ApiFailure(401)]) {
      final f = make(fail: fail);
      expect(await f.signIn.authenticate('a@test.invalid', 'pw'), isNull);
      expect(f.io.closes, 1);
    }
  });

  test(
    'multiple owners use the chooser over an immutable owner list',
    () async {
      late List<Branch> offered;
      final f = make(
        reply: rows([
          branch(ownerA, 'owner'),
          branch(staffC, 'manager'),
          branch(ownerB, 'owner'),
        ]),
        chooser: (owned) async {
          offered = owned;
          return ownerB;
        },
      );
      expect(await f.signIn.authenticate('a@test.invalid', 'pw'), (
        storeId: ownerB,
        jwt: jwt,
      ));
      expect(offered.map((b) => b.storeId), [ownerA, ownerB]);
      expect(() => offered.add(offered.first), throwsUnsupportedError);
    },
  );

  test('cancelled, unknown or non-owner selection returns null', () async {
    for (final pick in [null, staffC, 'bogus']) {
      final f = make(
        reply: rows([branch(ownerA, 'owner'), branch(ownerB, 'owner')]),
        chooser: (_) async => pick,
      );
      expect(await f.signIn.authenticate('a@test.invalid', 'pw'), isNull);
      expect(f.io.closes, 1);
    }
  });

  test('a throwing chooser is contained and the transport is closed', () async {
    final f = make(
      reply: rows([branch(ownerA, 'owner'), branch(ownerB, 'owner')]),
      chooser: (_) async => throw StateError('pw-secret'),
    );
    expect(await f.signIn.authenticate('a@test.invalid', 'pw-secret'), isNull);
    expect(f.io.closes, 1);
  });

  test('origins and project key are validated at construction', () async {
    StaffSignIn build(Uri p, Uri b, [String k = key]) => StaffSignIn(
      provider: p,
      backend: b,
      publishableKey: k,
      chooseStore: (_) async => null,
    );
    expect(
      () => build(Uri.parse('http://auth.example.test'), backend),
      throwsArgumentError,
    );
    expect(
      () => build(Uri.parse('https://u:p@auth.example.test'), backend),
      throwsArgumentError,
    );
    expect(
      () => build(Uri.parse('https://auth.example.test/auth'), backend),
      throwsArgumentError,
    );
    expect(
      () => build(Uri.parse('https://auth.example.test?a=1'), backend),
      throwsArgumentError,
    );
    expect(() => build(provider, provider), throwsArgumentError);
    expect(
      () => build(provider, backend, 'service_role_test'),
      throwsArgumentError,
    );
  });
}

String jsonencodeMissing() => jsonEncode({'refresh_token': 'r_test'});

class _Hdrs implements HttpHeaders {
  final sent = <String, String>{};
  @override
  ContentType? get contentType => null;
  @override
  set contentType(ContentType? v) => sent['content-type'] = '${v?.mimeType}';
  @override
  void set(String name, Object value, {bool preserveHeaderCase = false}) =>
      sent[name.toLowerCase()] = '$value';
  @override
  dynamic noSuchMethod(Invocation i) => super.noSuchMethod(i);
}

class _Resp implements HttpClientResponse {
  @override
  final int statusCode;
  final Stream<List<int>> _body;
  _Resp(this.statusCode, String body) : _body = Stream.value(utf8.encode(body));
  @override
  StreamSubscription<List<int>> listen(
    void Function(List<int>)? onData, {
    Function? onError,
    void Function()? onDone,
    bool? cancelOnError,
  }) => _body.listen(
    onData,
    onError: onError,
    onDone: onDone,
    cancelOnError: cancelOnError,
  );
  @override
  dynamic noSuchMethod(Invocation i) => super.noSuchMethod(i);
}

class _Req implements HttpClientRequest {
  @override
  final String method;
  @override
  final Uri uri;
  @override
  bool followRedirects = true;
  final _Resp _resp;
  final _Hdrs _headers = _Hdrs();
  final body = <int>[];
  var aborted = false;
  _Req(this.method, this.uri, this._resp);
  @override
  HttpHeaders get headers => _headers;
  @override
  void add(List<int> data) => body.addAll(data);
  @override
  Future<HttpClientResponse> close() async => _resp;
  @override
  void abort([Object? exception, StackTrace? stackTrace]) => aborted = true;
  @override
  dynamic noSuchMethod(Invocation i) => super.noSuchMethod(i);
}

class _Client implements HttpClient {
  final int status;
  final String body;
  final sent = <_Req>[];
  var closed = false;
  @override
  Duration? connectionTimeout;
  @override
  String Function(Uri)? findProxy;
  _Client(this.status, this.body);
  @override
  Future<HttpClientRequest> openUrl(String method, Uri url) async {
    final request = _Req(method, url, _Resp(status, body));
    sent.add(request);
    return request;
  }

  @override
  void close({bool force = false}) => closed = true;
  @override
  dynamic noSuchMethod(Invocation i) => super.noSuchMethod(i);
}

class _Io implements DeviceTransport {
  final Json? reply;
  final Object? fail;
  final calls = <({String path, Json? body, String? key})>[];
  Uri? origin;
  String? token;
  var closes = 0;
  _Io(this.reply, this.fail);
  @override
  Future<Json> send(String path, {Json? body, String? key}) async {
    calls.add((path: path, body: body, key: key));
    if (fail != null) throw fail!;
    return reply ?? const <String, Object?>{};
  }

  @override
  void close() => closes++;
}
