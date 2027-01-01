import 'dart:math' as math;

import 'package:material_ui/material_ui.dart';

import 'fitting.dart';
import 'store_phone.dart';

const _coffee = Color(0xff24180f);
const _linen = Color(0xfff2ede5);

/// Page 1 of the store app. The parent renders the other PhonePage values.
/// The owner supplied the brand, fashion photo, lettering and headline.
class StoreHome extends StatefulWidget {
  const StoreHome({
    super.key,
    required this.phone,
    required this.confirmAndRevoke,
  });

  final StorePhone phone;

  /// Return true only after staff confirmation AND server revocation.
  final Future<bool> Function() confirmAndRevoke;

  @override
  State<StoreHome> createState() => _StoreHomeState();
}

class _StoreHomeState extends State<StoreHome> {
  /// Retry taps that have not reached Home since the last good connection.
  /// A second failure must not read exactly like the first, otherwise the tap
  /// looks like it did nothing.
  int _retries = 0;

  StorePhone get phone => widget.phone;

  @override
  Widget build(BuildContext context) => ListenableBuilder(
    listenable: phone,
    builder: (context, _) {
      if (phone.page != PhonePage.home) return const SizedBox.shrink();
      return Material(
        color: _coffee,
        child: LayoutBuilder(
          builder: (context, box) {
            // The original is 1170 × 2532. Only the empty sky flexes vertically.
            final width = math.min(box.maxWidth, 540.0);
            final u = width / 1170;
            final insets = MediaQuery.viewPaddingOf(context);
            final extraTop = math.max(0.0, insets.top - 180 * u);
            final bottom = math.max(51 * u, insets.bottom);
            final large = MediaQuery.textScalerOf(context).scale(14) > 14.1;
            final buttonHeight = math.max(48.0, 174 * u);
            final linkHeight = math.max(48.0, 144 * u);
            final status = _statusText();
            final statusStyle = TextStyle(
              color: _linen,
              fontSize: math.max(14, 34 * u),
              height: 1.3,
            );
            final statusGap = 14 * u;
            final statusHeight = status == null
                ? 0.0
                : statusGap +
                      _measure(context, status, statusStyle, width - 72 * u);
            final sky = math.max(
              0.0,
              box.maxHeight -
                  extraTop -
                  (426 + 914 + 330 + 15 + 18) * u -
                  buttonHeight -
                  linkHeight -
                  bottom -
                  statusHeight,
            );
            return Align(
              alignment: Alignment.topCenter,
              child: SizedBox(
                width: width,
                child: SingleChildScrollView(
                  primary: false,
                  child: Column(
                    children: [
                      SizedBox(
                        height: extraTop,
                        child: const ColoredBox(
                          color: Color(0xff1d5685),
                          child: SizedBox.expand(),
                        ),
                      ),
                      Semantics(
                        label: 'FashionVision.ai',
                        image: true,
                        child: _art('brand', width, 426 * u),
                      ),
                      if (sky > 0) _art('sky', width, sky),
                      _art('models', width, 914 * u),
                      Semantics(
                        header: true,
                        label: 'AI picks your outfit. See how it looks on you.',
                        child: _art('headline', width, 330 * u),
                      ),
                      SizedBox(height: 15 * u),
                      Padding(
                        padding: EdgeInsets.symmetric(horizontal: 60 * u),
                        child: Row(
                          children: [
                            _collection(
                              Collection.women,
                              u,
                              buttonHeight,
                              large,
                            ),
                            SizedBox(width: 36 * u),
                            _collection(Collection.men, u, buttonHeight, large),
                          ],
                        ),
                      ),
                      SizedBox(height: 18 * u),
                      if (status != null)
                        _status(status, statusStyle, u, statusGap),
                      _access(context, u, linkHeight, large),
                      SizedBox(height: bottom),
                    ],
                  ),
                ),
              ),
            );
          },
        ),
      );
    },
  );

  Widget _art(String name, double width, double height) => Image.asset(
    'assets/welcome/$name.png',
    width: width,
    height: height,
    fit: BoxFit.fill,
    filterQuality: FilterQuality.medium,
    excludeFromSemantics: true,
  );

  Widget _collection(
    Collection collection,
    double u,
    double height,
    bool large,
  ) {
    final name = collection.name;
    return Expanded(
      child: FilledButton(
        key: ValueKey('home-$name'),
        onPressed: phone.canChooseCollection
            ? () => phone.chooseCollection(collection)
            : null,
        style: FilledButton.styleFrom(
          backgroundColor: _linen,
          disabledBackgroundColor: _linen,
          foregroundColor: const Color(0xff131313),
          disabledForegroundColor: const Color(0xff131313),
          shape: RoundedRectangleBorder(
            borderRadius: BorderRadius.circular(6 * u),
          ),
          minimumSize: Size(0, height),
          padding: EdgeInsets.zero,
          tapTargetSize: MaterialTapTargetSize.shrinkWrap,
        ),
        child: large
            ? Text(name.toUpperCase(), textAlign: TextAlign.center)
            : Semantics(
                label: collection == Collection.women ? 'Women' : 'Men',
                child: _art(name, 251 * u, 72 * u),
              ),
      ),
    );
  }

