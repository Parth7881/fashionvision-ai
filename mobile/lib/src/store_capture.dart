part of '../store_screens.dart';

enum CaptureSignal { aligning, frontReady, sideReady, failed }

/// One attempt owned by one fitting. Emit readiness only for fresh, stable
/// evidence. Invalidate on permission loss, lens change or continuity loss.
/// take() must revalidate the still and, for side, the pair. No raw bytes or
/// automatic measurements cross this boundary. dispose() cancels pending work.
abstract interface class CaptureSession {
  /// Must match the announced scope and stay fixed for the entire attempt.
  bool get needsSide;
  Widget get preview;
  ValueListenable<CaptureSignal> get signal;
  Future<bool> take({required bool side});
  void dispose();
}

class _Capture extends StatefulWidget {
  const _Capture({
    super.key,
    required this.phone,
    required this.selection,
    required this.open,
    required this.pairOffer,
  });
  final StorePhone phone;
  final Selection selection;
  final CaptureSession Function(Selection)? open;
  final bool pairOffer;
  @override
  State<_Capture> createState() => _CaptureState();
}

class _CaptureState extends State<_Capture> {
  CaptureSession? camera;
  StorePhone? _captureOwner;
  int generation = 0;
  Timer? tick, deadline;
  int count = 0;
  bool side = false, taking = false, failed = false;
  bool editing = false;
  Inputs inputs = const Inputs();
  OutfitPreferences? _preferences;
  OutfitPreferences? get prefs =>
      widget.phone.outfits ? (_preferences ?? OutfitPreferences()) : null;

  bool get active =>
      mounted &&
      widget.phone.currentSelection == widget.selection &&
      widget.phone.fitting.phase == Phase.input;
  bool get ready =>
      camera?.signal.value ==
      (side ? CaptureSignal.sideReady : CaptureSignal.frontReady);

  // Android can pause drawing before Flutter unmounts this screen. Close
  // on the synchronous phone transition, including Back during a shutter.
  void _releaseIfInactive() {
    if (!active) _clear();
  }

  void _clear() {
    generation++;
    _captureOwner?.removeListener(_releaseIfInactive);
    _captureOwner = null;
    tick?.cancel();
    deadline?.cancel();
    final previous = camera;
    camera = null;
    previous?.signal.removeListener(_signal);
    previous?.dispose();
    count = 0;
    side = taking = false;
  }

  @override
  void didUpdateWidget(_Capture oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (oldWidget.pairOffer != widget.pairOffer ||
        widget.open == null ||
        oldWidget.phone != widget.phone) {
      _clear();
      failed = false;
    }
  }

  @override
  void dispose() {
    _clear();
    super.dispose();
  }

  void _retry() {
    _clear();
    if (active) setState(() => failed = true);
  }

  void _start(bool offeredPair) {
    if (!active ||
        editing ||
        camera != null ||
        widget.open == null ||
        widget.pairOffer != offeredPair)
      return;
    try {
      failed = false;
      camera = widget.open!(widget.selection);
      if (!active) {
        _clear();
        return;
      }
      _captureOwner = widget.phone..addListener(_releaseIfInactive);
      if (camera!.needsSide != offeredPair) return _retry();
      deadline = Timer(const Duration(seconds: 15), _retry);
      camera!.signal.addListener(_signal);
      _signal();
    } on Exception {
      _retry();
    }
  }

  void _signal() {
    if (!active || camera == null) return;
    if (camera!.needsSide != widget.pairOffer ||
        camera!.signal.value == CaptureSignal.failed)
      return _retry();
    if (taking) return;
    if (!ready) {
      tick?.cancel();
      count = 0;
    } else if (count == 0) {
      count = 3;
      tick = Timer.periodic(const Duration(seconds: 1), (timer) {
        if (!active || !ready) {
          timer.cancel();
          if (active) _signal();
          return;
        }
        setState(() => count--);
        if (count == 0) {
          timer.cancel();
          unawaited(_shutter());
        }
      });
    }
    setState(() {});
  }

