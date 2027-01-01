/// Opt-in Android pilot entry point. Production `main` stays locked.
///
/// Build with `--target lib/pilot.dart` and three dart-defines:
/// FV_STAFF_URL and FV_API_URL (distinct bare https origins) plus
/// FV_STAFF_PUBLISHABLE_KEY. Every value is validated here, before a frame is
/// drawn, by building the real sign-in adapter: anything missing or malformed
/// launches the locked store app, so a mistyped build can never reach a shop
/// floor with a half configured enrolment provider.
library;

import 'package:flutter/foundation.dart' show ValueListenable;
import 'package:material_ui/material_ui.dart';

import 'fitting.dart';
import 'main.dart' hide main;
import 'staff_sign_in.dart';
import 'store_session.dart';

/// One owner sign-in attempt. The chooser belongs to that attempt alone and
/// is never captured by anything that outlives it.
typedef StaffAuth =
    Future<OwnerProof?> Function(
      String email,
      String password,
      StoreChooser choose,
    );

void main() => runApp(pilotApp());

/// Returns the configured pilot host, or the locked app on any bad value.
StoreApp pilotApp({
  String staffUrl = const String.fromEnvironment('FV_STAFF_URL'),
  String apiUrl = const String.fromEnvironment('FV_API_URL'),
  String publishableKey = const String.fromEnvironment(
    'FV_STAFF_PUBLISHABLE_KEY',
  ),
  StaffAuth? signIn,
  DeviceTransport Function(Uri origin, String bearer)? transport,
  DateTime Function()? now,
}) {
  final pilot = _Pilot.configure(
    staffUrl: staffUrl,
    apiUrl: apiUrl,
    publishableKey: publishableKey,
    signIn: signIn,
    transport: transport,
    now: now,
  );
  if (pilot == null) return const StoreApp();
  return StoreApp(
    navigatorKey: pilot.navigator,
    enrolWithBranchChoice: pilot.enrol,
  );
}

final class _Pilot {
  _Pilot._({
    required Uri backend,
    required StaffAuth signIn,
    required DeviceTransport Function(Uri origin, String bearer) transport,
    required DateTime Function()? now,
  }) : _backend = backend,
       _signIn = signIn,
       _transport = transport {
    _sessions = StoreSessions(
      origin: backend,
      authenticate: _authenticate,
      revoke: _revoke,
      abandon: _abandon,
      transport: transport,
      now: now,
    );
  }

  static _Pilot? configure({
    required String staffUrl,
    required String apiUrl,
    required String publishableKey,
    StaffAuth? signIn,
    DeviceTransport Function(Uri origin, String bearer)? transport,
    DateTime Function()? now,
  }) {
    try {
      final provider = Uri.parse(staffUrl);
      final backend = Uri.parse(apiUrl);
      // Refuses a blank, relative, credential bearing, plaintext or shared
      // origin, and any key that is not a modern publishable project key.
      StaffSignIn(
        provider: provider,
        backend: backend,
        publishableKey: publishableKey,
        chooseStore: (_) async => null,
      );
      return _Pilot._(
        backend: backend,
        signIn:
            signIn ??
            ((email, password, choose) => StaffSignIn(
              provider: provider,
              backend: backend,
              publishableKey: publishableKey,
              chooseStore: choose,
              // The enrolment lookup is backend traffic, so it travels on the
              // same transport as every other API call, pilot host included.
              transportFactory: transport ?? DeviceHttp.new,
            ).authenticate(email, password)),
        transport: transport ?? DeviceHttp.new,
        now: now,
      );
    } on Object {
      return null;
    }
  }

  final Uri _backend;
  final StaffAuth _signIn;
  final DeviceTransport Function(Uri origin, String bearer) _transport;
  final navigator = GlobalKey<NavigatorState>();
  late final StoreSessions _sessions;
  StoreChooser? _choosing;
  PendingGrant? _active;

  /// One listenable for every prompt: false once the tracked grant lapses or
  /// is replaced, so no prompt has to leave a listener on the grant itself.
  final _alive = ValueNotifier<bool>(false);

