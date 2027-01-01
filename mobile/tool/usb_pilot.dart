/// Supervised USB pilot entry. Debug builds only: anything else stays locked.
///
/// Serve the disposable backend with `python -B mobile/tool/usb_pilot.py`,
/// forward the port with `adb reverse tcp:8843 tcp:8843`, then build:
///
///   flutter run --debug --target tool/usb_pilot.dart \
///     --dart-define FV_STAFF_URL=https://<project>.supabase.co \
///     --dart-define FV_STAFF_PUBLISHABLE_KEY=sb_publishable_... \
///     --dart-define FV_USB_CERT="$(cat ../tmp/fv171/public.b64)"
///
/// The pilot certificate is trusted inside one isolated SecurityContext that
/// carries no root store, so it covers the loopback API client alone. Global
/// validation is never overridden and the staff provider keeps the platform
/// roots, its own client and its own password route.
library;

import 'dart:convert';
import 'dart:io';

import 'package:flutter/foundation.dart' show kDebugMode;
import 'package:material_ui/material_ui.dart';

import '../lib/fitting.dart' show DeviceHttp;
import '../lib/main.dart' hide main;
import '../lib/pilot.dart' show pilotApp;

/// The host is fixed: the phone reaches it only through the USB tunnel.
const _loopback = 'https://127.0.0.1:8843';

void main() => runApp(usbPilotApp());

/// Returns the pilot host, or the locked store app on a release build, an
/// absent certificate or any value the real adapter refuses.
StoreApp usbPilotApp({
  String staffUrl = const String.fromEnvironment('FV_STAFF_URL'),
  String publishableKey = const String.fromEnvironment(
    'FV_STAFF_PUBLISHABLE_KEY',
  ),
  String certificate = const String.fromEnvironment('FV_USB_CERT'),
}) {
  if (!kDebugMode) return const StoreApp();
  final trusted = _trust(certificate);
  if (trusted == null) return const StoreApp();
  return pilotApp(
    staffUrl: staffUrl,
    apiUrl: _loopback,
    publishableKey: publishableKey,
    transport: (origin, bearer) => DeviceHttp(origin, bearer, context: trusted),
  );
}

/// One pilot certificate and nothing else: no root store, no override hook.
SecurityContext? _trust(String base64Pem) {
  if (base64Pem.isEmpty) return null;
  try {
    final pem = base64.decode(base64Pem.trim());
    return SecurityContext(withTrustedRoots: false)
      ..setTrustedCertificatesBytes(pem);
  } on Object {
    return null;
  }
}
