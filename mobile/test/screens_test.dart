import 'dart:async';
import 'dart:convert';
import 'dart:io';
import 'dart:ui' as ui;

import 'package:fashionvision_mobile/fitting.dart';
import 'package:fashionvision_mobile/src/occasion.dart';
import 'package:fashionvision_mobile/store_phone.dart';
import 'package:fashionvision_mobile/store_screens.dart';
import 'package:flutter/rendering.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import 'device_stub.dart';

const exportImages = bool.fromEnvironment('FV_COLLECTION_PREVIEWS');
const galleryExport = bool.fromEnvironment('FV_GALLERY_PREVIEWS');
const frame = ValueKey('frame');
const code = ValueKey('qr');
const picture = ValueKey('try-on');

/// Only this test includes a mock image, a harmless text QR and full inventory.
final class Sample implements DeviceTransport {
  final actions = <String>[];
  final delayedPreview = Completer<Json>();
  String? approvedResult;
  Json? previewStart;
  Json? outfitRequest;
  final device = DeviceStub();
  int photos = 0;
  Sample({int count = 1}) {
    device.count = count;
    for (final group in Collection.values) {
      for (final o in Occasion.values) {
        for (final title in o.titles(group)) {
          final type = title.toLowerCase().replaceAll(RegExp('[ -]'), '_');
          device.stock.add({
            'collection': group.name,
            'category': o.name,
            'garment_type': type,
            'variant_id': fid,
            'revision': 1,
            'brand': 'Studio',
            'colour': 'Midnight',
            'size_label': 'M',
            'size_system': 'alpha',
            'display_code': type,
            'quantity': 1,
          });
        }
      }
    }
  }

  @override
  Future<Json> send(String route, {Json? body, String? key}) async {
    if (route.startsWith('/v3/') && route != '/v3/capabilities') {
      final expires = DateTime.now()
          .toUtc()
          .add(const Duration(minutes: 1))
          .toIso8601String();
      if (route.endsWith('/handoffs')) {
        actions.add('issue');
        return {
          'pass_id': listId,
          'expires': expires,
          'qr':
              'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=',
        };
      }
      if (route.endsWith('/decision')) {
        expect(body!['pass_id'], listId);
        expect(route, '/v3/reservations/$fid/decision');
        actions.add(body['action'] as String);
        return {
          'reservation_id': fid,
          'match_code': null,
          'expires': expires,
          'stage': body['action'] == 'approve' ? 'approved' : 'closed',
        };
      }
      return {
        'reservation_id': fid,
        'match_code': '001234',
        'expires': expires,
        'stage': 'pending',
      };
    }
    if (route.endsWith('/pair')) {
      actions.add(body!['action'] as String);
      if (body['action'] == 'open') {
        return {
          'stage': 'issued',
          'qr':
              'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=',
        };
      }
      if (body['action'] == 'close') return {'stage': 'closed'};
      if (body['action'] == 'confirm') {
        expect(body['match'], '456123');
        return {'stage': 'connected'};
      }
      if (actions.contains('confirm'))
        return {'stage': 'ready', 'png': approvedResult};
      return {'stage': 'matched', 'match': '456123'};
    }
    if (route.endsWith('/outfit-recommendations')) {
      outfitRequest = body;
      return device.send(
        route.replaceFirst('/outfit-recommendations', '/recommendations'),
        body: body,
        key: key,
      );
    }
    if (route.endsWith('/preview')) {
      actions.add(body!['action'] as String);
      if (body['action'] == 'cancel') return {};
      if (approvedResult != null) {
        return {
          'look_id': body['look_id'],
          'revision': body['revision'],
          'display_version': body['display_version'],
          'state': body['action'] == 'start' ? 'pending' : 'ready',
          'png': body['action'] == 'start' ? null : approvedResult,
        };
      }
      previewStart = body;
      return delayedPreview.future;
    }
    final data = await device.send(route, body: body, key: key);
    if (Uri.parse(route).path.endsWith('/shortlist')) {
      final first = (data['looks'] as List).first as Json;
      final piece = (first['items'] as List).first as Json;
      const types = [
        'Navy suit',
        'Linen suit',
        'Green suit',
        'Formal shirt',
        'Velvet jacket',
        'Wool suit',
        'Pinstripe suit',
        'Rose shirt',
        'Blue blazer',
        'Tuxedo',
      ];
      data['looks'] = List.generate(
        device.count,
        (i) => <String, Object?>{
          ...first,
          'rank': i + 1,
          'look_id': '${listId.substring(0, 35)}$i',
          'items': [
            <String, Object?>{
              ...piece,
              'brand': 'Studio',
              'garment_type': device.pieceOverride['garment_type'] ?? types[i],
              'colour': [
                'Navy',
                'Sand',
                'Forest',
                'Blue',
                'Wine',
                'Brown',
                'Grey',
                'Rose',
                'Cobalt',
                'Black',
              ][i],
              'display_code': 'FS-${12 + i}',
            },
          ],
        },
      );
    }
    return data;
  }

