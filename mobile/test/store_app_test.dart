import 'dart:async';

import 'package:fashionvision_mobile/fitting.dart';
import 'package:fashionvision_mobile/main.dart';
import 'package:fashionvision_mobile/staff_sign_in.dart';
import 'package:fashionvision_mobile/store_screens.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import 'device_stub.dart';

class Grant implements StoreGrant {
  final device = DeviceStub();
  List<String> get paths => device.paths;
  @override
  Future<Json> send(String path, {Json? body, String? key}) =>
      device.send(path, body: body, key: key);
  int revoked = 0, closed = 0;
  bool cancel = false;
  @override
  Future<void> revoke() async {
    revoked++;
  }

  @override
  Future<bool> confirmAndRevoke() async {
    if (cancel) return false;
    await revoke();
    return true;
  }

  @override
  void close() {
    closed++;
  }
}

Future<void> launch(
  WidgetTester t, [
  Enrol? enrol,
  EnrolWithBranchChoice? choosing,
]) async {
  t.view.devicePixelRatio = 1;
  t.view.physicalSize = const Size(390, 844);
  addTearDown(t.view.reset);
  t.binding.handleAppLifecycleStateChanged(AppLifecycleState.resumed);
  await t.pumpWidget(StoreApp(enrol: enrol, enrolWithBranchChoice: choosing));
  await t.pumpAndSettle();
}

Future<void> access(WidgetTester t) async {
  await t.tap(find.byKey(const ValueKey('home-access')));
  await t.pumpAndSettle();
}

Future<void> submit(WidgetTester t) async {
  final fields = find.byType(TextFormField);
  await t.enterText(fields.first, 'test@example.invalid');
  await t.enterText(fields.last, 'fixture');
  await t.ensureVisible(find.text('SIGN IN'));
  await t.tap(find.text('SIGN IN'));
  await t.pumpAndSettle();
}

class TimedGrant extends Grant implements ExpiringGrant {
  void Function()? expired;
  @override
  void onExpired(void Function() listener) => expired = listener;
}

/// A host for an owner of two stores. It enrols the exact id it is given and
/// nothing at all when the device declines to choose.
class ChoosingHost {
  ChoosingHost([this.gate]);
  final Future<void>? gate;
  final grant = Grant();
  final branches = <Branch>[
    (
      storeId: '3f1a6c52-8d44-4b0e-9a7c-2e5d10b8f6a3',
      name: 'Carnaby Street',
      role: 'owner',
    ),
    (
      storeId: 'c90d7b41-2f68-4d1a-8e53-7a04c6b29d15',
      name: 'Westfield North',
      role: 'owner',
    ),
  ];
  String? chosen;

  Future<StoreGrant?> enrol(
    String email,
    String password,
    StoreChooser choose,
  ) async {
    if (gate != null) await gate;
    chosen = await choose(branches);
    return chosen == null ? null : grant;
  }
}

final continueButton = find.byKey(const ValueKey('store-choice-continue'));

Finder tile(String name) =>
    find.ancestor(of: find.text(name), matching: find.byType(ListTile));

