part of '../store_screens.dart';

class _Handoff extends StatelessWidget {
  const _Handoff({
    required this.phone,
    required this.qr,
    required this.preview,
    required this.thumbnail,
  });
  final StorePhone phone;
  final WidgetBuilder? qr;
  final Widget Function(Look)? preview, thumbnail;

  @override
  Widget build(BuildContext context) {
    final home = FilledButton(
      key: const ValueKey('return-home'),
      onPressed: phone.fitting.finish,
      style: FilledButton.styleFrom(
        backgroundColor: const Color(0xeb271b15),
        minimumSize: const Size(0, 48),
        padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 10),
        side: const BorderSide(color: Color(0x66ffebd9)),
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          _arrow(back: true, color: const Color(0xffffb890)),
          const SizedBox(width: 5),
          Flexible(
            child: Text(
              'Return to home screen',
              textAlign: TextAlign.center,
              style: _type(14.5, weight: 550, color: Colors.white),
            ),
          ),
        ],
      ),
    );
    // Private choice has no access to the result, preview or filmstrip builders.
    if (phone.page == PhonePage.privatePlaceholder) {
      return _paper(
        Column(
          children: [
            const SizedBox(height: 14),
            Row(
              children: [
                const SizedBox(width: 4),
                IconButton(
                  key: const ValueKey('private-back'),
                  tooltip: 'Back to display choice',
                  constraints: const BoxConstraints.tightFor(
                    width: 48,
                    height: 48,
                  ),
                  icon: _arrow(back: true, color: _ink),
                  onPressed: phone.back,
                ),
                Expanded(child: Center(child: home)),
                const SizedBox(width: 52),
              ],
            ),
            Expanded(
              child: Center(
                child: SingleChildScrollView(
                  primary: false,
                  padding: const EdgeInsets.fromLTRB(22, 18, 22, 64),
                  child: Column(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      if (phone.fitting.paired)
                        _PairedPanel(fitting: phone.fitting),
                      if (phone.fitting.guest)
                        _code(264)
                      else if (!phone.fitting.paired && qr != null) ...[
                        Text(
                          'Scan with your phone',
                          textAlign: TextAlign.center,
                          style: _type(27, weight: 640, spacing: -.6),
                        ),
                        const SizedBox(height: 10),
                        Text(
                          'Open the link in your browser\nto see your looks.',
                          textAlign: TextAlign.center,
                          style: _type(
                            17,
                            weight: 420,
                            color: _muted,
                            height: 1.36,
                          ),
                        ),
                        const SizedBox(height: 26),
                      ],
                      if (!phone.fitting.paired && !phone.fitting.guest)
                        _code(264),
                    ],
                  ),
                ),
              ),
            ),
          ],
        ),
      );
    }
    final results = phone.fitting.results;
    if (results == null || results.looks.isEmpty)
      return const SizedBox.shrink();
    return _LookGallery(
      fitting: phone.fitting,
      key: ValueKey(results.looks.first.id),
      recheck: phone.fitting.recheckDetails,
      looks: results.looks,
      camera: results.camera,
      home: home,
      code: _code,
      preview: preview,
      thumbnail: thumbnail,
    );
  }

  Widget _code(double size) => phone.fitting.guest && qr != null
      ? SizedBox(
          width: size,
          height: 64,
          child: Builder(builder: qr!),
        )
      : SizedBox.square(
          dimension: size,
          child: DecoratedBox(
            decoration: BoxDecoration(
              borderRadius: BorderRadius.circular(12),
              color: Colors.white,
              boxShadow: const [
                BoxShadow(
                  color: Color(0x240e0b09),
                  offset: Offset(0, 3),
                  blurRadius: 14,
                ),
              ],
            ),
            child: ClipRRect(
              borderRadius: BorderRadius.circular(12),
              child: qr == null
                  ? Center(
                      child: Text(
                        'QR unavailable',
                        textAlign: TextAlign.center,
                        style: _type(size > 100 ? 16 : 12),
                      ),
                    )
                  : Builder(builder: qr!),
            ),
          ),
        );
}

