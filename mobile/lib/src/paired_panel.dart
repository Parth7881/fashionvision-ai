part of '../store_screens.dart';

class _PairedPanel extends StatefulWidget {
  const _PairedPanel({super.key, required this.fitting, this.look});
  final FittingCoordinator fitting;
  final String? look;
  @override
  State<_PairedPanel> createState() => _PairedPanelState();
}

class _PairedPanelState extends State<_PairedPanel> {
  PairSession? _session;
  Timer? _timer, _limit;
  String _stage = 'idle';
  String? _match;
  raster.Image? _image;
  bool _busy = false;

  void _clear() {
    _timer?.cancel();
    _limit?.cancel();
    final s = _session;
    _session = null;
    if (s != null) unawaited(s.close());
    _image?.dispose();
    _image = null;
    _match = null;
    _stage = 'closed';
  }

  void _stop() => setState(_clear);

  Future<void> _request(String action) async {
    if (_busy) return;
    if (action == 'open') {
      _session = widget.fitting.pair(widget.look);
      _limit = Timer(const Duration(seconds: 105), _stop);
    }
    final s = _session;
    if (s == null || !s.active) {
      _stop();
      return;
    }
    _busy = true;
    _timer?.cancel();
    setState(() {});
    try {
      final (stage, match, bytes) = await s.read(action, _match);
      try {
        if (!mounted || s != _session || !s.active) return;
        if (stage == 'rejected') {
          _stop();
          return;
        }
        if (bytes != null && (_image == null || _stage != stage)) {
          final codec = await raster.instantiateImageCodec(
            bytes,
            targetWidth: 768,
            allowUpscaling: false,
          );
          try {
            if (codec.frameCount != 1) throw const FormatException();
            final image = (await codec.getNextFrame()).image;
            if (!mounted || s != _session || !s.active) {
              image.dispose();
              return;
            }
            _image?.dispose();
            _image = image;
          } finally {
            codec.dispose();
          }
        } else if (stage != 'ready' && stage != 'issued') {
          _image?.dispose();
          _image = null;
        }
        _stage = stage;
        _match = match;
        _timer = Timer(
          Duration(milliseconds: stage == 'ready' ? 2500 : 1200),
          () => _request('status'),
        );
      } finally {
        bytes?.fillRange(0, bytes.length, 0);
      }
    } catch (_) {
      if (mounted && _session == s) _clear();
    } finally {
      _busy = false;
      if (mounted) setState(() {});
    }
  }

  @override
  void dispose() {
    _clear();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final shared = widget.look != null;
    final color = shared ? Colors.white : _ink;
    final label = switch (_stage) {
      'idle' =>
        shared
            ? 'Preview this shirt with your phone'
            : 'Keep the shirt preview on your phone',
      'issued' => 'Scan with your phone. Keep this code private.',
      'matched' => 'Only confirm if your phone shows $_match',
      'ready' => 'AI illustration only · check size separately',
      'closed' => 'Preview closed or unavailable',
      _ =>
        shared
            ? 'Continue on your phone'
            : 'Connected · only your phone shows the result',
    };
    return Column(
      mainAxisSize: MainAxisSize.min,
      children: [
        if (_image != null && _session?.active == true)
          SizedBox(
            height: _stage == 'ready' ? 280 : 220,
            child: RawImage(
              image: _image,
              fit: BoxFit.contain,
              filterQuality: _stage == 'issued'
                  ? FilterQuality.none
                  : FilterQuality.medium,
            ),
          ),
        const SizedBox(height: 10),
        Text(
          label,
          textAlign: TextAlign.center,
          style: _type(17, color: color, weight: 550),
        ),
        if (_stage == 'matched')
          FilledButton(
            key: const ValueKey('confirm-phone'),
            onPressed: _busy ? null : () => _request('confirm'),
            child: const Text('Numbers match'),
          ),
        if (_session != null)
          TextButton(
            key: const ValueKey('stop-pair'),
            onPressed: _stop,
            child: Text('Stop and clear', style: _type(16, color: color)),
          )
        else if (_stage == 'idle')
          FilledButton(
            key: const ValueKey('pair-phone'),
            onPressed: _busy ? null : () => _request('open'),
            child: const Text('Connect my phone'),
          ),
      ],
    );
  }
}
