import 'dart:async';

import 'package:material_ui/material_ui.dart';

import 'fitting.dart';
import 'staff_sign_in.dart';
import 'store_phone.dart';
import 'store_screens.dart';

/// Production stays locked until an enrolment provider is configured.
void main() => runApp(const StoreApp());

/// A verified device grant must be scoped to one store. A provider must
/// supply a fresh transport per login and never pass staff tokens to it.
abstract interface class StoreGrant implements DeviceTransport {
  /// Verify the operator before revoking. Return false for a cancelled logout.
  Future<bool> confirmAndRevoke();

  /// Discard a late login that was abandoned before it could become active.
  Future<void> revoke();
}

/// A grant that still holds the owner proof from its own setup, and that can
/// report whether it is still usable. A host adopts it synchronously, which
/// releases that proof for good.
abstract interface class PendingGrant implements StoreGrant {
  /// False once the grant is closed or its absolute expiry has passed.
  bool get live;

  /// Adopted by the host and now reachable through the device session.
  void accepted();
}

/// A grant that ends on its own. The listener runs even while the device is
/// idle, and a retired grant must never be reopened.
abstract interface class ExpiringGrant implements StoreGrant {
  void onExpired(void Function() listener);
}

typedef Enrol = Future<StoreGrant?> Function(String email, String password);

/// An enrolment that may belong to an owner of several stores. The host asks
/// the device for one store and must enrol that store only. The chooser is
/// valid for the single sign-in attempt that produced it.
typedef EnrolWithBranchChoice =
    Future<StoreGrant?> Function(
      String email,
      String password,
      StoreChooser choose,
    );

class StoreApp extends StatelessWidget {
  const StoreApp({
    super.key,
    this.enrol,
    this.enrolWithBranchChoice,
    this.navigatorKey,
  }) : assert(
         enrol == null || enrolWithBranchChoice == null,
         'A host supplies one enrolment entry point, not both.',
       );
  final Enrol? enrol;
  final EnrolWithBranchChoice? enrolWithBranchChoice;

  /// An opt-in host needs the app navigator to prompt outside a page.
  final GlobalKey<NavigatorState>? navigatorKey;

  @override
  Widget build(BuildContext context) => MaterialApp(
    navigatorKey: navigatorKey,
    title: 'FashionVision.AI',
    debugShowCheckedModeBanner: false,
    theme: ThemeData(
      fontFamily: 'Outfit',
      colorScheme: ColorScheme.fromSeed(seedColor: const Color(0xff653727)),
    ),
    home: _StoreSession(
      enrol: enrol,
      enrolWithBranchChoice: enrolWithBranchChoice,
    ),
  );
}

/// Close transient credentials on lock. No local persistence or sample data.
class _Connection implements DeviceTransport {
  StoreGrant? grant;

  @override
  Future<Json> send(String path, {Json? body, String? key}) {
    final current = grant;
    if (current == null) throw const ApiFailure(401);
    return current.send(path, body: body, key: key);
  }

  @override
  void close() {
    final old = grant;
    grant = null;
    old?.close();
  }
}

class _StoreSession extends StatefulWidget {
  const _StoreSession({
    required this.enrol,
    required this.enrolWithBranchChoice,
  });
  final Enrol? enrol;
  final EnrolWithBranchChoice? enrolWithBranchChoice;
  @override
  State<_StoreSession> createState() => _StoreSessionState();
}

class _StoreSessionState extends State<_StoreSession> {
  late _Connection connection;
  late StorePhone phone;

  @override
  void initState() {
    super.initState();
    _bind();
  }

  void _bind() {
    connection = _Connection();
    phone = StorePhone(connection)..addListener(_checkLock);
  }

  void _checkLock() {
    if (phone.fitting.phase == Phase.locked) connection.close();
    if (phone.retired) {
      final old = phone;
      // Leave the notifier's current dispatch before disposing it.
      scheduleMicrotask(() {
        if (!mounted || old != phone) return;
        old.dispose();
        setState(_bind);
      });
    }
  }

  Future<bool> _verify(String email, String password) async {
    final enrol = widget.enrol;
    final choosing = widget.enrolWithBranchChoice;
    if (enrol == null && choosing == null) return false;
    final source = phone;
    final link = connection;
    final attempt = source.accessAttempt;
    // The attempt owns the sign-in. Back, a re-opened form, a replaced
    // session or a trip to the background retires it, and `page` already
    // leaves access while the app is away. A prompt is offered only to a
    // live attempt and its answer is honoured only by that same attempt.
    bool live() =>
        mounted &&
        source == phone &&
        link == connection &&
        source.page == PhonePage.access &&
        source.accessAttempt == attempt;
    final grant = enrol != null
        ? await enrol(email, password)
        : await choosing!(email, password, (branches) async {
            if (!live() || branches.isEmpty) return null;
            final chosen = await _chooseStore(branches, source, live);
            return live() ? chosen : null;
          });
    if (grant == null) return false;
    if (!live()) {
      try {
        await grant.revoke();
      } finally {
        grant.close();
      }
      return false;
    }
    link.grant = grant;
    // Adoption is synchronous: a grant that reaches the device must not keep
    // the proof that set it up.
    if (grant is PendingGrant) grant.accepted();
    if (grant is ExpiringGrant) grant.onExpired(() => _expire(link, grant));
    return true;
  }

