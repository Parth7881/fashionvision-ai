/// Separately invoked checks for the supervised USB pilot entry point.
///
/// Run them from the `mobile` directory while the disposable host is up:
///
///   python -B mobile/tool/usb_pilot.py
///   flutter test tool/usb_pilot_test.dart
///
/// Plain `test()` only: no widget binding, so no global HttpOverrides client
/// stands in for the network. Nothing here relaxes TLS. The only trust is the
/// pilot certificate, built exactly as the entry point builds it, and the
/// staff origin, publishable key and bearer are synthetic throwaways.
library;

import 'dart:convert';
import 'dart:io';

import 'package:flutter_test/flutter_test.dart';

import '../lib/fitting.dart' show ApiFailure, DeviceHttp, NetworkFailure;
import '../lib/main.dart' show StoreApp;
import 'usb_pilot.dart' show usbPilotApp;

/// A reserved documentation host and an obviously fake key: no live issuer.
const _staffUrl = 'https://staff.example.com';
const _publishableKey = 'sb_publishable_usb_pilot_test_0000';
const _bearer = 'usb.pilot.test-bearer';
const _loopback = 'https://127.0.0.1:8843';

/// Written by the pilot host at startup, read from the `mobile` directory.
final _certificate = File('../tmp/fv171/public.b64');

void main() {
  final needsHost = _certificate.existsSync()
      ? null
      : 'Start mobile/tool/usb_pilot.py first: ../tmp/fv171/public.b64 is absent.';

  test('an absent certificate leaves the locked store app', () {
    expect(_app('').enrolWithBranchChoice, isNull);
  });

  test('an unusable certificate leaves the locked store app', () {
    expect(_app('@@ not base64 @@').enrolWithBranchChoice, isNull);
    expect(
      _app(
        base64.encode(
          utf8.encode(
            '-----BEGIN CERTIFICATE-----\nnope\n-----END CERTIFICATE-----\n',
          ),
        ),
      ).enrolWithBranchChoice,
      isNull,
    );
  });

  test('the pilot certificate opens the owner enrolment route', () {
    final app = _app(_certificate.readAsStringSync());
    expect(app.enrolWithBranchChoice, isNotNull);
    expect(app.enrol, isNull);
  }, skip: needsHost);

  test('only the isolated context reaches the pilot API', () async {
    expect(HttpOverrides.current, isNull, reason: 'No global client stand-in.');
    final trusted = _trust(_certificate.readAsStringSync());
    await expectLater(_memberships(), throwsA(isA<NetworkFailure>()));
    await expectLater(
      _memberships(context: trusted),
      throwsA(isA<ApiFailure>().having((e) => e.status, 'status', 401)),
    );
    await expectLater(_memberships(), throwsA(isA<NetworkFailure>()));
  }, skip: needsHost);
}

StoreApp _app(String certificate) => usbPilotApp(
  staffUrl: _staffUrl,
  publishableKey: _publishableKey,
  certificate: certificate,
);

/// The entry point's construction: one certificate, no root store, no hook.
SecurityContext _trust(String base64Pem) =>
    SecurityContext(withTrustedRoots: false)
      ..setTrustedCertificatesBytes(base64.decode(base64Pem.trim()));

/// A dummy bearer against the real loopback listener; 401 is the pass.
Future<void> _memberships({SecurityContext? context}) async {
  final http = DeviceHttp(Uri.parse(_loopback), _bearer, context: context);
  try {
    await http.send('/v2/memberships');
  } finally {
    http.close();
  }
}
