// Local test driver. Only disposable credentials on stdin, trusted loopback TLS.
import 'dart:convert';
import 'dart:io';

import '../lib/fitting.dart';

Future<void> main() async {
  final args = jsonDecode(await stdin.transform(utf8.decoder).join()) as Map;
  final origin = Uri.parse(args['origin'] as String);
  if (origin.host != '127.0.0.1' || origin.scheme != 'https') {
    throw StateError('Expected TLS loopback');
  }
  final trust = SecurityContext(withTrustedRoots: false)
    ..setTrustedCertificates(args['cert'] as String);
  final http = DeviceHttp(origin, args['device'] as String, context: trust);
  try {
    final result = await http.send(
      args['path'] as String,
      key: args['key'] as String?,
      body: args['data'] as Map<String, dynamic>?,
    );
    stdout.write(jsonEncode(result));
  } on ApiFailure catch (failure) {
    stderr.write('Guest HTTP status ${failure.status}');
    exitCode = 1;
  } finally {
    http.close();
  }
}