void main() {
  testWidgets('Blocked Home names the fault, each failed retry and recovery', (
    t,
  ) async {
    final grant = Grant()..device.offline = true;
    await launch(t, (_, _) async => grant);
    await access(t);
    await submit(t);

    // Signed in, but the first connection failed. The page must not be silent.
    final status = find.byKey(const ValueKey('home-status'));
    expect(find.text('Retry connection'), findsOneWidget);
    expect(
      t
          .widget<FilledButton>(find.byKey(const ValueKey('home-women')))
          .onPressed,
      isNull,
    );
    expect(
      t.getSemantics(status),
      isSemantics(label: 'Offline. No store connection.', isLiveRegion: true),
    );
    final place = t.getRect(find.byKey(const ValueKey('home-access')));

    // Two more offline taps. Each one has to read differently from the last,
    // or a live region that only speaks on a changed label stays quiet and the
    // retry looks like it did nothing.
    await access(t);
    expect(find.text('Still offline after 1 try.'), findsOneWidget);
    await access(t);
    expect(find.text('Still offline after 2 tries.'), findsOneWidget);
    expect(find.text('Offline. No store connection.'), findsNothing);
    expect(find.text('Retry connection'), findsOneWidget);
    expect(
      t.getRect(find.byKey(const ValueKey('home-access'))).top,
      moreOrLessEquals(place.top, epsilon: 0.5),
    );

    // Recovery: no message from the failures survives and Home works again.
    grant.device.offline = false;
    await access(t);
    expect(status, findsNothing);
    expect(find.text('Sign out'), findsOneWidget);
    expect(
      t
          .widget<FilledButton>(find.byKey(const ValueKey('home-women')))
          .onPressed,
      isNotNull,
    );
    expect(
      t.getRect(find.byKey(const ValueKey('home-access'))).top,
      moreOrLessEquals(place.top, epsilon: 0.5),
    );
  });

  testWidgets('Retry stays usable at 320x610 with enlarged text', (t) async {
    final grant = Grant()..device.offline = true;
    await launch(t, (_, _) async => grant);
    await access(t);
    await submit(t);
    t.view.physicalSize = const Size(320, 610);
    t.platformDispatcher.textScaleFactorTestValue = 1.3;
    addTearDown(t.platformDispatcher.clearTextScaleFactorTestValue);
    await t.pumpAndSettle();

    final retry = find.byKey(const ValueKey('home-access'));
    final status = find.byKey(const ValueKey('home-status'));
    expect(t.takeException(), isNull);
    expect(status, findsOneWidget);
    expect(t.getSize(retry).height, greaterThanOrEqualTo(48));
    // The message sits above the control instead of covering it.
    expect(t.getRect(status).bottom, lessThanOrEqualTo(t.getRect(retry).top));
    await t.ensureVisible(retry);
    await t.pumpAndSettle();
    await t.tap(retry);
    await t.pumpAndSettle();
    expect(find.text('Still offline after 1 try.'), findsOneWidget);
    expect(t.takeException(), isNull);
  });

  testWidgets('A host cannot offer both enrolment entry points', (t) async {
    expect(
      () => StoreApp(
        enrol: (_, _) async => null,
        enrolWithBranchChoice: (_, _, _) async => null,
      ),
      throwsAssertionError,
    );
  });

  testWidgets('Choosing a store enables Continue and enrols that exact id', (
    t,
  ) async {
    final host = ChoosingHost();
    await launch(t, null, host.enrol);
    await access(t);
    await submit(t);
    expect(find.text('Choose a store'), findsOneWidget);
    expect(find.text('Carnaby Street'), findsOneWidget);
    expect(find.textContaining(host.branches[1].storeId), findsNothing);
    expect(t.widget<TextButton>(continueButton).onPressed, isNull);
    expect(t.getSize(tile('Carnaby Street')).height, greaterThanOrEqualTo(48));
    await t.tap(find.text('Westfield North'));
    await t.pump();
    expect(t.widget<TextButton>(continueButton).onPressed, isNotNull);
    expect(t.widget<ListTile>(tile('Westfield North')).selected, isTrue);
    expect(t.widget<ListTile>(tile('Carnaby Street')).selected, isFalse);
    // A repeat tap must answer once and leave the page beneath in place.
    await t.tap(continueButton);
    await t.tap(continueButton, warnIfMissed: false);
    await t.pumpAndSettle();
    expect(host.chosen, host.branches[1].storeId);
    expect(find.text('Choose a store'), findsNothing);
    expect(find.text('Sign out'), findsOneWidget);
  });

  testWidgets('Cancel and Back keep the device locked', (t) async {
    final host = ChoosingHost();
    await launch(t, null, host.enrol);
    await access(t);
    await submit(t);
    await t.tap(find.byKey(const ValueKey('store-choice-cancel')));
    await t.pumpAndSettle();
    expect(host.chosen, isNull);
    expect(host.grant.paths, isEmpty);
    expect(find.text('Choose a store'), findsNothing);
    expect(find.text('Sign out'), findsNothing);
    expect(find.text('SIGN IN'), findsOneWidget);
    await submit(t);
    expect(find.text('Choose a store'), findsOneWidget);
    await t.binding.handlePopRoute();
    await t.pumpAndSettle();
    expect(host.chosen, isNull);
    expect(host.grant.paths, isEmpty);
    expect(find.text('Choose a store'), findsNothing);
    expect(find.text('SIGN IN'), findsOneWidget);
  });

  testWidgets('A stale request after Back never opens the chooser', (t) async {
    final gate = Completer<void>();
    final host = ChoosingHost(gate.future);
    await launch(t, null, host.enrol);
    await access(t);
    await submit(t);
    await t.tap(find.byTooltip('Back'));
    await t.pumpAndSettle();
    await access(t);
    gate.complete();
    await t.pumpAndSettle();
    expect(find.text('Choose a store'), findsNothing);
    expect(host.chosen, isNull);
    expect(host.grant.paths, isEmpty);
    expect(host.grant.closed, 0);
    expect(find.text('SIGN IN'), findsOneWidget);
  });

  testWidgets('A selection made after a trip away is ignored on return', (
    t,
  ) async {
    final host = ChoosingHost();
    await launch(t, null, host.enrol);
    await access(t);
    await submit(t);
    expect(find.text('Choose a store'), findsOneWidget);
    t.binding.handleAppLifecycleStateChanged(AppLifecycleState.inactive);
    await t.pumpAndSettle();
    // The attempt is retired, so its prompt leaves with it. Nothing stale is
    // left on screen to select, and the page beneath is not taken along.
    expect(find.text('Choose a store'), findsNothing);
    expect(continueButton, findsNothing);
    expect(tile('Carnaby Street'), findsNothing);
    t.binding.handleAppLifecycleStateChanged(AppLifecycleState.resumed);
    await t.pumpAndSettle();
    expect(find.text('Choose a store'), findsNothing);
    expect(continueButton, findsNothing);
    expect(host.chosen, isNull);
    expect(host.grant.paths, isEmpty);
    expect(host.grant.revoked, 0);
    expect(host.grant.closed, 0);
    expect(find.text('Sign out'), findsNothing);
    expect(find.text('SIGN IN'), findsNothing);
    expect(find.byKey(const ValueKey('home-access')), findsOneWidget);
    final men = t.widget<FilledButton>(find.byKey(const ValueKey('home-men')));
    expect(men.onPressed, isNull);
    final phone = t.widget<StoreScreens>(find.byType(StoreScreens)).phone;
    expect(phone.canChooseCollection, isFalse);
  });

  testWidgets('The chooser stays usable on a compact screen at large text', (
    t,
  ) async {
    final host = ChoosingHost();
    t.platformDispatcher.textScaleFactorTestValue = 1.6;
    addTearDown(t.platformDispatcher.clearTextScaleFactorTestValue);
    await launch(t, null, host.enrol);
    t.view.physicalSize = const Size(360, 640);
    await t.pumpAndSettle();
    await access(t);
    await submit(t);
    expect(find.text('Choose a store'), findsOneWidget);
    await t.ensureVisible(find.text('Westfield North'));
    await t.tap(find.text('Westfield North'));
    await t.pump();
    expect(t.getSize(tile('Westfield North')).height, greaterThanOrEqualTo(48));
    await t.ensureVisible(continueButton);
    await t.tap(continueButton);
    await t.pumpAndSettle();
    expect(host.chosen, host.branches[1].storeId);
    expect(find.text('Sign out'), findsOneWidget);
  });

  testWidgets('Expiry locks Home and retired grant callbacks are ignored', (
    t,
  ) async {
    final first = TimedGrant(), second = TimedGrant();
    final queue = [first, second];
    await launch(t, (_, _) async => queue.removeAt(0));
    await access(t);
    await submit(t);
    expect(find.text('Sign out'), findsOneWidget);
    final phone = t.widget<StoreScreens>(find.byType(StoreScreens)).phone;
    first.expired!();
    await t.pumpAndSettle();
    expect(phone.fitting.phase, Phase.locked);
    expect(phone.canChooseCollection, isFalse);
    expect(first.closed, 1);
    expect(find.text('Sign out'), findsNothing);
    await access(t);
    await submit(t);
    expect(find.text('Sign out'), findsOneWidget);
    first.expired!();
    await t.pumpAndSettle();
    expect(second.closed, 0);
    expect(find.text('Sign out'), findsOneWidget);
  });
  testWidgets('Default entry has no accepting account, credentials or stock', (
    t,
  ) async {
    await launch(t);
    final men = t.widget<FilledButton>(find.byKey(const ValueKey('home-men')));
    expect(men.onPressed, isNull);
    await access(t);
    expect(find.textContaining('needs store setup'), findsOneWidget);
    for (final field in t.widgetList<TextFormField>(
      find.byType(TextFormField),
    )) {
      expect(field.enabled, isFalse);
    }
    await t.binding.handlePopRoute();
    await t.pumpAndSettle();
    expect(find.byKey(const ValueKey('home-access')), findsOneWidget);
  });

  testWidgets('Cancel keeps session, verified sign out requires fresh grant', (
    t,
  ) async {
    final first = Grant(), second = Grant();
    final queue = [first, second];
    await launch(t, (email, password) async => queue.removeAt(0));
    await access(t);
    await submit(t);
    expect(find.text('Sign out'), findsOneWidget);
    first.cancel = true;
    await access(t);
    expect(first.closed, 0);
    first.cancel = false;
    await access(t);
    expect(first.revoked, 1);
    expect(first.closed, 1);
    await access(t);
    await submit(t);
    expect(second.paths.last, endsWith('catalogue'));
    expect(find.text('Sign out'), findsOneWidget);
  });

  testWidgets('Late approval cannot attach to a new sign-in attempt', (
    t,
  ) async {
    final pending = Completer<StoreGrant?>();
    final grant = Grant();
    await launch(t, (_, _) => pending.future);
    await access(t);
    await submit(t);
    await t.tap(find.byTooltip('Back'));
    await t.pumpAndSettle();
    await access(t);
    pending.complete(grant);
    await t.pumpAndSettle();
    expect(grant.revoked, 1);
    expect(grant.closed, 1);
    expect(grant.paths, isEmpty);
    expect(find.text('SIGN IN'), findsOneWidget);
  });

  testWidgets('Offline background cleanup cannot unlock via retry on resume', (
    t,
  ) async {
    final grant = Grant();
    await launch(t, (_, _) async => grant);
    await access(t);
    await submit(t);
    final phone = t.widget<StoreScreens>(find.byType(StoreScreens)).phone;
    expect(phone.canChooseCollection, isTrue);
    grant.device.offline = true;
    t.binding.handleAppLifecycleStateChanged(AppLifecycleState.inactive);
    await t.pumpAndSettle();
    t.binding.handleAppLifecycleStateChanged(AppLifecycleState.resumed);
    await t.pumpAndSettle();
    expect(phone.fitting.phase, Phase.locked);
    expect(grant.closed, 1);
    expect(find.text('Retry connection'), findsNothing);
    expect(phone.canChooseCollection, isFalse);
  });

  testWidgets('Expired device grant closes before a new store can sign in', (
    t,
  ) async {
    final denied = Grant()..device.deny = true;
    final valid = Grant();
    final queue = [denied, valid];
    await launch(t, (_, _) async => queue.removeAt(0));
    await access(t);
    await submit(t);
    expect(denied.closed, 1);
    expect(denied.paths, ['/v2/device/active-fitting']);
    expect(find.text('Sign out'), findsNothing);
    await access(t);
    await submit(t);
    expect(valid.paths.last, endsWith('/catalogue'));
    expect(find.text('Sign out'), findsOneWidget);
  });

  testWidgets(
    'Process restart closes the old fitting before showing new stock',
    (t) async {
      final grant = Grant()..device.revision = 1;
      await launch(t, (_, _) async => grant);
      await access(t);
      await submit(t);
      expect(grant.paths, [
        '/v2/device/active-fitting',
        '/v2/fittings/$fid/finish',
        '/v2/device/active-fitting',
        '/v3/capabilities',
        '/v1/catalogue',
      ]);
      expect(grant.device.revision, 0);
      expect(find.text('Sign out'), findsOneWidget);
    },
  );
}