  @override
  void close() => device.close();
}

Future<StorePhone> mount(
  WidgetTester t,
  Sample sample, {
  Size size = const Size(390, 844),
  double scale = 1,
  Future<bool> Function(String, String)? verify,
  bool demo = true,
  bool previews = false,
  bool paired = false,
  bool outfits = false,
  CaptureSession Function(Selection)? openCamera,
  bool pairOffer = false,
  bool cameraTrial = false,
  bool reduced = false,
}) async {
  t.view.devicePixelRatio = 3;
  t.view.physicalSize = size * 3;
  addTearDown(t.view.reset);
  final demoCode = File('test/demo_qr.png').readAsBytesSync();
  final samples = <int, MemoryImage>{};
  MemoryImage art(Look look) => samples.putIfAbsent(
    look.rank,
    () => MemoryImage(File('test/gallery/${look.rank}.jpg').readAsBytesSync()),
  );
  final phone = StorePhone(
    sample,
    previews: previews,
    outfits: outfits,
    paired: paired,
  );
  addTearDown(phone.dispose);
  phone.didChangeAppLifecycleState(AppLifecycleState.resumed);
  await t.pumpWidget(
    MaterialApp(
      debugShowCheckedModeBanner: false,
      home: MediaQuery(
        data: MediaQueryData(
          size: size,
          disableAnimations: reduced,
          devicePixelRatio: 3,
          textScaler: TextScaler.linear(scale),
        ),
        child: RepaintBoundary(
          key: frame,
          child: StoreScreens(
            phone: phone,
            verifyStaff: verify ?? (_, _) async => false,
            confirmAndRevoke: () async => false,
            openCamera: openCamera,
            pairOffer: pairOffer,
            cameraTrial: cameraTrial,
            qrBuilder: demo
                ? (_) => Image.memory(
                    demoCode,
                    key: code,
                    filterQuality: FilterQuality.none,
                    fit: BoxFit.contain,
                    width: double.infinity,
                    height: double.infinity,
                    semanticLabel: 'Offline preview QR',
                  )
                : null,
            previewBuilder: demo
                ? (look) {
                    sample.photos++;
                    return Image(
                      image: art(look),
                      key: picture,
                      fit: BoxFit.contain,
                    );
                  }
                : null,
            thumbnailBuilder: demo
                ? (look) {
                    sample.photos++;
                    return Image(
                      image: art(look),
                      fit: BoxFit.cover,
                      alignment: Alignment.topCenter,
                    );
                  }
                : null,
          ),
        ),
      ),
    ),
  );
  await t.pumpAndSettle();
  return phone;
}

Future<void> save(WidgetTester t, String name) async {
  final gallery = name.startsWith('gallery-');
  final capture = name.startsWith('capture-');
  if (capture
      ? !const bool.fromEnvironment('FV_CAPTURE_PREVIEWS')
      : gallery
      ? !galleryExport
      : !exportImages)
    return;
  final context = t.element(find.byKey(frame));
  final images = t
      .widgetList<Image>(find.byType(Image))
      .map((w) => w.image)
      .toList();
  await t.runAsync(() async {
    if (name == '02-men' || name == '09-women') {
      final group = name == '02-men' ? Collection.men : Collection.women;
      for (final o in Occasion.values) {
        await precacheImage(AssetImage('${o.art(group)}.png'), context);
      }
    }
    for (final image in images) {
      await precacheImage(image, context);
    }
  });
  if (capture) {
    await t.pump();
  } else {
    await t.pumpAndSettle();
  }
  final boundary = t.renderObject<RenderRepaintBoundary>(find.byKey(frame));
  await t.runAsync(() async {
    final raster = await boundary.toImage(pixelRatio: 3);
    final bytes = await raster.toByteData(format: ui.ImageByteFormat.png);
    raster.dispose();
    final dir = await Directory(
      capture
          ? '../output/capture'
          : gallery
          ? '../output/gallery/screens'
          : '../output/collection/screens',
    ).create(recursive: true);
    await File(
      '${dir.path}/$name.png',
    ).writeAsBytes(bytes!.buffer.asUint8List());
  });
}

