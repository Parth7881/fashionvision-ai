import 'dart:convert';
import 'dart:io';
import '../lib/fitting.dart';

void verify(bool ok) {
  if (!ok) throw StateError('Unexpected paired store response');
}

Future<void> main() async {
  final config = jsonDecode(stdin.readLineSync()!) as Json;
  final origin = Uri.http('127.0.0.1:${config['port']}', '/');
  final app = FittingCoordinator(
    DeviceHttp(origin, config['token'] as String),
    paired: true,
  );
  try {
    await app.connect();
    await app.begin(Selection(Collection.men, 'formal', 'shirt'));
    await app.rank(Inputs(chest: Measurement(98, Unit.cm)));
    await app.showOnPhone();
    final look = app.results!.looks.single.id;
    final session = app.pair(look)!;
    final qr = await session.read('open');
    verify(qr.$1 == 'issued');
    stdout.writeln(jsonEncode({'qr': base64Encode(qr.$3!), 'look': look}));
    final match = stdin.readLineSync();
    verify(match != null && (await session.read('status')).$2 == match);
    verify((await session.read('confirm', match)).$1 == 'connected');
    stdout.writeln('connected');
    verify(stdin.readLineSync() == 'reviewed');
    final reply = await session.read('status');
    verify(reply.$1 == 'ready' && reply.$3!.length > 1024);
    stdout.writeln(base64Encode(reply.$3!));
    await session.close();
    await app.finish();
    verify(!session.active);
  } finally {
    app.dispose();
  }
}
