import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:video_player_platform_interface/video_player_platform_interface.dart';
import '../tool/walkthrough.dart';
import 'analysis_test.dart' show TestPlayer;
import 'screens_test.dart' show tap;

void main() {
  testWidgets(
    'Debug walkthrough uses no credentials or camera and clears after a look',
    (t) async {
      final original = VideoPlayerPlatform.instance;
      VideoPlayerPlatform.instance = TestPlayer();
      addTearDown(() => VideoPlayerPlatform.instance = original);
      t.view.devicePixelRatio = 1;
      t.view.physicalSize = const Size(390, 844);
      addTearDown(t.view.reset);
      await t.pumpWidget(const Walkthrough());
      await t.pumpAndSettle();
      await tap(t, 'home-access');
      expect(find.byType(TextFormField), findsNothing);
      await t.tap(find.text('Open demo store'));
      await t.pumpAndSettle();
      await tap(t, 'home-men');
      await tap(t, 'occasion-traditional_festive');
      await tap(t, 'garment-kurta');
      await t.tap(find.text('Start'));
      await t.pump();
      expect(find.text('3'), findsOneWidget);
      await t.pump(const Duration(seconds: 3));
      await t.pump();
      expect(find.text('Finding your looks…'), findsOneWidget);
      await t.pump(const Duration(seconds: 3));
      await t.pumpAndSettle();
      await t.tap(find.text('Yes, show my looks'));
      await t.pumpAndSettle();
      expect(find.textContaining('Sample outfit'), findsOneWidget);
      expect(find.text('QR unavailable'), findsOneWidget);
      await tap(t, 'return-home');
      await tap(t, 'home-access');
      await tap(t, 'home-access');
      expect(find.text('Open demo store'), findsOneWidget);
    },
  );
}