  /// One enrolment at a time. An overlapping attempt is refused until the
  /// first is adopted or abandoned, and the chooser is live only for the
  /// attempt that supplied it.
  Future<StoreGrant?> enrol(
    String email,
    String password,
    StoreChooser choose,
  ) async {
    if (_choosing != null) return null;
    _choosing = choose;
    _active = null;
    _alive.value = false;
    try {
      final grant = await _sessions.enrol(email, password);
      if (grant is PendingGrant) _track(grant);
      return grant;
    } finally {
      _choosing = null;
    }
  }

  /// One expiry listener per grant rather than one per prompt: a cancelled
  /// prompt must not leave a settled closure behind on a grant that outlives
  /// it.
  void _track(PendingGrant grant) {
    _active = grant;
    _alive.value = true;
    if (grant is ExpiringGrant) {
      (grant as ExpiringGrant).onExpired(() {
        if (identical(_active, grant)) _alive.value = false;
      });
    }
  }

  Future<OwnerProof?> _authenticate(String email, String password) async {
    final choose = _choosing;
    return choose == null ? null : _signIn(email, password, choose);
  }

  /// Explicit staff logout. The phone never revokes its own token: a freshly
  /// re-authenticated owner of this exact store does it administratively.
  Future<bool> _revoke(String storeId, String deviceId, bool confirm) async {
    final grant = _active;
    if (!confirm || grant == null || !grant.live) return false;
    final proof = await _confirmOwner(storeId);
    if (proof == null) return false;
    // The grant may have lapsed or been shut down while the owner typed.
    if (!identical(_active, grant) || !grant.live) return false;
    await ownerLogout(_backend, proof, deviceId, transport: _transport);
    return true;
  }

  /// A device that was issued but never adopted is discarded with the proof
  /// that set it up, because no owner is standing at the phone by then.
  Future<void> _abandon(OwnerProof proof, String deviceId) =>
      ownerLogout(_backend, proof, deviceId, transport: _transport);

  /// Expiry or a replaced enrolment retires the prompt through `_alive`,
  /// leaving the foreground retires it inside the prompt, and either way the
  /// answer is dropped rather than turned into a late revocation.
  Future<OwnerProof?> _confirmOwner(String storeId) async {
    final context = navigator.currentContext;
    if (context == null) return null;
    return showDialog<OwnerProof>(
      context: context,
      useSafeArea: true,
      barrierDismissible: false,
      builder: (context) => _OwnerPrompt(
        alive: _alive,
        verify: (email, password) => _reauthenticate(storeId, email, password),
      ),
    );
  }

  /// The chooser answers with the enrolled store only, so an owner of several
  /// branches cannot sign the wrong one out. The returned proof is checked
  /// again for the single branch case, where no choice is ever offered.
  Future<OwnerProof?> _reauthenticate(
    String storeId,
    String email,
    String password,
  ) async {
    final proof = await _signIn(
      email,
      password,
      (owned) async => owned.any((b) => b.storeId == storeId) ? storeId : null,
    );
    return proof != null && proof.storeId == storeId ? proof : null;
  }
}

/// Fresh owner credentials for one administrative sign out. Nothing is
/// echoed, kept or carried out of this prompt except a verified proof.
class _OwnerPrompt extends StatefulWidget {
  const _OwnerPrompt({required this.alive, required this.verify});
  final ValueListenable<bool> alive;
  final Future<OwnerProof?> Function(String email, String password) verify;

  @override
  State<_OwnerPrompt> createState() => _OwnerPromptState();
}

