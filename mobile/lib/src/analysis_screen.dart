import 'dart:async';

import 'package:material_ui/material_ui.dart';
import 'package:video_player/video_player.dart';

/// Only mounted for Phase.ranking. Playback never completes a fitting.
class AnalysisScreen extends StatelessWidget {
  const AnalysisScreen({super.key});

  @override
  Widget build(BuildContext context) => ColoredBox(
    color: const Color(0xff221c18),
    child: SafeArea(
      child: Column(
        children: [
          Expanded(
            child: Center(
              child: AspectRatio(
                aspectRatio: 9 / 16,
                child: ExcludeSemantics(
                  child: Stack(
                    fit: StackFit.expand,
                    children: [
                      Image.asset(
                        'assets/motion/poster.jpg',
                        fit: BoxFit.cover,
                      ),
                      if (!MediaQuery.disableAnimationsOf(context))
                        const _WaitingClip(),
                    ],
                  ),
                ),
              ),
            ),
          ),
          Padding(
            padding: const EdgeInsets.fromLTRB(18, 12, 18, 22),
            child: Semantics(
              liveRegion: true,
              child: const Text(
                'Finding your looks…',
                textAlign: TextAlign.center,
                style: TextStyle(
                  fontFamily: 'Outfit',
                  fontSize: 17,
                  color: Color(0xfff2ede5),
                ),
              ),
            ),
          ),
        ],
      ),
    ),
  );
}

class _WaitingClip extends StatefulWidget {
  const _WaitingClip();
  @override
  State<_WaitingClip> createState() => _WaitingClipState();
}

class _WaitingClipState extends State<_WaitingClip> {
  final _player = VideoPlayerController.asset(
    'assets/motion/thinking.mp4',
    videoPlayerOptions: VideoPlayerOptions(mixWithOthers: true),
  );
  bool _ready = false;

  @override
  void initState() {
    super.initState();
    unawaited(_start());
  }

  Future<void> _start() async {
    try {
      await _player.initialize();
      if (!mounted) return;
      await _player.setVolume(0);
      if (!mounted) return;
      await _player.setLooping(true);
      if (!mounted) return;
      await _player.play();
      if (mounted) setState(() => _ready = true);
    } on Exception {
      // The still and live status remain available without a video decoder.
    }
  }

  @override
  void dispose() {
    unawaited(_player.dispose());
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => !_ready
      ? const SizedBox.shrink()
      : ValueListenableBuilder<VideoPlayerValue>(
          valueListenable: _player,
          child: VideoPlayer(_player),
          builder: (_, value, child) =>
              value.hasError ? const SizedBox.shrink() : child!,
        );
}
