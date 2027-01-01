part of '../store_screens.dart';

/// Stay inside the authorized fitting subtree, including on pause or timeout.
class _GuestFlow extends StatefulWidget {
  const _GuestFlow({
    required this.phone,
    required this.qr,
    required this.preview,
    required this.thumbnail,
  });
  final StorePhone phone;
  final WidgetBuilder? qr;
  final Widget Function(Look)? preview, thumbnail;
  @override
  State<_GuestFlow> createState() => _GuestFlowState();
}

class _GuestFlowState extends State<_GuestFlow> {
  GuestSession? session;
  raster.Image? image;
  Timer? timer, limit;
  String stage = 'idle';
  String? code;
  bool busy = false;
  void clear() {
    timer?.cancel();
    limit?.cancel();
    session?.close();
    session = null;
    image?.dispose();
    image = null;
    code = null;
  }

  @override
  void dispose() {
    clear();
    super.dispose();
  }

  Future<void> open() async {
    if (busy) return;
    clear();
    final s = widget.phone.fitting.guestSession();
    if (s == null) return;
    session = s;
    setState(() {
      busy = true;
      stage = 'opening';
    });
    try {
      final bytes = await s.open();
      try {
        if (!mounted || !s.active) return;
        final codec = await raster.instantiateImageCodec(bytes);
        try {
          final bitmap = (await codec.getNextFrame()).image;
          if (!mounted || !s.active) {
            bitmap.dispose();
            return;
          }
          image = bitmap;
        } finally {
          codec.dispose();
        }
      } finally {
        bytes.fillRange(0, bytes.length, 0);
      }
      stage = 'issued';
      limit = Timer(const Duration(seconds: 60), () {
        if (!mounted || session != s || stage != 'issued') return;
        image?.dispose();
        image = null;
        setState(() {
          stage = 'checking';
        });
      });
      timer = Timer(const Duration(seconds: 2), check);
    } catch (_) {
      if (mounted && session == s) {
        clear();
        stage = 'failed';
      }
    } finally {
      if (mounted)
        setState(() {
          busy = false;
        });
    }
  }

  Future<void> check([bool? approve]) async {
    final s = session;
    if (busy || s == null || !s.active) return;
    timer?.cancel();
    setState(() {
      busy = true;
    });
    try {
      final (state, match) = await s.check(approve);
      if (!mounted || session != s || !s.active) return;
      stage = state;
      code = match;
      if (stage != 'issued') {
        limit?.cancel();
        image?.dispose();
        image = null;
      }
      if (stage == 'issued') timer = Timer(const Duration(seconds: 2), check);
      if (stage == 'closed') clear();
    } on NetworkFailure {
      if (mounted && session == s) {
        code = null;
        stage = 'unknown';
        image?.dispose();
        image = null;
      }
    } catch (_) {
      if (mounted && session == s) {
        clear();
        stage = 'failed';
      }
    } finally {
      if (mounted)
        setState(() {
          busy = false;
        });
    }
  }

  @override
  Widget build(BuildContext context) {
    final phone = widget.phone;
    if (stage == 'idle')
      return _Handoff(
        phone: phone,
        preview: widget.preview,
        thumbnail: widget.thumbnail,
        qr: phone.fitting.guest
            ? (_) => FilledButton(
                key: const ValueKey('guest-open'),
                onPressed: open,
                style: FilledButton.styleFrom(
                  padding: const EdgeInsets.symmetric(horizontal: 4),
                ),
                child: const Text('Get QR', textAlign: TextAlign.center),
              )
            : widget.qr,
      );
    final text = switch (stage) {
      'opening' => 'Preparing your private link…',
      'issued' => 'Scan with your phone',
      'checking' => 'Checking your scan…',
      'pending' => 'Do both phones show the same code?',
      'approved' => 'Your looks are on your phone',
      'closed' => 'Access cancelled',
      'unknown' => 'Connection interrupted',
      _ => 'Link expired or unavailable',
    };
    return _paper(
      Center(
        child: SingleChildScrollView(
          padding: const EdgeInsets.all(24),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              Text(
                text,
                textAlign: TextAlign.center,
                style: _type(25, weight: 650),
              ),
              const SizedBox(height: 18),
              if (stage == 'issued' &&
                  image != null &&
                  session?.active == true) ...[
                RawImage(
                  image: image,
                  width: 270,
                  height: 270,
                  fit: BoxFit.contain,
                  filterQuality: FilterQuality.none,
                ),
                const SizedBox(height: 16),
                const Text(
                  'Open the link and tap Connect within 60 seconds. Never share this code.',
                  textAlign: TextAlign.center,
                ),
              ],
              if (stage == 'pending' && session?.active == true) ...[
                Text(code!, style: _type(36, weight: 650, spacing: 5)),
                const Text(
                  'Approve only if the code matches your own phone. Your looks and sizes stay available for up to 10 minutes from connection.',
                  textAlign: TextAlign.center,
                ),
                const SizedBox(height: 18),
                FilledButton(
                  key: const ValueKey('guest-approve'),
                  onPressed: busy ? null : () => check(true),
                  child: const Text('Codes match · approve'),
                ),
              ],
              if (stage == 'approved')
                const Text(
                  'Finish here. Your phone keeps access until the original 10-minute window ends.',
                  textAlign: TextAlign.center,
                ),
              if (stage == 'pending' || stage == 'approved')
                OutlinedButton(
                  key: const ValueKey('guest-reject'),
                  onPressed: busy ? null : () => check(false),
                  child: Text(
                    stage == 'pending' ? 'Reject this phone' : 'Revoke access',
                  ),
                ),
              if (stage == 'unknown')
                FilledButton(
                  onPressed: busy ? null : () => check(),
                  child: const Text('Check access'),
                ),
              if (stage == 'failed' || stage == 'closed')
                FilledButton(
                  onPressed: busy ? null : open,
                  child: const Text('New QR'),
                ),
              const SizedBox(height: 12),
              if (stage != 'approved')
                TextButton(
                  onPressed: busy ? null : phone.fitting.backToChoice,
                  child: const Text('Cancel and go back'),
                ),
              FilledButton(
                onPressed: busy ? null : phone.fitting.finish,
                child: const Text('Finish'),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