/// Optional review recording. These are Flutter frames, including the real PageView transition.
Future<void> recordTurns(WidgetTester t) async {
  if (!const bool.fromEnvironment('FV_GALLERY_MOTION')) return;
  final boundary = t.renderObject<RenderRepaintBoundary>(find.byKey(frame));
  var number = 0;
  Future<void> capture() async {
    await t.runAsync(() async {
      final raster = await boundary.toImage(pixelRatio: 2);
      final bytes = await raster.toByteData(format: ui.ImageByteFormat.png);
      raster.dispose();
      final dir = await Directory('../tmp/turns141').create(recursive: true);
      await File(
        '${dir.path}/${number++}.png',
      ).writeAsBytes(bytes!.buffer.asUint8List());
    });
  }

  await capture();
  for (var turn = 0; turn < 2; turn++) {
    await t.tap(find.byKey(const ValueKey('next-look')));
    await t.pump();
    for (var tick = 0; tick < 13; tick++) {
      await t.pump(const Duration(milliseconds: 25));
      await capture();
    }
    await t.pumpAndSettle();
    await capture();
  }
  await tap(t, 'thumb-1');
}

Future<void> tap(WidgetTester t, String key) async {
  final target = find.byKey(ValueKey(key));
  await t.ensureVisible(target);
  await t.tap(target);
  await t.pumpAndSettle();
}

