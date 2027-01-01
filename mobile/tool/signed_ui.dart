part of 'signed_loopback_test.dart';

/// The adapter produces only readiness events and a record of shutter calls.
class _InterruptedCamera implements CaptureSession {
  _InterruptedCamera(this.needsSide);
  @override
  final bool needsSide;
  final shots = <bool>[];
  @override
  Widget get preview => const SizedBox.expand();
  @override
  final ValueNotifier<CaptureSignal> signal = ValueNotifier(
    CaptureSignal.frontReady,
  );
  bool closed = false;

  @override
  Future<bool> take({required bool side}) async {
    if (closed || !needsSide) fail('Unexpected shutter call');
    shots.add(side);
    return true;
  }

  @override
  void dispose() {
    closed = true;
    scheduleMicrotask(signal.dispose);
  }
}

/// Bridge the widget clock to the local service. Requests are queued in fake
/// time, executed by the real enrolled transport during runAsync, and resolved
/// on the next pump. No request body or reply is fabricated or persisted.
class _UiTransport implements DeviceTransport {
  _UiTransport(this.device);
  final DeviceTransport device;
  final pending = <Future<void> Function()>[];
  int reads = 0;
  int requests = 0;
  String? lastRead;
  bool holdNextRank = false;
  void Function()? releaseRank;

  @override
  Future<Json> send(String path, {Json? body, String? key}) {
    requests++;
    final response = Completer<Json>();
    pending.add(() async {
      if (Uri.parse(path).path.endsWith('/shortlist')) {
        reads++;
        lastRead = path;
      }
      try {
        final reply = await device.send(path, body: body, key: key);
        if (holdNextRank && Uri.parse(path).path.endsWith('/recommendations')) {
          holdNextRank = false;
          releaseRank = () => response.complete(reply);
        } else {
          response.complete(reply);
        }
      } catch (error, trace) {
        response.completeError(error, trace);
      }
    });
    return response.future;
  }

  @override
  void close() => device.close();
}

