part of '../store_screens.dart';

class _PreviewPanel extends StatefulWidget {
  const _PreviewPanel({
    super.key,
    required this.fitting,
    required this.look,
    this.original,
  });
  final FittingCoordinator fitting;
  final String look;
  final Widget? original;
  @override
  State<_PreviewPanel> createState() => _PreviewPanelState();
}

class _PreviewPanelState extends State<_PreviewPanel> {
  PreviewSession? _session;
  raster.Image? _photo;
  Timer? _expire;
  bool _ended = false;

  void _clear() {
    _expire?.cancel();
    _session?.cancel();
    _session = null;
    _photo?.dispose();
    _photo = null;
    _ended = true;
  }

  void _stop() => setState(_clear);

  Future<void> _start() async {
    if (_session != null || _ended) return;
    final session = widget.fitting.requestPreview(widget.look);
    if (session == null) return;
    setState(() => _session = session);
    _expire = Timer(const Duration(seconds: 55), _stop);
    final bytes = await session.generate();
    if (!mounted || session != _session) {
      bytes?.fillRange(0, bytes.length, 0);
      return;
    }
    if (bytes == null || !session.active) {
      _stop();
      return;
    }
    try {
      final codec = await raster.instantiateImageCodec(
        bytes,
        targetWidth: 768,
        allowUpscaling: false,
      );
      try {
        if (codec.frameCount != 1) throw const FormatException();
        final frame = await codec.getNextFrame();
        if (!mounted || !session.active || _session != session) {
          frame.image.dispose();
          return;
        }
        setState(() => _photo = frame.image);
      } finally {
        codec.dispose();
      }
    } catch (_) {
      if (mounted && _session == session) _stop();
    } finally {
      bytes.fillRange(0, bytes.length, 0);
    }
  }

  @override
  void dispose() {
    _clear();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final active = _session?.active ?? false;
    final ready = active && _photo != null;
    return SafeArea(
      child: Padding(
        padding: const EdgeInsets.fromLTRB(54, 110, 54, 120),
        child: Column(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            if (ready)
              Expanded(
                child: RawImage(image: _photo, fit: BoxFit.contain),
              )
            else if (widget.original != null)
              Flexible(child: widget.original!),
            Flexible(
              child: SingleChildScrollView(
                primary: false,
                child: Column(
                  children: [
                    Text(
                      ready
                          ? 'AI shirt preview · fit may differ'
                          : active
                          ? 'Preparing your preview…'
                          : _ended
                          ? 'Preview closed or unavailable. Check item details.'
                          : 'Allow the approved photo to be processed for this shirt and shown on this store screen?',
                      textAlign: TextAlign.center,
                      style: _type(15, color: Colors.white),
                    ),
                    const SizedBox(height: 8),
                    if (!_ended)
                      FilledButton(
                        key: const ValueKey('preview-action'),
                        onPressed: active ? _stop : _start,
                        child: Text(
                          active ? 'Hide and stop' : 'Allow and preview',
                        ),
                      ),
                  ],
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}