class _OwnerPromptState extends State<_OwnerPrompt>
    with WidgetsBindingObserver {
  final _email = TextEditingController();
  final _password = TextEditingController();
  bool _busy = false;
  bool _failed = false;
  bool _answered = false;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addObserver(this);
    widget.alive.addListener(_checkGrant);
    _checkGrant();
  }

  @override
  void dispose() {
    WidgetsBinding.instance.removeObserver(this);
    widget.alive.removeListener(_checkGrant);
    _email.dispose();
    _password.dispose();
    super.dispose();
  }

  /// A shared phone must not hold a half typed owner password across a trip
  /// to the background, so leaving the foreground abandons the prompt.
  @override
  void didChangeAppLifecycleState(AppLifecycleState state) {
    if (state != AppLifecycleState.resumed) _close(null);
  }

  /// A grant that ended can no longer be signed out, so the prompt leaves
  /// after the frame that carried the change rather than lingering.
  void _checkGrant() {
    if (_answered || widget.alive.value) return;
    WidgetsBinding.instance.addPostFrameCallback((_) => _close(null));
    // An idle app schedules no frame of its own, so ask for the one that
    // will carry this callback.
    WidgetsBinding.instance.ensureVisualUpdate();
  }

  /// Removes this prompt alone: a pop would carry whatever sits on top at
  /// that moment. One answer per prompt, credentials cleared on the way out.
  void _close(OwnerProof? proof) {
    if (_answered || !mounted) return;
    final route = ModalRoute.of<OwnerProof>(context);
    if (route is! DialogRoute<OwnerProof> || !route.isActive) return;
    // Back may already have taken this prompt away while the answer was in
    // flight: a late proof is dropped rather than popping whatever now sits
    // on top.
    final deliver = proof != null && route.isCurrent;
    _answered = true;
    _email.clear();
    _password.clear();
    if (deliver) {
      Navigator.of(context).pop(proof);
    } else {
      Navigator.of(context).removeRoute(route);
    }
  }

  Future<void> _submit() async {
    if (_busy || _answered) return;
    final email = _email.text.trim();
    final password = _password.text;
    if (email.isEmpty || password.isEmpty) {
      setState(() => _failed = true);
      return;
    }
    setState(() {
      _busy = true;
      _failed = false;
    });
    final proof = await widget.verify(email, password);
    if (!mounted || _answered) return;
    if (proof != null && widget.alive.value) {
      _close(proof);
      return;
    }
    // A proof that arrived after the grant ended is stale: drop it.
    _password.clear();
    if (!widget.alive.value) {
      _close(null);
      return;
    }
    setState(() {
      _busy = false;
      _failed = true;
    });
  }

  @override
  Widget build(BuildContext context) => AlertDialog(
    title: const Text('Owner sign out'),
    scrollable: true,
    content: Column(
      mainAxisSize: MainAxisSize.min,
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        const Text('Enter the owner credentials for this store.'),
        TextField(
          key: const ValueKey('owner-logout-email'),
          controller: _email,
          enabled: !_busy,
          autocorrect: false,
          enableSuggestions: false,
          keyboardType: TextInputType.emailAddress,
          textInputAction: TextInputAction.next,
          decoration: const InputDecoration(labelText: 'Owner email'),
        ),
        TextField(
          key: const ValueKey('owner-logout-password'),
          controller: _password,
          enabled: !_busy,
          obscureText: true,
          autocorrect: false,
          enableSuggestions: false,
          textInputAction: TextInputAction.done,
          onSubmitted: (_) => _submit(),
          decoration: const InputDecoration(labelText: 'Owner password'),
        ),
        if (_failed)
          const Padding(
            padding: EdgeInsets.only(top: 8),
            child: Text('Those credentials do not open this store.'),
          ),
      ],
    ),
    actions: [
      ConstrainedBox(
        constraints: const BoxConstraints(minHeight: 48, minWidth: 48),
        child: TextButton(
          key: const ValueKey('owner-logout-cancel'),
          onPressed: _busy ? null : () => _close(null),
          child: const Text('Cancel'),
        ),
      ),
      ConstrainedBox(
        constraints: const BoxConstraints(minHeight: 48, minWidth: 48),
        child: TextButton(
          key: const ValueKey('owner-logout-confirm'),
          onPressed: _busy ? null : _submit,
          child: const Text('Sign out'),
        ),
      ),
    ],
  );
}