  /// Plain words for a Home that cannot serve a shopper. No reason codes, no
  /// device or server detail and no guess at which piece of the network is at
  /// fault. The count is what separates a repeated failure from the first one,
  /// on screen and for a live region that only speaks again on a new label.
  String? _statusText() {
    final fitting = phone.fitting;
    return switch (fitting.phase) {
      Phase.reconciling => 'Connecting to the store...',
      Phase.blocked when fitting.issue == Issue.offline =>
        _retries == 0
            ? 'Offline. No store connection.'
            : 'Still offline after ${_tries(_retries)}.',
      Phase.blocked =>
        _retries == 0
            ? 'The store system could not continue.'
            : 'Still blocked after ${_tries(_retries)}.',
      Phase.locked when _retries > 0 => 'Sign in again to use this phone.',
      _ => null,
    };
  }

  String _tries(int count) => count == 1 ? '1 try' : '$count tries';

  /// The empty sky is the only flexible row, so the message is measured and
  /// taken out of the sky first. The collection buttons and the access link
  /// keep the place the owner gave them.
  double _measure(
    BuildContext context,
    String text,
    TextStyle style,
    double maxWidth,
  ) {
    final painter = TextPainter(
      text: TextSpan(
        text: text,
        style: DefaultTextStyle.of(context).style.merge(style),
      ),
      textAlign: TextAlign.center,
      textDirection: Directionality.of(context),
      textScaler: MediaQuery.textScalerOf(context),
    )..layout(maxWidth: math.max(0.0, maxWidth));
    final height = painter.height;
    painter.dispose();
    return height;
  }

  /// A status line above the access link, inside the existing scroll. It is
  /// not an overlay and never covers a control.
  Widget _status(String text, TextStyle style, double u, double gap) => Padding(
    padding: EdgeInsets.fromLTRB(36 * u, 0, 36 * u, gap),
    child: Semantics(
      key: const ValueKey('home-status'),
      container: true,
      liveRegion: true,
      label: text,
      child: ExcludeSemantics(
        child: Text(text, textAlign: TextAlign.center, style: style),
      ),
    ),
  );

  Widget _access(BuildContext context, double u, double height, bool large) {
    final phase = phone.fitting.phase;
    final login = phase == Phase.locked;
    final blocked = phase == Phase.blocked;
    final logout = phase == Phase.home;
    if (phone.signingOut || !(login || blocked || logout)) {
      return SizedBox(
        height: height,
        child: const Center(
          child: SizedBox.square(
            dimension: 18,
            child: CircularProgressIndicator(strokeWidth: 2, color: _linen),
          ),
        ),
      );
    }
    final label = login
        ? 'Sign in'
        : blocked
        ? 'Retry connection'
        : 'Sign out';
    return TextButton(
      key: ValueKey('home-access'),
      style: TextButton.styleFrom(
        minimumSize: Size(170, height),
        padding: EdgeInsets.zero,
        foregroundColor: _linen,
        tapTargetSize: MaterialTapTargetSize.shrinkWrap,
      ),
      onPressed: () async {
        if (login) {
          if (_retries > 0) setState(() => _retries = 0);
          phone.openAccess();
        } else if (blocked) {
          await phone.connect();
          if (!mounted) return;
          // Reaching Home clears the count, so nothing from this round is left
          // on screen after recovery and the next loss starts from the top.
          setState(() {
            _retries = phone.fitting.phase == Phase.home ? 0 : _retries + 1;
          });
        } else {
          try {
            await phone.requestSignOut(widget.confirmAndRevoke);
          } on Exception {
            if (context.mounted) {
              ScaffoldMessenger.maybeOf(context)?.showSnackBar(
                const SnackBar(
                  content: Text(
                    'Could not confirm sign out. Check the store connection.',
                  ),
                ),
              );
            }
          }
        }
      },
      child: login && !large
          ? Semantics(
              label: 'Sign in',
              hint: 'Store staff access',
              child: _art('signin', 510 * u, 96 * u),
            )
          : Text(
              label,
              style: TextStyle(
                fontSize: math.max(14, 42 * u),
                decoration: TextDecoration.underline,
                decorationColor: _linen,
              ),
            ),
    );
  }
}
