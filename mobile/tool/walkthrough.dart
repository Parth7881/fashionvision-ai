/// Isolated debug entry point. No account, backend, camera or customer data.
import 'package:fashionvision_mobile/fitting.dart';
import 'package:fashionvision_mobile/src/occasion.dart';
import 'package:fashionvision_mobile/store_phone.dart';
import 'package:fashionvision_mobile/store_screens.dart';
import 'package:flutter/foundation.dart' show kDebugMode;
import 'package:material_ui/material_ui.dart';

import '../test/device_stub.dart';

void main() {
  if (!kDebugMode) throw UnsupportedError('Debug builds only');
  runApp(const Walkthrough());
}

class _Samples implements DeviceTransport {
  final stub = DeviceStub();
  String label = '';
  String art = '';

  _Samples() {
    for (final group in Collection.values) {
      for (final occasion in Occasion.values) {
        for (final title in occasion.titles(group)) {
          stub.stock.add({
            'collection': group.name,
            'category': occasion.name,
            'garment_type': title.toLowerCase().replaceAll(RegExp('[ -]'), '_'),
            'variant_id': fid,
            'revision': 1,
            'brand': 'Demo',
            'colour': 'Sample',
            'size_label': 'M',
            'size_system': 'alpha',
            'display_code': 'DEMO',
            'quantity': 1,
          });
        }
      }
    }
  }

  @override
  Future<Json> send(String route, {Json? body, String? key}) async {
    final action = Uri.parse(route).pathSegments.last;
    if (action == 'fittings' || action == 'revise') {
      final group = Collection.values.byName(body!['collection'] as String);
      final occasion = Occasion.fromKey(body['category'] as String)!;
      label = occasion.titles(
        group,
      )[occasion.indexFor(group, body['requested_type'] as String)];
      art = '${occasion.art(group)}.png';
    }
    if (action == 'recommendations') {
      // Simulated work confined to the walkthrough. The store uses server state.
      await Future<void>.delayed(const Duration(seconds: 3));
    }
    final response = await stub.send(route, body: body, key: key);
    if (action == 'shortlist') {
      final look = (response['looks'] as List).first as Json;
      final item = (look['items'] as List).first as Json;
      item.addAll({
        'brand': 'Demo',
        'garment_type': label,
        'colour': 'Sample',
        'display_code': 'DEMO',
      });
    }
    stub.requests.clear();
    return response;
  }

  @override
  void close() {
    stub.close();
  }
}

class _MockLens implements CaptureSession {
  _MockLens(String path) : preview = Image.asset(path, fit: BoxFit.cover);
  @override
  final Widget preview;
  @override
  final ValueNotifier<CaptureSignal> signal = ValueNotifier(
    CaptureSignal.frontReady,
  );
  @override
  bool get needsSide => false;
  @override
  Future<bool> take({required bool side}) async => !side;
  @override
  void dispose() => signal.dispose();
}

class Walkthrough extends StatefulWidget {
  const Walkthrough({super.key});
  @override
  State<Walkthrough> createState() => _WalkthroughState();
}

class _WalkthroughState extends State<Walkthrough> {
  final source = _Samples();
  late final StorePhone phone;
  @override
  void initState() {
    super.initState();
    phone = StorePhone(source);
  }

  @override
  void dispose() {
    phone.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => MaterialApp(
    debugShowCheckedModeBanner: false,
    theme: ThemeData(
      fontFamily: 'Outfit',
      colorScheme: ColorScheme.fromSeed(seedColor: const Color(0xff713824)),
    ),
    home: ListenableBuilder(
      listenable: phone,
      builder: (context, _) => Scaffold(
        backgroundColor: const Color(0xff291c14),
        body: Column(
          children: [
            SafeArea(
              bottom: false,
              child: Padding(
                padding: const EdgeInsets.all(6),
                child: Text(
                  phone.page == PhonePage.results
                      ? 'DEMO   /   Sample outfit · No virtual try-on'
                      : 'DEMO   /   Offline · No camera or real account',
                  textAlign: TextAlign.center,
                  style: const TextStyle(color: Colors.white, fontSize: 13),
                ),
              ),
            ),
            Expanded(
              child: MediaQuery.removePadding(
                context: context,
                removeTop: true,
                child: phone.page == PhonePage.access
                    ? PopScope(
                        canPop: false,
                        onPopInvokedWithResult: (popped, _) {
                          if (!popped) phone.back();
                        },
                        child: Material(
                          color: const Color(0xfff6f1ea),
                          child: Center(
                            child: SingleChildScrollView(
                              padding: const EdgeInsets.all(28),
                              child: Column(
                                children: [
                                  Image.asset(
                                    'assets/collection/origami.png',
                                    width: 64,
                                  ),
                                  const SizedBox(height: 22),
                                  const Text(
                                    'Explore a sample store',
                                    textAlign: TextAlign.center,
                                    style: TextStyle(
                                      fontSize: 29,
                                      fontWeight: FontWeight.w600,
                                    ),
                                  ),
                                  const SizedBox(height: 12),
                                  const Text(
                                    'Browse example garments and try the countdown. The camera, AI and QR sharing are offline.',
                                    textAlign: TextAlign.center,
                                    style: TextStyle(fontSize: 17),
                                  ),
                                  const SizedBox(height: 22),
                                  FilledButton(
                                    style: FilledButton.styleFrom(
                                      minimumSize: const Size(
                                        double.infinity,
                                        54,
                                      ),
                                    ),
                                    onPressed: phone.connect,
                                    child: const Text('Open demo store'),
                                  ),
                                  const SizedBox(height: 8),
                                  TextButton(
                                    onPressed: phone.back,
                                    child: const Text('Back'),
                                  ),
                                ],
                              ),
                            ),
                          ),
                        ),
                      )
                    : StoreScreens(
                        phone: phone,
                        verifyStaff: (_, _) async => false,
                        accessAvailable: false,
                        confirmAndRevoke: () async {
                          await phone.fitting.background();
                          return false;
                        },
                        openCamera: (_) => _MockLens(source.art),
                        previewBuilder: (_) =>
                            Image.asset(source.art, fit: BoxFit.contain),
                        thumbnailBuilder: (_) =>
                            Image.asset(source.art, fit: BoxFit.cover),
                      ),
              ),
            ),
          ],
        ),
      ),
    ),
  );
}