/// Scoped to one authorized result. No route or sheet can outlive this subtree.
class _LookGallery extends StatefulWidget {
  const _LookGallery({
    required this.fitting,
    super.key,
    required this.recheck,
    required this.looks,
    required this.camera,
    required this.home,
    required this.code,
    required this.preview,
    required this.thumbnail,
  });
  final bool camera;
  final FittingCoordinator fitting;
  final List<Look> looks;
  final Future<void> Function() recheck;
  final Widget home;
  final Widget Function(double) code;
  final Widget Function(Look)? preview, thumbnail;
  @override
  State<_LookGallery> createState() => _LookGalleryState();
}

class _LookGalleryState extends State<_LookGallery> {
  final _pages = PageController(keepPage: false);
  int _active = 0;
  bool _details = false;
  bool _checking = false;
  Timer? _nextCheck;
  // The preview action itself depends on stock, even with Details closed.
  // Include sold shirts so an inspected return can restore the action.
  bool get _stockVisible =>
      _details ||
      ((widget.fitting.previews || widget.fitting.paired) &&
          widget.looks[_active].items.any(
            (p) => p.role == ItemRole.requested && p.item.type == 'shirt',
          ));

  @override
  void initState() {
    super.initState();
    _schedule();
  }

  void _schedule() {
    if (_checking || !_stockVisible || widget.fitting.results == null) {
      _nextCheck?.cancel();
      return;
    }
    // Swiping through shirts must not postpone the next check.
    if (_nextCheck?.isActive ?? false) return;
    _nextCheck = Timer(const Duration(seconds: 10), _check);
  }

  void _closeDetails() {
    setState(() => _details = false);
    _schedule();
  }

  void _showDetails() {
    setState(() => _details = true);
    unawaited(_check());
  }

  Future<void> _check() async {
    if (_checking || !_stockVisible || widget.fitting.results == null) return;
    _nextCheck?.cancel();
    setState(() => _checking = true);
    await widget.recheck();
    if (!mounted) return;
    setState(() => _checking = false);
    _schedule();
  }

  int get _count => widget.looks.length;
  bool get _reduced => MediaQuery.disableAnimationsOf(context);

  @override
  void dispose() {
    _nextCheck?.cancel();
    _pages.dispose();
    super.dispose();
  }

  void _select(int i) {
    if (i == _active || !_pages.hasClients) return;
    if (_reduced || (i - _active).abs() > 1) {
      _pages.jumpToPage(i);
    } else {
      _pages.animateToPage(
        i,
        duration: const Duration(milliseconds: 300),
        curve: Curves.easeOutCubic,
      );
    }
  }

