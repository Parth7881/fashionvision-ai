import 'dart:async';
import 'dart:math' as math;
import 'dart:ui' as ui show ImageFilter;
import 'dart:ui' as raster show Image, instantiateImageCodec;

import 'package:flutter/services.dart' show MethodChannel, PlatformException;
import 'package:flutter/foundation.dart' show ValueListenable;
import 'package:material_ui/material_ui.dart';

import 'fitting.dart';
import 'src/analysis_screen.dart';
import 'src/occasion.dart';
import 'store_home.dart';
import 'store_phone.dart';

part 'src/store_access.dart';
part 'src/store_browse.dart';
part 'src/store_result.dart';
part 'src/guest_panel.dart';
part 'src/preview_panel.dart';
part 'src/paired_panel.dart';
part 'src/store_capture.dart';
part 'src/outfit_options.dart';
part 'src/manual_entry.dart';
part 'src/store_camera.dart';

const _ink = Color(0xff1c222c);
const _muted = Color(0xff4e6071);
const _espresso = Color(0xff291c14);

TextStyle _type(
  double size, {
  int weight = 450,
  Color color = _ink,
  double spacing = 0,
  double height = 1.2,
}) => TextStyle(
  fontFamily: 'Outfit',
  fontSize: size,
  fontVariations: [FontVariation('wght', weight.toDouble())],
  color: color,
  letterSpacing: spacing,
  height: height,
);

/// The host supplies authenticated transport and optional native capture.
/// No sample credentials, preview images, handoff tokens or stock fallbacks.
class StoreScreens extends StatelessWidget {
  const StoreScreens({
    super.key,
    required this.phone,
    required this.verifyStaff,
    required this.confirmAndRevoke,
    this.accessAvailable = true,
    this.openCamera,
    this.cameraTrial =
        const bool.fromEnvironment('FV_STORE_CAMERA') ||
        const bool.fromEnvironment('FV_STORE_DEPTH'),
    this.pairOffer = false,
    this.qrBuilder,
    this.previewBuilder,
    this.thumbnailBuilder,
  });

  final StorePhone phone;
  final bool accessAvailable;

  /// Return true only once the device has been authorised for this store.
  final Future<bool> Function(String email, String password) verifyStaff;
  final Future<bool> Function() confirmAndRevoke;
  final bool cameraTrial;
  final CaptureSession Function(Selection)? openCamera;

  /// Declare both views before opening a session. A single view is the default.
  final bool pairOffer;

  /// Host must bind to the current visit and hide on consumption/expiry.
  /// Leave absent until protected handoff is available.
  final WidgetBuilder? qrBuilder;

  /// Called exclusively for a current, authorized shared result.
  final Widget Function(Look)? previewBuilder;

  /// Use small, authorized derivatives. Never substitute other shoppers' images.
  final Widget Function(Look)? thumbnailBuilder;

  @override
  Widget build(BuildContext context) => ListenableBuilder(
    listenable: phone,
    builder: (context, _) {
      final page = phone.page;
      return PopScope(
        canPop: page == PhonePage.home && phone.fitting.phase != Phase.closing,
        onPopInvokedWithResult: (popped, _) {
          if (!popped) phone.back();
        },
        child: Scaffold(
          resizeToAvoidBottomInset: true,
          body: switch (page) {
            PhonePage.home => StoreHome(
              phone: phone,
              confirmAndRevoke: confirmAndRevoke,
            ),
            PhonePage.access => _Access(
              key: ValueKey((phone, phone.accessAttempt)),
              phone: phone,
              verify: verifyStaff,
              available: accessAvailable,
            ),
            PhonePage.category ||
            PhonePage.garment => _Browse(key: ValueKey(page), phone: phone),
            PhonePage.analysis => const AnalysisScreen(),
            PhonePage.results || PhonePage.privatePlaceholder => _GuestFlow(
              phone: phone,
              qr: qrBuilder,
              preview: previewBuilder,
              thumbnail: thumbnailBuilder,
            ),
            PhonePage.input =>
              phone.fitting.phase == Phase.input &&
                      phone.currentSelection != null
                  ? cameraTrial && phone.fitting.cameraSupported()
                        ? _StoreCamera(
                            key: ObjectKey(phone.currentSelection),
                            phone: phone,
                            selection: phone.currentSelection!,
                          )
                        : _Capture(
                            key: ObjectKey(phone.currentSelection),
                            phone: phone,
                            selection: phone.currentSelection!,
                            open: openCamera,
                            pairOffer: pairOffer,
                          )
                  : const Center(child: CircularProgressIndicator()),
            PhonePage.choice => _Choice(
              phone,
              phone.fitting.guest || qrBuilder != null,
            ),
          },
        ),
      );
    },
  );
}

Widget _brand([double width = 157]) => Image.asset(
  'assets/collection/wordmark.png',
  width: width,
  height: width * 54 / 460,
  semanticLabel: 'FashionVision.ai',
  filterQuality: FilterQuality.medium,
);

Widget _arrow({bool back = false, Color color = _muted}) => ExcludeSemantics(
  child: SizedBox.square(
    dimension: back ? 24 : 16,
    child: Center(
      child: Transform.rotate(
        angle: back ? math.pi * 0.75 : -math.pi / 4,
        child: Container(
          width: back ? 12 : 7,
          height: back ? 12 : 7,
          decoration: BoxDecoration(
            border: Border(
              right: BorderSide(color: color, width: back ? 2 : 1.5),
              bottom: BorderSide(color: color, width: back ? 2 : 1.5),
            ),
          ),
        ),
      ),
    ),
  ),
);

Widget _header(StorePhone phone, {bool showBrand = true}) => Padding(
  padding: EdgeInsets.fromLTRB(10, showBrand ? 14 : 6, 10, showBrand ? 8 : 2),
  child: Stack(
    alignment: Alignment.center,
    children: [
      if (showBrand) _brand(),
      Align(
        alignment: Alignment.centerLeft,
        child: IconButton(
          constraints: const BoxConstraints.tightFor(width: 48, height: 48),
          tooltip: 'Back',
          onPressed: phone.back,
          icon: _arrow(back: true, color: _ink),
        ),
      ),
    ],
  ),
);

/// Cool light from the welcome sky fades into the warm Home button colour.
Widget _paper(Widget child) => DecoratedBox(
  decoration: const BoxDecoration(
    gradient: LinearGradient(
      begin: Alignment.topCenter,
      end: Alignment.bottomCenter,
      colors: [Color(0xffdfeaf1), Color(0xfff6f7f6), Color(0xfff2ede5)],
      stops: [0, .58, 1],
    ),
  ),
  child: SafeArea(
    child: Align(
      alignment: Alignment.topCenter,
      child: ConstrainedBox(
        constraints: const BoxConstraints(maxWidth: 540),
        child: child,
      ),
    ),
  ),
);
