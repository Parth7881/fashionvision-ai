// Run with the Dart VM. A real loopback socket checks the USB client policy.
import 'dart:io';

import '../lib/fitting.dart';

Future<void> main() async {
  final server = await HttpServer.bind(InternetAddress.loopbackIPv4, 0);
  final ports = <int>[];
  final client = DeviceHttp(Uri.http('127.0.0.1:${server.port}'), 'test-only');
  server.listen((request) async {
    ports.add(request.connectionInfo!.remotePort);
    await request.drain<void>();
    request.response.headers.contentType = ContentType.json;
    request.response.write('{}');
    await request.response.close();
  });
  try {
    await client.send('/first');
    // Let the completed response return its socket to the idle pool.
    await Future<void>.delayed(const Duration(milliseconds: 150));
    await client.send('/second');
    await Future<void>.delayed(const Duration(seconds: 4));
    await client.send('/after-pause');
    if (ports.length != 3 ||
        ports.first != ports[1] ||
        ports[1] == ports.last) {
      throw StateError(
        'Requests ${ports.length}, reused ${ports.first == ports[1]}, renewed ${ports[1] != ports.last}',
      );
    }
    stdout.writeln('USB loopback reuse and idle expiry passed');
  } finally {
    client.close();
    await server.close(force: true);
  }
}
