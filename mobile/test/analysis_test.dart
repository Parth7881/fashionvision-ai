import 'dart:async';

import 'package:fashionvision_mobile/store_phone.dart';
import 'package:flutter/widgets.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:video_player_platform_interface/video_player_platform_interface.dart';

import 'screens_test.dart' show Sample, mount, save, tap;

/// Records the commands sent to the platform. Hardware decoding is a separate check.
class TestPlayer extends VideoPlayerPlatform {
  TestPlayer({this.fail = false});
  final bool fail;
  late final events = StreamController<VideoEvent>(
    onCancel: () async {
      calls.add('cancel');
    },
  );
  final calls = <String>[];

  @override
  Future<void> init() async {}
  @override
  Future<void> setMixWithOthers(bool mixWithOthers) async {}
  @override
  Future<int> createWithOptions(VideoCreationOptions options) async {
    calls.add('asset ${options.dataSource.asset}');
    if (fail) {
      events.addError(
        PlatformException(code: 'video', message: 'decoder unavailable'),
      );
    } else {
      events.add(
        VideoEvent(
          eventType: VideoEventType.initialized,
          size: const Size(720, 1280),
          duration: const Duration(seconds: 10),
        ),
      );
    }
    return 1;
  }

  @override
  Stream<VideoEvent> videoEventsFor(int playerId) => events.stream;
  @override
  Future<void> dispose(int playerId) async {
    calls.add('dispose');
    await events.close();
  }

  @override
  Future<void> setVolume(int playerId, double volume) async {
    calls.add('volume $volume');
  }

  @override
  Future<void> setLooping(int playerId, bool looping) async {
    calls.add('loop $looping');
  }

  @override
  Future<void> play(int playerId) async {
    calls.add('play');
  }

  @override
  Future<void> setPlaybackSpeed(int playerId, double speed) async {}
  @override
  Future<void> pause(int playerId) async {}
  @override
  Future<Duration> getPosition(int playerId) async => Duration.zero;
  @override
  Widget buildViewWithOptions(VideoViewOptions options) =>
      const SizedBox.expand(key: ValueKey('video'));
}

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();
  setUpAll(() async {
    final font = FontLoader('Outfit')
      ..addFont(rootBundle.load('assets/fonts/Outfit.ttf'));
    await font.load();
  });
  for (final scenario in ['fast', 'slow', 'reduced', 'decoder']) {
    testWidgets('Analysis $scenario follows the job, never the video clock', (
      t,
    ) async {
      final saved = VideoPlayerPlatform.instance;
      final player = TestPlayer(fail: scenario == 'decoder');
      VideoPlayerPlatform.instance = player;
      addTearDown(() => VideoPlayerPlatform.instance = saved);
      final sample = Sample();
      final phone = await mount(t, sample, reduced: scenario == 'reduced');
      await phone.connect();
      await t.pumpAndSettle();
      await tap(t, 'home-men');
      await tap(t, 'occasion-formal');
      await tap(t, 'garment-formal_shirt');
      sample.device.pause('recommendations');
      final job = phone.fitting.rank();
      await t.pump();
      await t.pump(const Duration(milliseconds: 50));
      expect(find.text('Finding your looks…'), findsOneWidget);
      expect(phone.page, PhonePage.analysis);
      if (scenario == 'reduced') {
        expect(player.calls, isEmpty);
        await save(t, 'gallery-waiting-still');
      } else if (scenario == 'decoder') {
        expect(player.calls, isNot(contains('play')));
        expect(find.byKey(const ValueKey('video')), findsNothing);
      } else {
        expect(
          player.calls,
          containsAllInOrder([
            'asset assets/motion/thinking.mp4',
            'volume 0.0',
            'loop true',
            'play',
          ]),
        );
        expect(find.byKey(const ValueKey('video')), findsOneWidget);
      }
      if (scenario == 'slow') {
        await t.pump(const Duration(seconds: 21));
        expect(phone.page, PhonePage.analysis);
      }
      sample.device.release!.complete();
      await job;
      await t.pumpAndSettle();
      await t.pump(const Duration(milliseconds: 100));
      await t.idle();
      expect(phone.page, PhonePage.choice);
      expect(find.text('Finding your looks…'), findsNothing);
      if (scenario != 'reduced') expect(player.calls, contains('dispose'));
      await phone.fitting.finish();
      await t.pumpAndSettle();
    });
  }
}