  @override
  Widget build(BuildContext context) {
    final safe = MediaQuery.paddingOf(context);
    final expandedText = MediaQuery.textScalerOf(context).scale(14) > 18;
    return ColoredBox(
      color: _espresso,
      child: Stack(
        fit: StackFit.expand,
        children: [
          PageView.builder(
            key: const ValueKey('look-pages'),
            controller: _pages,
            itemCount: _count,
            onPageChanged: (i) {
              _active = i;
              _closeDetails();
            },
            itemBuilder: (context, i) {
              final look = widget.looks[i];
              final photo = widget.preview?.call(look);
              if (i == _active && widget.fitting.canPreview(look.id)) {
                if (widget.fitting.paired) {
                  return SafeArea(
                    child: Padding(
                      padding: const EdgeInsets.fromLTRB(38, 88, 38, 110),
                      child: Center(
                        child: SingleChildScrollView(
                          child: _PairedPanel(
                            key: ValueKey(look.id),
                            fitting: widget.fitting,
                            look: look.id,
                          ),
                        ),
                      ),
                    ),
                  );
                }
                return _PreviewPanel(
                  key: ValueKey(look.id),
                  fitting: widget.fitting,
                  look: look.id,
                  original: photo,
                );
              }
              if (photo == null)
                return Center(
                  child: Text(
                    'Preview unavailable',
                    style: _type(18, color: Colors.white),
                  ),
                );
              return Semantics(
                label: 'Look ${i + 1} of $_count',
                image: true,
                child: ExcludeSemantics(
                  child: Stack(
                    fit: StackFit.expand,
                    children: [
                      // Extend the background behind controls. Preserve the full, uncropped outfit in front.
                      ClipRect(
                        child: ImageFiltered(
                          imageFilter: ui.ImageFilter.blur(
                            sigmaX: 16,
                            sigmaY: 16,
                          ),
                          child: Transform.scale(
                            scale: 1.24,
                            child: photo is Image
                                ? Image(
                                    image: photo.image,
                                    fit: BoxFit.cover,
                                    excludeFromSemantics: true,
                                  )
                                : const ColoredBox(color: _espresso),
                          ),
                        ),
                      ),
                      Padding(
                        padding: EdgeInsets.only(
                          top: safe.top + (expandedText ? 68 : 44),
                          bottom: safe.bottom + 68,
                        ),
                        child: _feather(photo),
                      ),
                    ],
                  ),
                ),
              );
            },
          ),
          const IgnorePointer(
            child: DecoratedBox(
              decoration: BoxDecoration(
                gradient: LinearGradient(
                  begin: Alignment.topCenter,
                  end: Alignment.bottomCenter,
                  colors: [
                    Color(0x4a1b100a),
                    Color(0x001b100a),
                    Color(0x001b100a),
                    Color(0x731b100a),
                    Color(0xf71b100a),
                  ],
                  stops: [0, .15, .73, .875, 1],
                ),
              ),
            ),
          ),
          SafeArea(
            child: Stack(
              fit: StackFit.expand,
              children: [
                Align(
                  alignment: Alignment.topCenter,
                  child: Padding(
                    padding: const EdgeInsets.fromLTRB(16, 12, 16, 0),
                    child: widget.home,
                  ),
                ),
                Positioned(
                  top: expandedText ? 100 : 76,
                  right: 14,
                  child: widget.code(
                    math.min(90, MediaQuery.sizeOf(context).width * .225),
                  ),
                ),
                if (_active > 0) _turn(false),
                if (_active + 1 < _count) _turn(true),
                Align(alignment: Alignment.bottomCenter, child: _controls()),
                if (_details) _information(),
              ],
            ),
          ),
        ],
      ),
    );
  }

  Widget _feather(Widget photo) {
    for (final vertical in [true, false]) {
      photo = ShaderMask(
        blendMode: BlendMode.dstIn,
        shaderCallback: (box) => LinearGradient(
          begin: vertical ? Alignment.topCenter : Alignment.centerLeft,
          end: vertical ? Alignment.bottomCenter : Alignment.centerRight,
          colors: const [
            Colors.transparent,
            Colors.white,
            Colors.white,
            Colors.transparent,
          ],
          stops: vertical ? const [0, .035, .965, 1] : const [0, .19, .81, 1],
        ).createShader(box),
        child: photo,
      );
    }
    return photo;
  }

  Widget _turn(bool next) => Align(
    alignment: next ? Alignment.centerRight : Alignment.centerLeft,
    child: Padding(
      padding: const EdgeInsets.symmetric(horizontal: 10),
      child: IconButton(
        key: ValueKey(next ? 'next-look' : 'previous-look'),
        tooltip: next ? 'Next look' : 'Previous look',
        onPressed: () => _select(_active + (next ? 1 : -1)),
        padding: EdgeInsets.zero,
        constraints: const BoxConstraints.tightFor(width: 54, height: 54),
        icon: RotatedBox(
          quarterTurns: next ? 0 : 2,
          child: const CustomPaint(size: Size.square(52), painter: _Forward()),
        ),
      ),
    ),
  );