  Future<void> _shutter() async {
    final attempt = camera!;
    final token = generation;
    if (attempt.needsSide != widget.pairOffer) return _retry();
    setState(() => taking = true);
    bool accepted;
    try {
      accepted = await attempt
          .take(side: side)
          .timeout(const Duration(seconds: 5));
    } on Exception {
      accepted = false;
    }
    if (!active || generation != token || !identical(camera, attempt)) return;
    if (!accepted || attempt.needsSide != widget.pairOffer) return _retry();
    if (side || !widget.pairOffer) {
      _clear();
      await widget.phone.fitting.rank(inputs, prefs);
      return;
    }
    side = true;
    taking = false;
    deadline?.cancel();
    deadline = Timer(const Duration(seconds: 15), _retry);
    _signal();
  }

  @override
  Widget build(BuildContext context) {
    final selection = widget.selection;
    final manual = const {
      'shirt',
      'trousers',
      'full_set',
    }.contains(selection.requestedType);
    final entered = inputs.chest != null || inputs.waist != null;
    if (editing) {
      return _ManualEntry(
        initial: inputs,
        chest: widget.phone.offersChest,
        waist: widget.phone.offersWaist,
        labels: widget.phone.trouserLabels,
        close: (value) {
          if (!active || !editing) return;
          setState(() {
            inputs = value;
            editing = false;
          });
        },
      );
    }
    final group = selection.collection;
    final occasion = Occasion.fromKey(selection.category);
    final index = occasion?.indexFor(group, selection.requestedType) ?? -1;
    final garment = selection.requestedType == 'full_set'
        ? 'Full set'
        : index < 0
        ? selection.requestedType.replaceAll('_', ' ')
        : occasion!.titles(group)[index];
    final live = camera != null;
    final hint = taking
        ? 'Checking your photo…'
        : ready
        ? 'Hold still'
        : side
        ? 'Turn sideways and keep your feet in view.'
        : 'Face the camera, head to toe in frame.';
    final available = widget.open != null;
    final pair = widget.pairOffer;
    final scope = pair
        ? 'Allow two photos for this fitting? Face the camera, then turn sideways. Each photo follows a countdown.'
        : 'Stand in full view. Start allows one front photo for this fitting.';
    return ColoredBox(
      color: _espresso,
      child: Stack(
        fit: StackFit.expand,
        children: [
          if (live)
            camera!.preview
          else if (occasion != null)
            Image.asset(
              '${occasion.art(group)}.png',
              fit: BoxFit.cover,
              alignment: Alignment.topCenter,
              excludeFromSemantics: true,
            ),
          DecoratedBox(
            decoration: BoxDecoration(
              gradient: LinearGradient(
                begin: Alignment.topCenter,
                end: Alignment.bottomCenter,
                colors: [
                  const Color(0xa8111010),
                  Colors.transparent,
                  Colors.transparent,
                  live ? const Color(0xc414100e) : const Color(0xff231911),
                  const Color(0xff231911),
                ],
                stops: [0, .2, live ? .51 : .35, live ? .86 : .8, 1],
              ),
            ),
          ),
          SafeArea(
            child: Stack(
              children: [
                Align(
                  alignment: Alignment.topCenter,
                  child: Padding(
                    padding: const EdgeInsets.all(10),
                    child: SizedBox(
                      height: 48,
                      child: Row(
                        children: [
                          IconButton(
                            tooltip: 'Back',
                            onPressed: widget.phone.back,
                            icon: _arrow(back: true, color: Colors.white),
                          ),
                          Expanded(
                            child: Center(
                              child: ColorFiltered(
                                colorFilter: const ColorFilter.mode(
                                  Colors.white,
                                  BlendMode.srcIn,
                                ),
                                child: _brand(),
                              ),
                            ),
                          ),
                          const SizedBox(width: 48),
                        ],
                      ),
                    ),
                  ),
                ),
                if (live) ...[
                  Positioned.fill(
                    top: 78,
                    bottom: 192,
                    left: 24,
                    right: 24,
                    child: CustomPaint(painter: _Corners(ready)),
                  ),
                  if (count > 0)
                    Center(
                      child: Semantics(
                        liveRegion: true,
                        child: TweenAnimationBuilder<double>(
                          key: ValueKey(count),
                          tween: Tween(begin: 1, end: 0),
                          duration: MediaQuery.disableAnimationsOf(context)
                              ? Duration.zero
                              : const Duration(seconds: 1),
                          builder: (context, value, _) => Container(
                            width: 130,
                            height: 130,
                            decoration: const BoxDecoration(
                              shape: BoxShape.circle,
                              color: Color(0x7319120e),
                            ),
                            child: Stack(
                              fit: StackFit.expand,
                              children: [
                                CircularProgressIndicator(
                                  value: value,
                                  strokeWidth: 3,
                                  color: const Color(0xffffb38f),
                                  backgroundColor: Colors.white38,
                                ),
                                Center(
                                  child: Text(
                                    '$count',
                                    textScaler: TextScaler.noScaling,
                                    style: _type(
                                      72,
                                      color: Colors.white,
                                      weight: 550,
                                    ),
                                  ),
                                ),
                              ],
                            ),
                          ),
                        ),
                      ),
                    ),
                ],
                Align(
                  alignment: Alignment.bottomCenter,
                  child: SingleChildScrollView(
                    padding: const EdgeInsets.fromLTRB(24, 32, 24, 24),
                    child: Column(
                      mainAxisSize: MainAxisSize.min,
                      crossAxisAlignment: CrossAxisAlignment.stretch,
                      children: [
                        Text(
                          live
                              ? (side
                                    ? '02   /   SIDE VIEW'
                                    : pair
                                    ? '01   /   FRONT VIEW'
                                    : 'FRONT VIEW')
                              : '${group.title}   /   ${occasion?.label ?? selection.category}'
                                    .toUpperCase(),
                          style: _type(
                            12,
                            color: const Color(0xffffb591),
                            weight: 600,
                            spacing: 1.4,
                          ),
                        ),
                        const SizedBox(height: 9),
                        if (!live)
                          Text(
                            garment,
                            style: _type(
                              43,
                              weight: 600,
                              color: Colors.white,
                              spacing: -1.2,
                            ),
                          ),
                        const SizedBox(height: 8),
                        Semantics(
                          liveRegion: true,
                          child: Text(
                            live
                                ? hint
                                : !available
                                ? 'Camera unavailable. You can still browse matching stock.'
                                : failed
                                ? 'Camera stopped. Try again or skip photos.\n$scope'
                                : scope,
                            style: _type(
                              live ? 21 : 17,
                              weight: 400,
                              color: Colors.white,
                              height: 1.35,
                            ),
                          ),
                        ),
                        if (!live && widget.phone.outfits)
                          _OutfitOptions(
                            options: widget.phone.outfitOptions,
                            initial: _preferences,
                            changed: (v) => _preferences = v,
                          ),
                        if (!live && manual)
                          Align(
                            alignment: Alignment.centerLeft,
                            child: TextButton.icon(
                              style: TextButton.styleFrom(
                                foregroundColor: const Color(0xffffc5a4),
                                minimumSize: const Size(48, 48),
                              ),
                              icon: _arrow(color: const Color(0xffffc5a4)),
                              onPressed: () {
                                if (active && camera == null)
                                  setState(() => editing = true);
                              },
                              label: Text(
                                entered
                                    ? 'Edit measurements'
                                    : 'Add measurements',
                                style: _type(
                                  17,
                                  color: const Color(0xffffc5a4),
                                  weight: 580,
                                ),
                              ),
                            ),
                          ),
                        const SizedBox(height: 22),
                        if (!live && available)
                          _action(
                            pair
                                ? (failed
                                      ? 'Retry front and side'
                                      : 'Start front and side')
                                : (failed ? 'Try again' : 'Start'),
                            () => _start(pair),
                            light: true,
                          ),
                        const SizedBox(height: 8),
                        if (live)
                          _action('Cancel', () => setState(_clear), light: true)
                        else
                          TextButton(
                            style: TextButton.styleFrom(
                              minimumSize: const Size(48, 48),
                            ),
                            onPressed: () {
                              if (active && !editing && camera == null)
                                widget.phone.fitting.rank(inputs, prefs);
                            },
                            child: Text(
                              'Continue without photos',
                              style: _type(16, color: Colors.white),
                            ),
                          ),
                      ],
                    ),
                  ),
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }
}

class _Corners extends CustomPainter {
  const _Corners(this.ready);
  final bool ready;
  @override
  void paint(Canvas canvas, Size size) {
    final paint = Paint()
      ..color = ready ? const Color(0xffaceccc) : const Color(0xffff947e)
      ..strokeWidth = 3
      ..style = PaintingStyle.stroke
      ..strokeCap = StrokeCap.round;
    for (final x in [1.0, -1.0]) {
      for (final y in [1.0, -1.0]) {
        canvas.save();
        canvas.translate(x > 0 ? 0 : size.width, y > 0 ? 0 : size.height);
        canvas.scale(x, y);
        canvas.drawPath(
          Path()
            ..moveTo(0, 30)
            ..lineTo(0, 14)
            ..quadraticBezierTo(0, 0, 14, 0)
            ..lineTo(30, 0),
          paint,
        );
        canvas.restore();
      }
    }
  }

  @override
  bool shouldRepaint(_Corners oldDelegate) => ready != oldDelegate.ready;
}

Widget _action(String label, VoidCallback run, {bool light = false}) =>
    FilledButton(
      onPressed: run,
      style: FilledButton.styleFrom(
        backgroundColor: light ? const Color(0xfff6efe6) : _espresso,
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(10)),
        minimumSize: const Size(48, 58),
      ),
      child: Text(
        label,
        textAlign: TextAlign.center,
        style: _type(18, weight: 600, color: light ? _espresso : Colors.white),
      ),
    );

class _Choice extends StatelessWidget {
  const _Choice(this.phone, this.hasQr);
  final bool hasQr;
  final StorePhone phone;
  @override
  Widget build(BuildContext context) {
    final fitting = phone.fitting;
    final empty = fitting.phase == Phase.empty;
    final n = fitting.summary?.count;
    if (n == null) return const Center(child: CircularProgressIndicator());
    return _paper(
      Center(
        child: SingleChildScrollView(
          padding: const EdgeInsets.all(22),
          child: Column(
            children: [
              Image.asset(
                'assets/collection/origami.png',
                width: 54,
                height: 56,
              ),
              const SizedBox(height: 13),
              _brand(),
              const SizedBox(height: 46),
              TweenAnimationBuilder<double>(
                tween: Tween(begin: 0, end: 1),
                duration: MediaQuery.disableAnimationsOf(context)
                    ? Duration.zero
                    : const Duration(milliseconds: 220),
                builder: (context, value, child) => Transform.translate(
                  offset: Offset(0, 16 * (1 - value)),
                  child: Opacity(opacity: value, child: child),
                ),
                child: Container(
                  padding: const EdgeInsets.fromLTRB(22, 34, 22, 20),
                  decoration: BoxDecoration(
                    color: Colors.white,
                    borderRadius: BorderRadius.circular(24),
                    boxShadow: const [
                      BoxShadow(
                        color: Color(0x120c243f),
                        blurRadius: 40,
                        offset: Offset(0, 14),
                      ),
                    ],
                  ),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    children: [
                      Text(
                        empty
                            ? 'NO MATCHES'
                            : n == 1
                            ? '1 LOOK READY'
                            : '$n LOOKS READY',
                        textAlign: TextAlign.center,
                        style: _type(
                          12,
                          weight: 650,
                          color: const Color(0xff995030),
                          spacing: 2,
                        ),
                      ),
                      const SizedBox(height: 14),
                      Semantics(
                        header: true,
                        liveRegion: true,
                        child: Text(
                          empty
                              ? 'No matching pieces'
                              : 'Show your looks on this screen?',
                          textAlign: TextAlign.center,
                          style: _type(
                            31,
                            weight: 620,
                            spacing: -.75,
                            color: _espresso,
                          ),
                        ),
                      ),
                      const SizedBox(height: 14),
                      Text(
                        empty
                            ? fitting.summary!.camera
                                  ? 'No reliable size in available stock. Check the capture or choose another style.'
                                  : 'Try a different selection.'
                            : !hasQr
                            ? fitting.summary!.camera
                                  ? 'Trial camera estimate. Fit is unverified. People nearby may see your looks.'
                                  : 'People nearby may see your looks. Phone sharing is unavailable.'
                            : 'People nearby may see your looks. Choose QR only for a private list on your phone.',
                        textAlign: TextAlign.center,
                        style: _type(
                          16,
                          height: 1.4,
                          color: _muted,
                          weight: 400,
                        ),
                      ),
                      const SizedBox(height: 30),
                      _action(
                        empty ? 'Try again' : 'Yes, show my looks',
                        empty ? phone.back : fitting.showOnPhone,
                      ),
                      const SizedBox(height: 10),
                      _action(
                        empty
                            ? 'Return to home screen'
                            : hasQr
                            ? 'No, QR only'
                            : 'No, keep private',
                        empty ? fitting.finish : fitting.privateOnly,
                        light: true,
                      ),
                    ],
                  ),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