Future<void> reachResult(WidgetTester t, StorePhone phone, bool yes) async {
  await phone.connect();
  await t.pumpAndSettle();
  await tap(t, 'home-men');
  await tap(t, 'occasion-formal');
  await tap(t, 'garment-formal_shirt');
  expect(phone.page, PhonePage.input);
  await phone.fitting.rank();
  if (yes) {
    await phone.fitting.showOnPhone();
  } else {
    await phone.fitting.privateOnly();
  }
  await t.pumpAndSettle();
}

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();
  for (final shared in [true, false]) {
    testWidgets('explicit guest approval and revoke, shared $shared', (
      t,
    ) async {
      final sample = Sample();
      sample.device.features['guest'] = true;
      final phone = await mount(t, sample, demo: false);
      await reachResult(t, phone, shared);
      expect(sample.actions, isEmpty);
      await tap(t, 'guest-open');
      for (int i = 0; i < 18 && find.text('001234').evaluate().isEmpty; i++) {
        await t.runAsync(
          () => Future<void>.delayed(const Duration(milliseconds: 40)),
        );
        await t.pump(const Duration(milliseconds: 300));
      }
      expect(find.text('001234'), findsOneWidget);
      expect(sample.actions, ['issue']);
      await tap(t, 'guest-approve');
      await t.pumpAndSettle();
      expect(find.text('Your looks are on your phone'), findsOneWidget);
      await tap(t, 'guest-reject');
      await t.pumpAndSettle();
      expect(sample.actions, ['issue', 'approve', 'reject']);
      expect(find.text('001234'), findsNothing);
      await t.pumpWidget(const SizedBox());
    });
  }
  for (final shared in [false, true]) {
    testWidgets(
      'Paired screen confirms once and enforces privacy shared=$shared',
      (t) async {
        final sample = Sample();
        sample.device.pieceOverride = {'garment_type': 'shirt'};
        sample.approvedResult = base64Encode(
          File('../output/imagegen/part3-04/worn.png').readAsBytesSync(),
        );
        final phone = await mount(t, sample, paired: true, demo: false);
        await reachResult(t, phone, shared);
        expect(sample.actions, isEmpty);
        await tap(t, 'pair-phone');
        for (
          var i = 0;
          i < 18 &&
              find.byKey(const ValueKey('confirm-phone')).evaluate().isEmpty;
          i++
        ) {
          await t.runAsync(
            () => Future<void>.delayed(const Duration(milliseconds: 40)),
          );
          await t.pump(const Duration(milliseconds: 300));
        }
        expect(find.textContaining('456123'), findsOneWidget);
        await tap(t, 'confirm-phone');
        await t.pump(const Duration(milliseconds: 1300));
        for (
          var i = 0;
          i < 20 &&
              shared &&
              find.textContaining('AI illustration').evaluate().isEmpty;
          i++
        ) {
          await t.runAsync(
            () => Future<void>.delayed(const Duration(milliseconds: 40)),
          );
          await t.pump();
        }
        expect(
          find.textContaining('AI illustration'),
          shared ? findsOneWidget : findsNothing,
        );
        if (shared) await tap(t, 'stop-pair');
        expect(sample.actions.where((e) => e == 'confirm').length, 1);
        expect(sample.actions.last, 'close');
        expect(find.textContaining('AI illustration'), findsNothing);
        expect(t.takeException(), isNull);
      },
    );
  }
  testWidgets('Outfit preferences apply once and reset on revision', (t) async {
    final sample = Sample();
    final phone = await mount(t, sample, outfits: true);
    await phone.connect();
    await t.pumpAndSettle();
    await tap(t, 'home-men');
    await tap(t, 'occasion-formal');
    await tap(t, 'garment-formal_shirt');
    await tap(t, 'outfit-options');
    await tap(t, 'outfit-colour-Midnight');
    await tap(t, 'outfit-item-0');
    expect(find.text('Outfit preferences (2)'), findsOneWidget);
    await save(t, 'capture-outfit-preferences');
    await tap(t, 'outfit-options');
    await t.ensureVisible(find.text('Continue without photos'));
    await t.tap(find.text('Continue without photos'));
    await t.pumpAndSettle();
    expect(sample.outfitRequest?['preferences'], {
      'preferred': [
        {'variant_id': fid, 'revision': 1},
      ],
      'colours': ['Midnight'],
      'colour_opt_in': true,
    });
    await phone.back();
    await t.pumpAndSettle();
    expect(find.text('Outfit preferences'), findsOneWidget);
    await tap(t, 'outfit-options');
    await tap(t, 'outfit-colour-Midnight');
    await tap(t, 'outfit-clear');
    expect(find.text('Outfit preferences (1)'), findsNothing);
    phone.didChangeAppLifecycleState(AppLifecycleState.paused);
    await t.pumpAndSettle();
    expect(phone.outfitOptions, isEmpty);
    expect(find.byKey(const ValueKey('outfit-options')), findsNothing);
  });
  testWidgets('Approved replay displays only after opt-in and clears on Home', (
    t,
  ) async {
    final sample = Sample();
    sample.device.pieceOverride = {'garment_type': 'shirt'};
    sample.approvedResult = base64Encode(
      File('../output/imagegen/part3-04/worn.png').readAsBytesSync(),
    );
    final phone = await mount(t, sample, previews: true, demo: false);
    await reachResult(t, phone, true);
    await tap(t, 'preview-action');
    for (
      var attempt = 0;
      attempt < 30 &&
          find.textContaining('AI shirt preview').evaluate().isEmpty;
      attempt++
    ) {
      await t.runAsync(
        () => Future<void>.delayed(const Duration(milliseconds: 40)),
      );
      await t.pump();
    }
    expect(sample.actions, ['start', 'read']);
    expect(find.textContaining('AI shirt preview'), findsOneWidget);
    await tap(t, 'return-home');
    expect(sample.actions.last, 'cancel');
    expect(find.textContaining('AI shirt preview'), findsNothing);
    expect(t.takeException(), isNull);
  });
  testWidgets('Invalid preview closes without a retry or a size change', (
    t,
  ) async {
    final sample = Sample();
    sample.device.pieceOverride = {'garment_type': 'shirt'};
    sample.approvedResult = 'invalid';
    final phone = await mount(t, sample, previews: true, demo: false);
    await reachResult(t, phone, true);
    final results = phone.fitting.results!;
    await tap(t, 'preview-action');
    expect(sample.actions, ['start', 'read', 'cancel']);
    expect(
      find.textContaining('Preview closed or unavailable'),
      findsOneWidget,
    );
    expect(find.textContaining('AI shirt preview'), findsNothing);
    expect(phone.fitting.results, same(results));
    await tap(t, 'return-home');
    expect(sample.actions.length, 3);
  });
  testWidgets('Preview is opt-in, stop ignores a late reply', (t) async {
    final sample = Sample();
    sample.device.pieceOverride = {'garment_type': 'shirt'};
    final phone = await mount(t, sample, previews: true, demo: false);
    await reachResult(t, phone, true);
    expect(sample.actions, isEmpty);
    await tap(t, 'preview-action');
    expect(sample.actions, ['start']);
    expect(find.text('Hide and stop'), findsOneWidget);
    await tap(t, 'preview-action');
    expect(sample.actions, ['start', 'cancel']);
    sample.delayedPreview.complete({'state': 'ready', 'png': 'bad'});
    await t.pumpAndSettle();
    expect(find.textContaining('Preview closed'), findsOneWidget);
    expect(t.takeException(), isNull);
  });
  testWidgets('No preview control or traffic on private phone screen', (
    t,
  ) async {
    final sample = Sample();
    sample.device.pieceOverride = {'garment_type': 'shirt'};
    final phone = await mount(t, sample, previews: true, demo: false);
    await reachResult(t, phone, false);
    expect(find.byKey(const ValueKey('preview-action')), findsNothing);
    expect(sample.actions, isEmpty);
    expect(phone.fitting.requestPreview(listId), isNull);
  });
  testWidgets(
    'Sale cancels a preview and return restores the action without opening details',
    (t) async {
      final sample = Sample();
      final device = sample.device;
      device.pieceOverride = {'garment_type': 'shirt'};
      final phone = await mount(t, sample, previews: true, demo: false);
      await reachResult(t, phone, true);
      final original = phone.fitting.results!.looks.first.id;
      await tap(t, 'preview-action');
      device.stockRevision++;
      device.pieceOverride['available'] = false;
      await t.pump(const Duration(seconds: 10));
      await t.pumpAndSettle();
      expect(sample.actions, ['start', 'cancel']);
      sample.delayedPreview.complete({'state': 'pending'});
      await t.pumpAndSettle();
      final button = find.byKey(const ValueKey('preview-action'));
      expect(button, findsNothing);
      device.stockRevision++;
      device.pieceOverride['available'] = true;
      await t.pump(const Duration(seconds: 10));
      await t.pumpAndSettle();
      expect(button, findsOneWidget);
      expect(phone.fitting.results!.looks.first.id, original);
      expect(sample.actions, ['start', 'cancel']);
      await phone.fitting.privateOnly();
      await t.pumpAndSettle();
      final count = device.requests.length;
      await t.pump(const Duration(seconds: 25));
      expect(device.requests, hasLength(count));
    },
  );

  testWidgets(
    'Slow gallery check is shared with details and discarded on pause',
    (t) async {
      final sample = Sample();
      final device = sample.device;
      device.pieceOverride = {'garment_type': 'shirt'};
      final phone = await mount(t, sample, previews: true, demo: false);
      await reachResult(t, phone, true);
      device.pause('shortlist');
      await t.pump(const Duration(seconds: 10));
      expect(device.waiting!.isCompleted, isTrue);
      final count = device.requests.length;
      await tap(t, 'look-details');
      expect(find.textContaining('Checking stock'), findsOneWidget);
      await t.pump(const Duration(seconds: 21));
      expect(device.requests, hasLength(count));
      phone.didChangeAppLifecycleState(AppLifecycleState.paused);
      device.release!.complete();
      await t.pumpAndSettle();
      expect(phone.fitting.results, isNull);
      expect(phone.fitting.phase, Phase.locked);
      final after = device.paths.length;
      await t.pump(const Duration(seconds: 20));
      expect(device.paths, hasLength(after));
    },
  );

  testWidgets('Shared pairing closes on sale and never reopens on return', (
    t,
  ) async {
    final sample = Sample();
    final device = sample.device;
    device.pieceOverride = {'garment_type': 'shirt'};
    final phone = await mount(t, sample, paired: true, demo: false);
    await reachResult(t, phone, true);
    await tap(t, 'pair-phone');
    device.stockRevision++;
    device.pieceOverride['available'] = false;
    await t.pump(const Duration(seconds: 10));
    await t.pumpAndSettle();
    expect(sample.actions.last, 'close');
    expect(find.byKey(const ValueKey('pair-phone')), findsNothing);
    device.stockRevision++;
    device.pieceOverride['available'] = true;
    await t.pump(const Duration(seconds: 10));
    await t.pumpAndSettle();
    expect(find.byKey(const ValueKey('pair-phone')), findsOneWidget);
    expect(sample.actions.where((a) => a == 'open'), hasLength(1));
    expect(sample.actions.where((a) => a == 'close'), hasLength(1));
    await phone.fitting.finish();
    await t.pumpAndSettle();
  });

  testWidgets('Switch to private cancels an in-flight preview', (t) async {
    final sample = Sample();
    sample.device.pieceOverride = {'garment_type': 'shirt'};
    final phone = await mount(t, sample, previews: true, demo: false);
    await reachResult(t, phone, true);
    await tap(t, 'preview-action');
    await phone.fitting.privateOnly();
    sample.delayedPreview.complete({'state': 'pending'});
    await t.pumpAndSettle();
    expect(sample.actions, ['start', 'cancel']);
    expect(find.byKey(const ValueKey('preview-action')), findsNothing);
  });
  setUpAll(() async {
    final font = FontLoader('Outfit')
      ..addFont(rootBundle.load('assets/fonts/Outfit.ttf'));
    await font.load();
  });

  testWidgets(
    'Sold-out stock cannot display chart advice from an older server',
    (t) async {
      final sample = Sample();
      final phone = await mount(t, sample);
      await phone.connect();
      await t.pumpAndSettle();
      await tap(t, 'home-men');
      await tap(t, 'occasion-formal');
      await tap(t, 'garment-formal_shirt');
      sample.device.pieceOverride = {
        'garment_type': 'shirt',
        'fit_status': 'chart_match',
        'recommended_size': 'M',
        'reason': 'within_body_range',
      };
      await phone.fitting.rank(Inputs(chest: Measurement(98, Unit.cm)));
      await phone.fitting.showOnPhone();
      await t.pumpAndSettle();
      await tap(t, 'look-details');
      expect(find.textContaining('Size chart match'), findsOneWidget);
      sample.device.pieceOverride['available'] = false;
      await t.pump(const Duration(seconds: 10));
      await t.pumpAndSettle();
      expect(find.textContaining('Unavailable'), findsOneWidget);
      expect(find.textContaining('Size chart match'), findsNothing);
      await t.tap(find.text('Close'));
      await t.pumpAndSettle();
    },
  );

  testWidgets('Conflicting size charts show staff guidance without a size', (
    t,
  ) async {
    final sample = Sample();
    sample.device.pieceOverride = {'reason': 'incompatible_size_charts'};
    final phone = await mount(t, sample);
    await reachResult(t, phone, true);
    await tap(t, 'look-details');
    expect(find.textContaining('Size charts differ'), findsOneWidget);
    expect(find.text('Fit unconfirmed'), findsOneWidget);
    expect(find.textContaining('Size chart match'), findsNothing);
    await t.tap(find.text('Close'));
    await t.pumpAndSettle();
  });

  testWidgets('Stock refreshes without a chart and stops on Close', (t) async {
    final sample = Sample();
    final phone = await mount(t, sample);
    await reachResult(t, phone, true);
    final stock = find.textContaining('In stock');
    final checking = find.textContaining('Checking stock');
    final unavailable = find.textContaining('Unavailable');
    final device = sample.device;
    device.pieceOverride = {'available': false};
    device.pause('shortlist');
    await tap(t, 'look-details');
    expect(stock, findsNothing);
    expect(checking, findsOneWidget);
    expect(device.waiting!.isCompleted, isTrue);
    final reads = device.requests.length;
    await t.pump(const Duration(seconds: 12));
    expect(device.requests, hasLength(reads));
    device.release!.complete();
    await t.pumpAndSettle();
    expect(unavailable, findsOneWidget);
    await save(t, 'gallery-6-02-sold');
    expect(find.text('Fit unconfirmed'), findsOneWidget);
    device.pieceOverride = {'available': true};
    await t.pump(const Duration(seconds: 10));
    await t.pumpAndSettle();
    expect(device.requests, hasLength(reads + 1));
    expect(stock, findsOneWidget);
    await save(t, 'gallery-6-02-return');
    await t.tap(find.text('Close'));
    await t.pumpAndSettle();
    await t.pump(const Duration(seconds: 11));
    expect(device.requests, hasLength(reads + 1));
    expect(stock, findsNothing);
  });

  testWidgets('Staff form gates both collections and clears a failed secret', (
    t,
  ) async {
    var attempts = 0;
    final phone = await mount(
      t,
      Sample(),
      verify: (email, password) async {
        expect(email, 'test@example.invalid');
        return ++attempts > 1;
      },
    );
    await tap(t, 'home-access');
    await save(t, '01-sign-in');
    expect(find.textContaining('Create account'), findsNothing);
    expect(find.textContaining('Forgot password'), findsNothing);
    await t.tap(find.text('SIGN IN'));
    await t.pumpAndSettle();
    expect(attempts, 0);
    final fields = find.byType(TextFormField);
    await t.enterText(fields.first, 'test@example.invalid');
    await t.enterText(fields.last, 'fixture');
    await t.tap(find.text('Show'));
    await t.pumpAndSettle();
    expect(find.text('Hide'), findsOneWidget);
    await t.tap(find.text('SIGN IN'));
    await t.pumpAndSettle();
    expect(phone.canChooseCollection, isFalse);
    expect(find.text('fixture'), findsNothing);
    expect(find.text('Show'), findsOneWidget);
    await t.enterText(fields.last, 'fixture');
    await t.tap(find.text('SIGN IN'));
    await t.pumpAndSettle();
    expect(phone.canChooseCollection, isTrue);
  });

  testWidgets('Leaving staff access cancels a late positive response', (
    t,
  ) async {
    final done = Completer<bool>();
    final phone = await mount(t, Sample(), verify: (_, _) => done.future);
    await tap(t, 'home-access');
    final fields = find.byType(TextFormField);
    await t.enterText(fields.first, 'test@example.invalid');
    await t.enterText(fields.last, 'fixture');
    await t.tap(find.text('SIGN IN'));
    await t.pump();
    await t.tap(find.byTooltip('Back'));
    await t.pumpAndSettle();
    done.complete(true);
    await t.pumpAndSettle();
    expect(phone.page, PhonePage.home);
    expect(phone.canChooseCollection, isFalse);
  });

  testWidgets('Both collections, all twelve paths, every label and Back', (
    t,
  ) async {
    final sample = Sample();
    expect(sample.device.stock.length, 70);
    final phone = await mount(t, sample);
    await phone.connect();
    await t.pumpAndSettle();
    int n = 2;
    String number() => (n++).toString().padLeft(2, '0');
    for (final group in Collection.values) {
      await tap(t, 'home-${group.name}');
      await save(t, '${number()}-${group.name}');
      expect(phone.categories.length, 6);
      for (final o in Occasion.values) {
        await tap(t, 'occasion-${o.name}');
        expect(phone.page, PhonePage.garment);
        expect(phone.garments.length, o.titles(group).length);
        for (final title in o.titles(group)) {
          final text = find.text(title.replaceAll(' T-shirt', '\nT-shirt'));
          expect(text, findsOneWidget);
          expect(t.getBottomRight(text).dy, lessThan(844));
        }
        await save(t, '${number()}-${group.name}-${o.name}');
        await t.tap(find.byTooltip('Back'));
        await t.pumpAndSettle();
      }
      await t.tap(find.byTooltip('Back'));
      await t.pumpAndSettle();
      expect(phone.page, PhonePage.home);
    }
  });

  for (final yes in [true, false]) {
    testWidgets(
      'Display $yes obeys permission, remains after 15s and returns to active Home',
      (t) async {
        final sample = Sample();
        final phone = await mount(t, sample);
        await reachResult(t, phone, yes);
        await t.pump(const Duration(seconds: 16));
        await t.pumpAndSettle();
        expect(find.byKey(code), findsOneWidget);
        expect(find.byKey(picture), yes ? findsOneWidget : findsNothing);
        expect(find.textContaining('FS-'), findsNothing);
        expect(sample.photos > 0, yes);
        expect(
          sample.device.paths.any(
            (p) => Uri.parse(p).path.endsWith('/shortlist'),
          ),
          yes,
        );
        expect(t.getCenter(find.byKey(const ValueKey('return-home'))).dx, 195);
        if (yes) {
          expect(find.byKey(const ValueKey('next-look')), findsNothing);
          expect(find.byKey(const ValueKey('thumb-1')), findsNothing);
          await tap(t, 'look-details');
          expect(find.textContaining('FS-12'), findsOneWidget);
          await t.tap(find.text('Close'));
          await t.pumpAndSettle();
        } else {
          expect(find.textContaining('Scan with your phone'), findsOneWidget);
          expect(find.textContaining('browser'), findsOneWidget);
          await save(t, 'gallery-private');
        }
        await tap(t, 'return-home');
        expect(sample.device.revision, 0);
        expect(phone.canChooseCollection, isTrue);
        expect(phone.fitting.results, isNull);
        expect(find.byKey(code), findsNothing);
        expect(find.byKey(picture), findsNothing);
      },
    );
  }

  testWidgets('Ten results use swipe, arrows and direct selection', (t) async {
    final phone = await mount(t, Sample(count: 10));
    await reachResult(t, phone, true);
    expect(t.getSize(find.byKey(picture)).height, greaterThan(720));
    expect(t.getTopRight(find.byKey(code)).dx, greaterThan(360));
    for (int i = 1; i <= 10; i++) {
      expect(find.byKey(ValueKey('thumb-$i')).hitTestable(), findsOneWidget);
    }
    Finder thumb(int i) => find.byKey(ValueKey('thumb-$i'));
    expect(t.getSize(thumb(1)).width, greaterThan(t.getSize(thumb(2)).width));
    await save(t, 'gallery-01');
    await recordTurns(t);
    await tap(t, 'next-look');
    expect(find.text('02  /  10'), findsOneWidget);
    await save(t, 'gallery-02');
    await t.drag(
      find.byKey(const ValueKey('look-pages')),
      const Offset(-270, 0),
    );
    await t.pumpAndSettle();
    expect(find.text('03  /  10'), findsOneWidget);
    expect(t.getSize(thumb(3)).width, greaterThan(t.getSize(thumb(2)).width));
    await save(t, 'gallery-03');
    for (int i = 4; i <= 10; i++) {
      await tap(t, 'thumb-$i');
      await save(t, 'gallery-${i.toString().padLeft(2, '0')}');
    }
    expect(find.byKey(const ValueKey('next-look')), findsNothing);
    expect(find.text('10  /  10'), findsOneWidget);
    await tap(t, 'previous-look');
    expect(find.text('09  /  10'), findsOneWidget);
    await tap(t, 'thumb-3');
    await tap(t, 'look-details');
    expect(find.textContaining('Green suit'), findsOneWidget);
    phone.didChangeAppLifecycleState(AppLifecycleState.paused);
    await t.pumpAndSettle();
    expect(find.byKey(code), findsNothing);
    expect(find.byKey(picture), findsNothing);
    expect(find.textContaining('Green suit'), findsNothing);
  });

  testWidgets(
    'Three looks only, compact layout, reduced motion and private back',
    (t) async {
      final phone = await mount(
        t,
        Sample(count: 3),
        size: const Size(320, 610),
        reduced: true,
        scale: 1.4,
      );
      await reachResult(t, phone, true);
      expect(find.byKey(const ValueKey('thumb-4')), findsNothing);
      await tap(t, 'thumb-3');
      expect(find.text('03  /  03'), findsOneWidget);
      await phone.back();
      await phone.fitting.privateOnly();
      await t.pumpAndSettle();
      expect(find.byKey(picture), findsNothing);
      expect(find.byKey(const ValueKey('thumb-3')), findsNothing);
      await tap(t, 'private-back');
      expect(phone.page, PhonePage.choice);
      expect(find.byKey(code), findsNothing);
      await phone.fitting.finish();
      await t.pumpAndSettle();
    },
  );

  testWidgets(
    'System Back revokes the shared view before switching to private',
    (t) async {
      final sample = Sample();
      final phone = await mount(t, sample);
      await reachResult(t, phone, true);
      await t.binding.handlePopRoute();
      await t.pumpAndSettle();
      expect(phone.page, PhonePage.choice);
      expect(find.byKey(picture), findsNothing);
      expect(sample.device.allowed, isFalse);
      final calls = sample.photos;
      await phone.fitting.privateOnly();
      await t.pumpAndSettle();
      expect(find.byKey(code), findsOneWidget);
      expect(find.byKey(picture), findsNothing);
      expect(sample.photos, calls);
      expect(phone.fitting.results, isNull);
      await tap(t, 'return-home');
    },
  );

  testWidgets(
    'A pending Finish clears both widgets and keeps collections locked',
    (t) async {
      final sample = Sample();
      final phone = await mount(t, sample);
      await reachResult(t, phone, true);
      sample.device.pause('finish');
      await t.tap(find.byKey(const ValueKey('return-home')));
      await t.pump();
      expect(find.byKey(code), findsNothing);
      expect(find.byKey(picture), findsNothing);
      expect(phone.canChooseCollection, isFalse);
      sample.device.release!.complete();
      await t.pumpAndSettle();
      expect(phone.canChooseCollection, isTrue);
    },
  );

  testWidgets(
    'Missing protected handoff hides samples, failed close locks Home',
    (t) async {
      final sample = Sample();
      final phone = await mount(t, sample, demo: false);
      await reachResult(t, phone, false);
      expect(find.text('QR unavailable'), findsOneWidget);
      expect(find.byKey(code), findsNothing);
      sample.device.offline = true;
      await tap(t, 'return-home');
      expect(phone.canChooseCollection, isFalse);
      expect(phone.page, PhonePage.home);
      expect(phone.fitting.phase, Phase.blocked);
    },
  );

  testWidgets(
    'Small screen enlarged text, only available stock and Full set last',
    (t) async {
      final sample = Sample();
      sample.device.stock.removeRange(3, sample.device.stock.length);
      sample.device.stock[0]['garment_type'] = 'shirt';
      sample.device.stock[1]['garment_type'] = 'trousers';
      sample.device.stock[2]['quantity'] = 0;
      final phone = await mount(
        t,
        sample,
        scale: 1.5,
        size: const Size(320, 610),
      );
      await tap(t, 'home-access');
      await phone.connect();
      await t.pumpAndSettle();
      await tap(t, 'home-men');
      expect(phone.categories, ['formal']);
      await tap(t, 'occasion-formal');
      expect(find.text('Blazer'), findsNothing);
      expect(find.text('Formal Shirt'), findsOneWidget);
      expect(find.text('Full set'), findsOneWidget);
      await tap(t, 'garment-full_set');
      expect(phone.page, PhonePage.input);
      await phone.fitting.finish();
      await t.pumpAndSettle();
      expect(t.takeException(), isNull);
    },
  );
}
