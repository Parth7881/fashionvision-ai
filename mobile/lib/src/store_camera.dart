part of '../store_screens.dart';

/// This route replaces the input form only in the opt-in supervised build.
class _StoreCamera extends StatefulWidget {
  const _StoreCamera({super.key, required this.phone, required this.selection});
  final StorePhone phone;
  final Selection selection;
  @override
  State<_StoreCamera> createState() => _StoreCameraState();
}

class _StoreCameraState extends State<_StoreCamera> {
  static const _name = 'fashionvision/store-camera';
  static const _depth = bool.fromEnvironment('FV_STORE_DEPTH');
  MethodChannel? _view;
  int _attempt = 0;
  OutfitPreferences? _preferences;
  bool _running = false, _busy = false;
  String? _setup, _error;
  String _hint = 'Face the camera. Keep arms clear.';
  Timer? _deadline;

  bool get active =>
      mounted &&
      widget.phone.currentSelection == widget.selection &&
      widget.phone.fitting.phase == Phase.input;

  @override
  void initState() {
    super.initState();
    widget.phone.addListener(_check);
  }

  void _check() {
    if (!active) _close();
  }

  void _close() {
    _attempt++;
    _deadline?.cancel();
    final view = _view;
    _view = null;
    _setup = null;
    _hint = '';
    view?.setMethodCallHandler(null);
    if (view != null) unawaited(_cancel(view));
    _running = _busy = false;
  }

  Future<void> _cancel(MethodChannel view) async {
    try {
      await view.invokeMethod<void>('cancel');
    } on Exception {
      // Native disposal and onPause independently unbind the camera.
    }
  }

  @override
  void dispose() {
    widget.phone.removeListener(_check);
    _close();
    super.dispose();
  }

  Future<void> _prepare() async {
    if (_busy || !active) return;
    final generation = ++_attempt;
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      final setup = await const MethodChannel(
        _name,
      ).invokeMethod<String>('prepare').timeout(const Duration(seconds: 8));
      if (setup == null || setup.isEmpty) throw const FormatException();
      if (active && generation == _attempt)
        setState(() {
          _setup = setup;
          _busy = false;
        });
    } catch (e) {
      if (active && generation == _attempt)
        setState(() {
          _busy = false;
          _error = e is PlatformException && e.code == 'permission'
              ? 'Allow camera access, then choose the garment again.'
              : 'Station unavailable. Ask staff to check the survey and camera setup.';
        });
    }
  }

  void _start() {
    if (!active || _busy || _setup == null || _running) return;
    final generation = ++_attempt;
    setState(() {
      _running = true;
      _error = null;
      _hint = 'FRONT · Keep your arms clear of your chest.';
    });
    _deadline = Timer(const Duration(seconds: 60), () => _failed(generation));
  }

  void _failed(int generation) {
    if (!active || generation != _attempt) return;
    setState(() {
      _close();
      _error =
          'No complete reading. Check all three markers, lighting and pose.';
    });
  }

  Future<void> _capture(int id, int generation) async {
    if (!active || generation != _attempt || _view != null || !_running) return;
    final view = _view = MethodChannel('$_name/$id');
    view.setMethodCallHandler((call) async {
      if (active &&
          generation == _attempt &&
          call.method == 'hint' &&
          call.arguments is String) {
        setState(() => _hint = call.arguments as String);
      }
    });
    try {
      final data = await view.invokeMapMethod<Object?, Object?>('capture');
      final buffer = data?['spans'];
      final stamps = data?['exposures_ns'];
      final CameraSections reading;
      try {
        if (!active || generation != _attempt) return;
        reading = CameraSections.fromNative(data!, requireDepth: _depth);
      } finally {
        // Clear the decoded channel buffer even on a late or invalid reply.
        if (buffer is List<int>) buffer.fillRange(0, buffer.length, 0);
        if (stamps is List<int>) stamps.fillRange(0, stamps.length, 0);
      }
      _close();
      await widget.phone.fitting.rankCamera(
        reading,
        preferences: widget.phone.outfits
            ? (_preferences ?? OutfitPreferences())
            : null,
      );
    } catch (_) {
      _failed(generation);
    }
  }

  @override
  Widget build(BuildContext context) {
    if (!const {
      'shirt',
      'trousers',
      'full_set',
    }.contains(widget.selection.requestedType)) {
      return _paper(
        SingleChildScrollView(
          padding: const EdgeInsets.all(20),
          child: Column(
            children: [
              _header(widget.phone),
              Text(
                'Camera sizing is available for shirts and trousers only.',
                style: _type(20),
              ),
              _action('Choose another garment', widget.phone.back),
            ],
          ),
        ),
      );
    }
    final generation = _attempt;
    if (_running) {
      return SafeArea(
        child: Column(
          children: [
            Expanded(
              child: AndroidView(
                key: ValueKey(generation),
                viewType: _name,
                onPlatformViewCreated: (id) => _capture(id, generation),
              ),
            ),
            Padding(
              padding: const EdgeInsets.all(16),
              child: Semantics(
                liveRegion: true,
                child: Text(
                  _hint,
                  style: _type(23, weight: 620),
                  textAlign: TextAlign.center,
                ),
              ),
            ),
            _action('Cancel and clear', widget.phone.back),
            const SizedBox(height: 16),
          ],
        ),
      );
    }
    return _paper(
      SingleChildScrollView(
        padding: const EdgeInsets.all(20),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            _header(widget.phone),
            const SizedBox(height: 24),
            Text(
              _depth ? 'Station size check' : 'Camera size trial',
              style: _type(31, weight: 620),
            ),
            const SizedBox(height: 16),
            Text(
              'One consenting adult in fitted clothing. Keep three pink marks visible on the left. Face the rear camera, then turn 90° when SIDE appears. Hold still for each view.',
              style: _type(17, height: 1.4),
            ),
            const SizedBox(height: 16),
            Text(
              _depth
                  ? 'The phone sends chest and waist spans, station settings and four frame times. Separate station sensors check depth. The phone saves no photos. Fit is unverified. Cancel anytime. The phone camera stops within 60 seconds.'
                  : 'Video stays on this phone. The store service receives chest and waist spans and station settings to estimate sizes. No photo is saved. Fit is unverified. Cancel anytime. Camera stops within 60 seconds.',
              style: _type(16, height: 1.4),
            ),
            if (widget.phone.outfits)
              _OutfitOptions(
                options: widget.phone.outfitOptions,
                initial: _preferences,
                changed: (v) => _preferences = v,
              ),
            if (_setup != null)
              Padding(
                padding: const EdgeInsets.only(top: 16),
                child: Text(_setup!, style: _type(16)),
              ),
            if (_error != null)
              Padding(
                padding: const EdgeInsets.only(top: 16),
                child: Text(_error!, style: _type(16, weight: 600)),
              ),
            const SizedBox(height: 24),
            if (_busy)
              const Center(child: CircularProgressIndicator())
            else if (_setup == null)
              _action('Check camera access', _prepare)
            else
              _action('I consent and start', _start),
            const SizedBox(height: 12),
            _action('Cancel', widget.phone.back, light: true),
          ],
        ),
      ),
    );
  }
}