void _registerUiTest(TestWidgetsFlutterBinding binding) {
  testWidgets('signed screens through local HTTP and PostgreSQL', (t) async {
    t.view.devicePixelRatio = 1;
    t.view.physicalSize = const Size(390, 844);
    addTearDown(t.view.reset);
    final fixture = (await t.runAsync(_Fixture.start))!;
    addTearDown(fixture.stop);
    _installSigner(binding, fixture, _Switch());
    final bridge = (await t.runAsync(
      () => HttpOverrides.runWithHttpOverrides(() async {
        final ready = await fixture.ready;
        final origin = Uri.parse('http://127.0.0.1:${ready['port']! as int}');
        final sessions = StoreSessions(
          origin: Uri.parse('https://device.fv.test.invalid'),
          authenticate: (_, _) async => (
            storeId: ready['store_id']! as String,
            jwt: ready['owner']! as String,
          ),
          revoke: (_, _, _) async => false,
          transport: (_, bearer) => DeviceHttp(origin, bearer),
        );
        final grant = await sessions.enrol('', '');
        if (grant == null) fail('Local enrolment failed');
        return _UiTransport(grant);
      }, _LoopbackOverrides()),
    ))!;
    final phone = StorePhone(bridge);
    _InterruptedCamera? camera;
    addTearDown(phone.dispose);
    phone.didChangeAppLifecycleState(AppLifecycleState.resumed);
    Future<void> mountStore({bool pair = false}) => t.pumpWidget(
      MaterialApp(
        home: MediaQuery(
          data: const MediaQueryData(
            size: Size(390, 844),
            disableAnimations: true,
          ),
          child: StoreScreens(
            phone: phone,
            pairOffer: pair,
            openCamera: (_) => camera = _InterruptedCamera(pair),
            verifyStaff: (_, _) async => false,
            confirmAndRevoke: () async => false,
          ),
        ),
      ),
    );
    await mountStore();
    Future<void> drain() async {
      await t.pump();
      for (var step = 0; bridge.pending.isNotEmpty; step++) {
        if (step >= 12) fail('Unbounded requests during one UI action');
        await t.runAsync(bridge.pending.removeAt(0));
        await t.pump();
      }
      await t.pumpAndSettle(
        const Duration(milliseconds: 40),
        EnginePhase.sendSemanticsUpdate,
        const Duration(seconds: 5),
      );
      expect(phone.fitting.issue, isNull);
    }

    Future<void> tap(Finder control) async {
      await t.ensureVisible(control);
      await t.pump();
      await t.tap(control);
      await drain();
    }

    Future<void> button(String key) => tap(find.byKey(ValueKey(key)));
    Future<void> text(String label) => tap(find.text(label));
    Future<void> systemBack() async {
      final channel = SystemChannels.navigation;
      final reply = await binding.defaultBinaryMessenger.handlePlatformMessage(
        channel.name,
        channel.codec.encodeMethodCall(const MethodCall('popRoute')),
        null,
      );
      expect(channel.codec.decodeEnvelope(reply!), isTrue);
    }

    Future<void> openSet() async {
      await button('home-men');
      await button('occasion-formal');
      await button('garment-full_set');
      expect(find.text('Add measurements'), findsOneWidget);
    }

    Future<void> inspect(int active, int ended, int entries, bool shown) async {
      final status = (await t.runAsync(() => fixture.call('fitting_state')))!;
      expect(status['active'], active);
      expect(status['ended'], ended);
      expect(status['entries'], entries);
      expect(
        status['stored'],
        entries,
        reason: 'Only current inputs may remain',
      );
      expect(status['shown'], shown);
      expect(status['stale_lists'], 0);
      expect(status['stale_hashes'], 0);
      // Ensure the checks see actual results before testing their removal.
      if (shown || active == 0) {
        expect(status['live_lists'], shown ? 1 : 0);
        expect(status['live_hashes'], shown ? 1 : 0);
      }
      if (active == 0) {
        _note(
          'closed visits $ended, active observations $entries, '
          'stored fixture observations ${status['stored']}',
        );
      }
    }

    // Probe the original authorization separately from widget-generated reads.
    // Only the status crosses back into the test. Never print a visit URL.
    Future<void> expectRevoked(String original, int expected) async {
      final status = await t.runAsync(() async {
        try {
          await bridge.device.send(original);
          return 200;
        } on ApiFailure catch (failure) {
          return failure.status;
        }
      });
      expect(status, expected);
    }

    final chest = find.byKey(const ValueKey('manual-chest'));
    final waist = find.byKey(const ValueKey('manual-waist'));
    const chart = 'Size chart match · M (alpha)';
    const label = 'Requested label 32 (waist-us)';
    const proceed = 'Continue without photos';
    const share = 'Yes, show my looks';
    unawaited(phone.connect());
    await drain();
    await openSet();
    await text('Add measurements');
    await t.enterText(chest, '98');
    await tap(find.text('cm').first);
    await text('Trouser label');
    await text('32 · waist-us');
    await text('Use measurements');
    await text(proceed);
    expect(bridge.reads, 0);
    await inspect(1, 0, 2, false);
    await text(share);
    await button('look-details');
    expect(find.text(chart), findsOneWidget);
    expect(find.text(label), findsOneWidget);
    expect(bridge.reads, 2);
    final firstRead = bridge.lastRead!;
    await inspect(1, 0, 2, true);

    // Stop before the network reply. No detail may survive even one frame.
    await systemBack();
    await t.pump();
    expect(bridge.pending, isNotEmpty);
    expect(find.text(chart), findsNothing);
    expect(find.text(label), findsNothing);
    expect(phone.fitting.results, isNull);
    await drain();
    await inspect(1, 0, 2, false);
    await expectRevoked(firstRead, 409);
    await text('No, keep private');
    expect(phone.page, PhonePage.privatePlaceholder);
    expect(find.text(chart), findsNothing);
    expect(find.text(label), findsNothing);
    expect(bridge.reads, 2);
    await inspect(1, 0, 2, false);
    await button('private-back');
    await systemBack();
    await drain();
    await inspect(1, 0, 0, false);
    await expectRevoked(firstRead, 409);

    // Same number as the label, but a body measurement outside the range.
    await text('Add measurements');
    await t.enterText(waist, '32');
    await tap(find.text('cm').last);
    await text('Use measurements');
    await text(proceed);
    expect(find.text('No matching pieces'), findsOneWidget);
    expect(bridge.reads, 2);
    await inspect(1, 0, 1, false);
    await text('Try again');
    await text('Add measurements');
    await t.enterText(waist, '32');
    await tap(find.text('in').last);
    await text('Use measurements');
    await text(proceed);
    await text(share);
    await button('look-details');
    expect(find.text('Fit unconfirmed'), findsOneWidget);
    expect(find.text('Size chart match · 32 (waist-us)'), findsOneWidget);
    final revisedRead = bridge.lastRead!;
    await text('Close');
    await button('return-home');
    await inspect(0, 1, 0, false);
    await expectRevoked(revisedRead, 404);

    // New shopper, same signed-in device. No inherited label or measurement.
    await openSet();
    await text('Add measurements');
    for (final field in [chest, waist]) {
      expect(t.widget<TextFormField>(field).controller!.text, isEmpty);
    }
    await text('Skip measurements');
    await text(proceed);
    await inspect(1, 1, 0, false);
    await expectRevoked(firstRead, 404);
    await text(share);
    await button('look-details');
    expect(find.text('Fit unconfirmed'), findsNWidgets(2));
    expect(find.textContaining('Size chart match'), findsNothing);
    expect(find.textContaining('Requested label'), findsNothing);
    expect(bridge.reads, 6);
    await text('Close');
    await button('return-home');
    await inspect(0, 2, 0, false);
    await expectRevoked(bridge.lastRead!, 404);
    expect(phone.canChooseCollection, isTrue);

    // Adjacent body ranges share one endpoint. The trouser request is
    // independent of the shirt, so only the shirt stays unconfirmed.
    await openSet();
    await text('Add measurements');
    await t.enterText(chest, '101');
    await tap(find.text('cm').first);
    await text('Trouser label');
    await text('32 · waist-us');
    await text('Use measurements');
    await text(proceed);
    await inspect(1, 2, 2, false);
    expect(bridge.reads, 6);
    await text(share);
    await button('look-details');
    expect(find.text('Fit unconfirmed'), findsOneWidget);
    expect(
      find.textContaining('More than one size is possible'),
      findsOneWidget,
    );
    expect(find.textContaining('Size chart match'), findsNothing);
    expect(find.text(label), findsOneWidget);
    expect(bridge.reads, 8);
    await text('Close');
    await button('return-home');
    await inspect(0, 3, 0, false);
    await expectRevoked(bridge.lastRead!, 404);

    // Withdraw the review while the first visit's input is on screen again.
    await openSet();
    await text('Add measurements');
    await t.enterText(chest, '98');
    await tap(find.text('cm').first);
    await text('Trouser label');
    await text('32 · waist-us');
    await text('Use measurements');
    await text(proceed);
    await text(share);
    await button('look-details');
    expect(find.text(chart), findsOneWidget);
    expect(bridge.reads, 10);
    final withdrawal = (await t.runAsync(
      () => fixture.call('withdraw_shirt_chart'),
    ))!;
    expect(withdrawal['withdrawn'], isTrue);
    await t.pump(const Duration(seconds: 10));
    expect(find.text(chart), findsNothing);
    expect(find.text('Checking size…'), findsOneWidget);
    await drain();
    expect(find.text('Fit unconfirmed'), findsOneWidget);
    expect(find.text(label), findsOneWidget);
    expect(bridge.reads, 11);
    await text('Close');
    await t.pump(const Duration(seconds: 11));
    expect(bridge.pending, isEmpty);
    await button('return-home');
    await inspect(0, 4, 0, false);
    await expectRevoked(bridge.lastRead!, 404);

    // A fresh visit cannot restore the withdrawn shirt match.
    await openSet();
    await text('Add measurements');
    await t.enterText(chest, '98');
    await tap(find.text('cm').first);
    await text('Trouser label');
    await text('32 · waist-us');
    await text('Use measurements');
    await text(proceed);
    await inspect(1, 4, 2, false);
    expect(bridge.reads, 11);
    await text(share);
    await button('look-details');
    expect(find.text('Fit unconfirmed'), findsOneWidget);
    expect(find.textContaining('Size chart match'), findsNothing);
    expect(find.text(label), findsOneWidget);
    expect(bridge.reads, 13);
    // Neither item has a chart match. Stock still needs a current read.
    expect(find.textContaining('In stock'), findsNWidgets(2));
    final corrected = (await t.runAsync(
      () => fixture.call('correct_shirt_label'),
    ))!;
    expect(corrected['corrected'], isTrue);
    await t.pump(const Duration(seconds: 10));
    expect(find.textContaining('In stock'), findsNothing);
    expect(find.textContaining('Checking stock'), findsNWidgets(2));
    await drain();
    expect(bridge.reads, 14);
    expect(find.textContaining('In stock'), findsOneWidget);
    expect(find.textContaining('Unavailable'), findsOneWidget);
    expect(find.text(label), findsOneWidget);
    await text('Close');
    await button('return-home');
    await inspect(0, 5, 0, false);
    await expectRevoked(bridge.lastRead!, 404);
    expect(camera, isNull);

    // Invalid input and a failed capture must both stay local. Only an
    // explicit opt-in to the manual route may submit the corrected value.
    await openSet();
    final initialRequests = bridge.requests;
    await text('Add measurements');
    await t.enterText(waist, '32,1.2');
    await tap(find.text('in').last);
    await text('Use measurements');
    expect(find.textContaining('positive number'), findsOneWidget);
    expect(bridge.requests, initialRequests);
    await t.enterText(waist, '32');
    await text('Use measurements');
    await t.ensureVisible(find.text('Start'));
    await t.tap(find.text('Start'));
    await t.pump();
    await t.pump(const Duration(seconds: 1));
    expect(camera!.closed, isFalse);
    camera!.signal.value = CaptureSignal.failed;
    await t.pump(const Duration(seconds: 4));
    await t.pumpAndSettle();
    expect(camera!.closed, isTrue);
    expect(find.text('Try again'), findsOneWidget);
    expect(bridge.requests, initialRequests);
    await inspect(1, 5, 0, false);
    await text(proceed);
    await inspect(1, 5, 1, false);
    expect(bridge.reads, 14);
    await text(share);
    await button('look-details');
    const waistMatch = 'Size chart match · 32 (waist-us)';
    expect(find.text(waistMatch), findsOneWidget);
    expect(find.text('Fit unconfirmed'), findsOneWidget);
    expect(find.textContaining('Requested label'), findsNothing);
    final manualRead = bridge.lastRead!;
    await text('Close');
    await button('return-home');
    await inspect(0, 6, 0, false);
    await expectRevoked(manualRead, 404);

    // Same device, next shopper. Lose focus with results on screen, and
    // hold the connection until the first redacted frame has been checked.
    await openSet();
    await text('Add measurements');
    for (final field in [chest, waist]) {
      expect(t.widget<TextFormField>(field).controller!.text, isEmpty);
    }
    await t.enterText(waist, '81.28');
    await tap(find.text('cm').last);
    await text('Use measurements');
    await text(proceed);
    await text(share);
    await button('look-details');
    expect(find.text(waistMatch), findsOneWidget);
    await inspect(1, 6, 1, true);
    await expectRevoked(manualRead, 404);
    final backgroundRead = bridge.lastRead!;
    phone.didChangeAppLifecycleState(AppLifecycleState.inactive);
    expect(phone.fitting.results, isNull);
    await t.pump();
    expect(bridge.pending, isNotEmpty);
    expect(find.text(waistMatch), findsNothing);
    await drain();
    await inspect(0, 7, 0, false);
    await expectRevoked(backgroundRead, 404);
    phone.didChangeAppLifecycleState(AppLifecycleState.resumed);
    await drain();
    expect(phone.fitting.phase, Phase.locked);
    expect(phone.canChooseCollection, isFalse);
    expect(find.text(waistMatch), findsNothing);

    // Simulate fresh staff access. Delay only delivery of the real HTTP
    // response so the observation has already committed when focus is lost.
    unawaited(phone.connect());
    await drain();
    await openSet();
    await text('Add measurements');
    await t.enterText(waist, '81.28');
    await tap(find.text('cm').last);
    await text('Use measurements');
    final priorReads = bridge.reads;
    bridge.holdNextRank = true;
    await text(proceed);
    expect(bridge.releaseRank, isNotNull);
    expect(phone.fitting.phase, Phase.ranking);
    await inspect(1, 7, 1, false);
    phone.didChangeAppLifecycleState(AppLifecycleState.inactive);
    await t.pump();
    expect(phone.fitting.phase, Phase.closing);
    expect(find.text(share), findsNothing);
    expect(phone.fitting.summary, isNull);
    phone.didChangeAppLifecycleState(AppLifecycleState.resumed);
    bridge.releaseRank!();
    bridge.releaseRank = null;
    await t.pump();
    expect(find.text(share), findsNothing);
    expect(phone.fitting.summary, isNull);
    expect(phone.fitting.results, isNull);
    await drain();
    expect(phone.fitting.phase, Phase.locked);
    expect(bridge.reads, priorReads);
    await inspect(0, 8, 0, false);

    // Interrupt an unsaved draft. It must disappear before the first
    // cleanup request is delivered, even without a prior inactive event.
    unawaited(phone.connect());
    await drain();
    await openSet();
    await text('Add measurements');
    expect(t.widget<TextFormField>(waist).controller!.text, isEmpty);
    await t.enterText(chest, '97.25');
    await t.pump();
    expect(t.widget<TextFormField>(chest).controller!.text, '97.25');
    await inspect(1, 8, 0, false);
    phone.didChangeAppLifecycleState(AppLifecycleState.paused);
    await t.pump();
    expect(bridge.pending, isNotEmpty);
    expect(chest, findsNothing);
    expect(find.text('97.25', skipOffstage: false), findsNothing);
    await drain();
    await inspect(0, 9, 0, false);
    phone.didChangeAppLifecycleState(AppLifecycleState.resumed);
    await drain();
    expect(phone.fitting.phase, Phase.locked);
    expect(bridge.reads, priorReads);
    // A front-only attempt must stay local. Even two accepted views must
    // never become a manual measurement in the signed store contract.
    await mountStore(pair: true);
    unawaited(phone.connect());
    await drain();
    for (final complete in [false, true]) {
      final ended = complete ? 10 : 9;
      await openSet();
      final requests = bridge.requests;
      await text('Start front and side');
      await t.pump(const Duration(seconds: 3));
      await t.pump();
      expect(camera!.shots, [false]);
      expect(bridge.requests, requests);
      await inspect(1, ended, 0, false);
      if (complete) {
        camera!.signal.value = CaptureSignal.sideReady;
        await t.pump(const Duration(seconds: 3));
        await drain();
        expect(camera!.shots, [false, true]);
      } else {
        await t.pump(const Duration(seconds: 16));
        await t.pump();
        expect(camera!.closed, isTrue);
        expect(camera!.shots, [false]);
        expect(find.text('Retry front and side'), findsOneWidget);
        expect(bridge.requests, requests);
        await inspect(1, ended, 0, false);
        await text(proceed);
      }
      expect(camera!.closed, isTrue);
      await inspect(1, ended, 0, false);
      await text(share);
      await button('look-details');
      expect(find.text('Fit unconfirmed'), findsNWidgets(2));
      expect(find.textContaining('Size chart match'), findsNothing);
      await inspect(1, ended, 0, true);
      final read = bridge.lastRead!;
      await text('Close');
      await button('return-home');
      await inspect(0, ended + 1, 0, false);
      await expectRevoked(read, 404);
    }
    _note(
      'eleven visits, pair timeout and completion, manual fallback, chart withdrawal, '
      'background lock, delayed rank, draft and retired data cleanup verified',
    );
  }, timeout: const Timeout(Duration(seconds: 180)));
}