  Widget _controls() => Padding(
    padding: const EdgeInsets.fromLTRB(12, 0, 12, 10),
    child: Column(
      mainAxisSize: MainAxisSize.min,
      children: [
        Row(
          mainAxisAlignment: MainAxisAlignment.spaceBetween,
          children: [
            Semantics(
              liveRegion: true,
              label: 'Look ${_active + 1} of $_count',
              excludeSemantics: true,
              child: Container(
                margin: const EdgeInsets.only(left: 4),
                padding: const EdgeInsets.symmetric(
                  horizontal: 12,
                  vertical: 7,
                ),
                decoration: BoxDecoration(
                  color: const Color(0xaf231a16),
                  borderRadius: BorderRadius.circular(18),
                ),
                child: Text(
                  '${(_active + 1).toString().padLeft(2, '0')}  /  ${_count.toString().padLeft(2, '0')}',
                  style: _type(
                    13,
                    weight: 580,
                    color: Colors.white,
                    spacing: .65,
                  ),
                ),
              ),
            ),
            TextButton(
              key: const ValueKey('look-details'),
              onPressed: _showDetails,
              style: TextButton.styleFrom(
                minimumSize: const Size(80, 48),
                padding: EdgeInsets.zero,
              ),
              child: Container(
                padding: const EdgeInsets.symmetric(
                  horizontal: 12,
                  vertical: 7,
                ),
                decoration: BoxDecoration(
                  color: const Color(0xaf231a16),
                  borderRadius: BorderRadius.circular(18),
                ),
                child: Row(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    Text(
                      'Details',
                      style: _type(14, weight: 520, color: Colors.white),
                    ),
                    const SizedBox(width: 5),
                    RotatedBox(
                      quarterTurns: 3,
                      child: _arrow(color: Colors.white),
                    ),
                  ],
                ),
              ),
            ),
          ],
        ),
        if (_count > 1)
          SizedBox(
            height: 70,
            child: LayoutBuilder(
              builder: (context, box) {
                final cell = math.min(56.0, (box.maxWidth - 14) / _count);
                return Row(
                  mainAxisAlignment: MainAxisAlignment.center,
                  children: [
                    for (var i = 0; i < _count; i++)
                      _tile(i, cell, i == _active),
                  ],
                );
              },
            ),
          ),
      ],
    ),
  );

  Widget _tile(int index, double width, bool selected) {
    final look = widget.looks[index];
    final photo = widget.thumbnail?.call(look);
    final time = _reduced ? Duration.zero : const Duration(milliseconds: 180);
    return Semantics(
      button: true,
      selected: selected,
      label: 'Look ${index + 1}',
      child: GestureDetector(
        behavior: HitTestBehavior.opaque,
        key: ValueKey('thumb-${index + 1}'),
        onTap: () => _select(index),
        child: Container(
          width: width + (selected ? 14 : 0),
          alignment: Alignment.center,
          child: AnimatedContainer(
            duration: time,
            height: selected ? 68 : 48,
            margin: const EdgeInsets.symmetric(horizontal: 2),
            padding: EdgeInsets.all(selected ? 2 : 0),
            decoration: BoxDecoration(
              borderRadius: BorderRadius.circular(9),
              border: Border.all(
                color: selected
                    ? const Color(0xffffdebe)
                    : const Color(0x64ffffff),
                width: selected ? 2 : 1,
              ),
            ),
            child: ClipRRect(
              borderRadius: BorderRadius.circular(selected ? 5 : 7),
              child: ExcludeSemantics(
                child: ColoredBox(
                  color: const Color(0xff675449),
                  child: SizedBox.expand(
                    child:
                        photo ??
                        Center(
                          child: Text(
                            '${index + 1}',
                            style: _type(12, color: Colors.white),
                          ),
                        ),
                  ),
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }

  Widget _information() => Stack(
    children: [
      ModalBarrier(
        color: Colors.black45,
        dismissible: true,
        onDismiss: _closeDetails,
        semanticsLabel: 'Close details',
      ),
      Align(
        alignment: Alignment.bottomCenter,
        child: Material(
          color: const Color(0xfffcf9f5),
          borderRadius: const BorderRadius.vertical(top: Radius.circular(26)),
          child: SingleChildScrollView(
            primary: false,
            padding: const EdgeInsets.fromLTRB(22, 12, 22, 20),
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                Row(
                  children: [
                    Expanded(
                      child: Text(
                        'Look ${_active + 1}',
                        style: _type(25, weight: 600),
                      ),
                    ),
                    TextButton(
                      onPressed: _closeDetails,
                      child: Text('Close', style: _type(16, weight: 550)),
                    ),
                  ],
                ),
                for (final piece in widget.looks[_active].items) _piece(piece),
              ],
            ),
          ),
        ),
      ),
    ],
  );
  Widget _piece(Piece piece) {
    final item = piece.item;
    final type = item.type.replaceAll('_', ' ');
    final size = piece.recommendedSize;
    final guidance = switch (piece.reason) {
      'incompatible_size_charts' =>
        'Size charts differ. Ask staff to check this style.',
      'ambiguous_range' =>
        'More than one size is possible. Ask staff to check.',
      _ => null,
    };
    return Container(
      width: double.infinity,
      decoration: const BoxDecoration(
        border: Border(top: BorderSide(color: Color(0x35263945))),
      ),
      padding: const EdgeInsets.symmetric(vertical: 16),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          if (piece.role == ItemRole.suggested)
            Text('This is suggested for you', style: _type(14, color: _muted)),
          Text('${item.brand}  ·  $type', style: _type(19, weight: 600)),
          const SizedBox(height: 7),
          Text(
            [
              item.colour,
              if (item.code != null) item.code!,
              if (_checking)
                'Checking stock…'
              else
                piece.available ? 'In stock' : 'Unavailable',
            ].join('  ·  '),
            style: _type(15, color: _muted),
          ),
          const SizedBox(height: 5),
          Text(switch (piece.status) {
            FitStatus.labelMatch => 'Requested label $size (${item.system})',
            FitStatus.chartMatch when _checking => 'Checking size…',
            FitStatus.chartMatch when !piece.available => 'Fit unconfirmed',
            FitStatus.chartMatch when widget.camera =>
              'Camera estimate · $size (${item.system}) · fit unverified',
            FitStatus.chartMatch => 'Size chart match · $size (${item.system})',
            FitStatus.unconfirmed => 'Fit unconfirmed',
          }, style: _type(15, color: _muted)),
          if (!_checking &&
              piece.available &&
              piece.status == FitStatus.unconfirmed &&
              guidance != null)
            Text(guidance, style: _type(15, color: _muted)),
        ],
      ),
    );
  }
}

/// Double light trail and two fine, interrupted arcs on a smoked lens.
class _Forward extends CustomPainter {
  const _Forward();
  @override
  void paint(Canvas canvas, Size size) {
    final c = size.center(Offset.zero);
    final paint = Paint()..color = const Color(0x98332721);
    canvas.drawCircle(c, 24, paint);
    paint
      ..style = PaintingStyle.stroke
      ..strokeWidth = 1
      ..color = const Color(0x91ffefd9);
    canvas.drawCircle(c, 23.5, paint);
    paint
      ..strokeCap = StrokeCap.round
      ..strokeJoin = StrokeJoin.round
      ..strokeWidth = 2.1
      ..color = const Color(0xffffbe8e);
    canvas.drawArc(
      Rect.fromCircle(center: c, radius: 25),
      -.81,
      1.62,
      false,
      paint,
    );
    for (final front in [false, true]) {
      final x = front ? 25.0 : 18.0;
      paint
        ..strokeWidth = front ? 2.6 : 1.8
        ..color = front ? Colors.white : const Color(0xd9ffbd90);
      final trail = Path()
        ..moveTo(x, 16.5)
        ..lineTo(x + 9, 24.5)
        ..quadraticBezierTo(x + 10.6, 26, x + 9, 27.5)
        ..lineTo(x, 35.5);
      canvas.drawPath(trail, paint);
    }
  }

  @override
  bool shouldRepaint(_Forward oldDelegate) => false;
}