  /// A lapsed grant retires the session at once. A late callback from an
  /// earlier grant can never reach the current one.
  void _expire(_Connection link, StoreGrant grant) {
    if (!mounted || link != connection || link.grant != grant) return;
    link.close();
    final old = phone;
    old.dispose();
    setState(_bind);
  }

  Future<bool> _signOut() async {
    final grant = connection.grant;
    if (grant == null) return false;
    return grant.confirmAndRevoke();
  }

  @override
  void dispose() {
    phone.dispose();
    super.dispose();
  }

  /// Presents the owner's stores by name. Returns the exact id of the chosen
  /// store, or null for Cancel, for the system Back gesture, and for a
  /// prompt that left because its attempt was retired.
  Future<String?> _chooseStore(
    List<Branch> branches,
    StorePhone source,
    bool Function() live,
  ) => showDialog<String>(
    context: context,
    useSafeArea: true,
    barrierDismissible: false,
    builder: (context) =>
        _StoreChoice(branches: branches, source: source, live: live),
  );

  @override
  Widget build(BuildContext context) => StoreScreens(
    key: ObjectKey(phone),
    phone: phone,
    accessAvailable:
        widget.enrol != null || widget.enrolWithBranchChoice != null,
    verifyStaff: _verify,
    confirmAndRevoke: _signOut,
  );
}

/// Names only: a store id is an internal identifier and is never displayed.
class _StoreChoice extends StatefulWidget {
  const _StoreChoice({
    required this.branches,
    required this.source,
    required this.live,
  });
  final List<Branch> branches;

  /// The notifier of the attempt that opened this prompt. Leaving the
  /// foreground retires that attempt while the prompt is still up.
  final StorePhone source;

  /// The same liveness test that decides whether an answer is honoured.
  final bool Function() live;

  @override
  State<_StoreChoice> createState() => _StoreChoiceState();
}

class _StoreChoiceState extends State<_StoreChoice> {
  String? _selected;
  bool _answered = false;
  bool _leaving = false;

  @override
  void initState() {
    super.initState();
    widget.source.addListener(_checkAttempt);
    _checkAttempt();
  }

  @override
  void dispose() {
    widget.source.removeListener(_checkAttempt);
    super.dispose();
  }

  /// A retired attempt can no longer be answered, so the prompt leaves
  /// instead of lingering over the page into the next resume. Exactly one
  /// dismissal is scheduled, after the frame that carries the change.
  void _checkAttempt() {
    if (_answered || _leaving || widget.live()) return;
    _leaving = true;
    WidgetsBinding.instance.addPostFrameCallback((_) => _dismiss());
  }

  /// Removes this prompt alone. A pop would carry whatever sits on top at
  /// that moment, which may be the page beneath or a newer modal.
  void _dismiss() {
    if (_answered || !mounted) return;
    final route = ModalRoute.of<String>(context);
    if (route is! DialogRoute<String> || !route.isActive) return;
    _answered = true;
    Navigator.of(context).removeRoute(route);
  }

  /// One answer per prompt. A repeated tap lands before the route finishes
  /// leaving, so a second pop would take the page underneath with it.
  void _close(String? id) {
    if (_answered || !mounted) return;
    _answered = true;
    Navigator.of(context).pop(id);
  }

  @override
  Widget build(BuildContext context) {
    final chosen = _selected;
    return AlertDialog(
      title: const Text('Choose a store'),
      scrollable: true,
      content: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          for (final branch in widget.branches)
            ConstrainedBox(
              constraints: const BoxConstraints(minHeight: 48),
              child: ListTile(
                selected: branch.storeId == chosen,
                onTap: _answered
                    ? null
                    : () => setState(() => _selected = branch.storeId),
                leading: Icon(
                  branch.storeId == chosen
                      ? Icons.radio_button_checked
                      : Icons.radio_button_unchecked,
                ),
                title: Text(branch.name),
              ),
            ),
        ],
      ),
      actions: [
        TextButton(
          key: const ValueKey('store-choice-cancel'),
          onPressed: () => _close(null),
          child: const Text('Cancel'),
        ),
        TextButton(
          key: const ValueKey('store-choice-continue'),
          onPressed: chosen == null ? null : () => _close(chosen),
          child: const Text('Continue'),
        ),
      ],
    );
  }
}
