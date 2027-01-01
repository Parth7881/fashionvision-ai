part of '../fitting.dart';

enum Phase {
  locked,
  reconciling,
  home,
  starting,
  input,
  ranking,
  empty,
  choice,
  updatingChoice,
  authorizing,
  loading,
  shared,
  revoking,
  privatePlaceholder,
  closing,
  blocked,
}

enum Issue { offline, denied, conflict, invalidResponse, service }

typedef _Guard = bool Function();

/// One instance per device login. Commands are serialized, but hiding the
/// previous shopper's results is synchronous, including during a pending read.
final class FittingCoordinator {
  final _Api _api;
  final DateTime Function() _now;
  final void Function()? onChange;
  final bool _previews;
  final bool _paired;
  bool _allowPreviews = false;
  bool _allowPaired = false;
  bool _allowOutfits = false;
  bool _guest = false;
  bool get guest => _guest;
  String _camera = 'off';
  bool get previews => _previews && _allowPreviews;
  bool get paired => _paired && _allowPaired;
  bool get allowsOutfits => _allowOutfits;
  bool cameraSupported({
    bool depth = const bool.fromEnvironment('FV_STORE_DEPTH'),
  }) => _camera == (depth ? 'registered' : 'trial');

  Future<void> _negotiate(_Guard valid) async {
    final Json profile;
    try {
      profile = await _api.io.send('/v3/capabilities');
    } on ApiFailure catch (e) {
      // An older v2 server supports the manual path only.
      if (e.status == 404) return;
      rethrow;
    }
    if (!valid()) return;
    _require(
      profile['fitting_version'] is int &&
          profile['fitting_version'] == 2 &&
          profile['idle_seconds'] is int &&
          profile['idle_seconds'] == 120 &&
          profile['max_looks'] is int &&
          profile['max_looks'] == 10 &&
          profile['outfits'] is bool &&
          profile['previews'] is bool &&
          profile['paired'] is bool &&
          const {'off', 'trial', 'registered'}.contains(profile['camera']),
    );
    _guest = profile["guest"] == true;
    _allowPreviews = profile['previews'] as bool;
    _allowPaired = profile['paired'] as bool;
    _allowOutfits = profile['outfits'] as bool;
    _camera = profile['camera'] as String;
  }

  PreviewSession? _preview;
  FittingCoordinator(
    DeviceTransport transport, {
    bool previews = false,
    bool paired = false,
    this.onChange,
    DateTime Function()? now,
  }) : _previews = previews,
       _paired = paired,
       _api = _Api(transport),
       _now = now ?? DateTime.now;

  Phase _phase = Phase.locked;
  Issue? _issue;
  Catalogue? _catalogue;
  _Active? _visit;
  Summary? _summary;
  Results? _results;
  Timer? _timer;
  Future<void> _tail = Future<void>.value();
  int _generation = 0;
  bool _disposed = false;

  Phase get phase => _phase;
  Issue? get issue => _issue;
  Catalogue? get catalogue => _phase == Phase.home ? _catalogue : null;
  Summary? get summary =>
      _phase == Phase.choice || _phase == Phase.empty ? _summary : null;
  Results? get results => _phase == Phase.shared && !_expired ? _results : null;

  bool canPreview(String id) =>
      (previews || paired) &&
      !_disposed &&
      (results?.looks.any(
            (look) =>
                look.id == id &&
                look.items.any(
                  (piece) =>
                      piece.role == ItemRole.requested &&
                      piece.available &&
                      piece.item.type == 'shirt',
                ),
          ) ??
          false);

  PreviewSession? requestPreview(String id) {
    if (!canPreview(id) || _preview != null) return null;
    return _preview = PreviewSession._(this, _visit!, id);
  }

  bool get _expired => _visit != null && !_now().isBefore(_visit!.idle);

  void _clear() {
    _guest = false;
    _allowPreviews = _allowPaired = _allowOutfits = false;
    _camera = 'off';
    _preview?.cancel();
    _timer?.cancel();
    _visit = null;
    _summary = null;
    _results = null;
    _catalogue = null;
  }

  void _watch(_Active visit) {
    _timer?.cancel();
    _visit = visit;
    // No local renewal from polling, ranking or repeated taps.
    final remaining = visit.idle.difference(_now());
    _timer = Timer(
      remaining > const Duration(minutes: 2)
          ? const Duration(minutes: 2)
          : remaining,
      () {
        unawaited(finish());
      },
    );
  }

  Future<void> _run(
    Phase busy,
    Future<Phase> Function(_Guard) action, {
    bool lockOnFailure = false,
  }) {
    final current = ++_generation;
    _issue = null;
    // Only an in-place check of the same authorized gallery keeps its pages.
    if (busy != Phase.shared) {
      _preview?.cancel();
      _results = null;
    }
    _phase = busy;
    bool valid() => current == _generation && !_expired;
    _tail = _tail.then((_) async {
      if (current != _generation) return;
      try {
        if (_expired) {
          unawaited(finish());
          return;
        }
        final next = await action(valid);
        if (current != _generation) return;
        if (_expired) {
          unawaited(finish());
          return;
        }
        _phase = next;
      } catch (error) {
        if (current != _generation) return;
        _clear();
        _issue = switch (error) {
          NetworkFailure() => Issue.offline,
          ApiFailure(status: 401 || 403) => Issue.denied,
          ApiFailure(status: 404 || 409) => Issue.conflict,
          ApiFailure() => Issue.service,
          FormatException() ||
          TypeError() ||
          ArgumentError() => Issue.invalidResponse,
          _ => throw error,
        };
        _phase = lockOnFailure || _issue == Issue.denied
            ? Phase.locked
            : Phase.blocked;
      }
      onChange?.call();
    });
    onChange?.call();
    return _tail;
  }

  /// Cold start or uncertain response. A surviving visit must be closed.
  /// Reconciliation never restores a result, input or display permission.
  Future<void> connect() {
    if (_disposed ||
        !{Phase.locked, Phase.blocked, Phase.closing}.contains(_phase))
      return _tail;
    return _reconcile(true);
  }

  Future<void> _reconcile(bool unlock) {
    _clear();
    return _run(unlock ? Phase.reconciling : Phase.closing, (valid) async {
      final previous = await _api.active();
      if (previous != null && valid()) {
        await _api.finish(previous, valid);
        if (valid() && await _api.active() != null) throw const ApiFailure(409);
      }
      if (!unlock || !valid()) return Phase.locked;
      await _negotiate(valid);
      if (!valid()) return Phase.locked;
      final data = await _api.catalogue();
      if (valid()) _catalogue = data;
      return Phase.home;
    }, lockOnFailure: !unlock);
  }

  /// Only while browsing before a fitting. A selection or lock supersedes
  /// this read through the same generation guard as all visit commands.
  Future<void> recheckCatalogue() {
    final before = catalogue;
    if (before == null) return _tail;
    return _run(Phase.home, (valid) async {
      final latest = await _api.catalogue();
      if (valid()) {
        _require(latest.revision >= before.revision);
        _catalogue = latest;
      }
      return Phase.home;
    });
  }

  Future<void> begin(Selection selection) {
    if (_phase != Phase.home) return _tail;
    _catalogue = null;
    return _run(Phase.starting, (valid) async {
      final v = await _api.start(selection, valid);
      if (valid()) _watch(v);
      return Phase.input;
    });
  }

  Future<void> revise(Selection selection) {
    if (!{Phase.input, Phase.choice, Phase.empty}.contains(_phase))
      return _tail;
    _summary = null;
    return _run(Phase.starting, (valid) async {
      final v = await _api.revise(_visit!, selection, valid);
      if (valid()) _watch(v);
      return Phase.input;
    });
  }

  /// For deliberate input interaction only. Never use a heartbeat.
  Future<void> activity() {
    if (!{Phase.input, Phase.choice, Phase.empty}.contains(_phase))
      return _tail;
    final before = _phase;
    return _run(before == Phase.input ? Phase.starting : Phase.updatingChoice, (
      valid,
    ) async {
      final v = await _api.activity(_visit!, valid);
      if (valid()) _watch(v);
      return before;
    });
  }

  Future<void> rank([
    Inputs inputs = const Inputs(),
    OutfitPreferences? preferences,
  ]) => _rank(
    (valid) =>
        _api.rank(_visit!, inputs, valid, allowsOutfits ? preferences : null),
  );

  Future<void> rankCamera(
    CameraSections sections, {
    OutfitPreferences? preferences,
  }) async {
    try {
      await _rank((valid) {
        _require(cameraSupported(depth: sections.requiresDepth));
        return _api.rankCamera(
          _visit!,
          sections,
          valid,
          allowsOutfits ? preferences : null,
        );
      });
    } finally {
      sections._clear();
    }
  }

  Future<void> _rank(Future<Summary> Function(_Guard) submit) {
    if (_phase != Phase.input) return _tail;
    return _run(Phase.ranking, (valid) async {
      final summary = await submit(valid);
      if (valid()) _summary = summary;
      return summary.count == 0 ? Phase.empty : Phase.choice;
    });
  }

  Future<_Active> _current(_Active expected, {int? display}) async {
    final actual = await _api.active();
    if (actual == null ||
        actual.id != expected.id ||
        actual.revision != expected.revision ||
        actual.expires != expected.expires ||
        (display != null && actual.display != display)) {
      throw const ApiFailure(409);
    }
    return actual;
  }

  Future<void> showOnPhone() {
    if (_phase != Phase.choice) return _tail;
    return _run(Phase.authorizing, (valid) async {
      final visit = _visit!;
      await _api.choose(visit, true, valid);
      if (!valid()) return Phase.locked;
      final current = await _current(visit, display: visit.display + 1);
      if (!valid()) return Phase.locked;
      _watch(current);
      if (!valid()) return Phase.locked;
      return _read(valid);
    });
  }

  Future<Phase> _read(_Guard valid) async {
    final data = await _api.details(_visit!, _summary!);
    if (valid()) {
      final previous = _results;
      if (previous != null) {
        _require(data.currentStockRevision >= previous.currentStockRevision);
        for (var i = 0; i < data.looks.length; i++) {
          final before = previous.looks[i];
          final after = data.looks[i];
          _require(
            before.id == after.id && before.items.length == after.items.length,
          );
          for (var j = 0; j < before.items.length; j++) {
            final a = before.items[j], b = after.items[j];
            _require(
              a.item.id == b.item.id &&
                  a.item.revision == b.item.revision &&
                  a.role == b.role,
            );
          }
        }
      }
      _results = data;
      if (_preview != null && !canPreview(_preview!.look)) _preview?.cancel();
    }
    return Phase.shared;
  }

  Future<void> recheckDetails() {
    if (results == null) return _tail;
    return _run(Phase.shared, _read);
  }

  Future<void> refreshStock() => recheckDetails();

  Future<void> privateOnly() => _hide(Phase.privatePlaceholder);
  Future<void> backToChoice() => _hide(Phase.choice);

  Future<void> _hide(Phase target) {
    if (!{
      Phase.choice,
      Phase.authorizing,
      Phase.loading,
      Phase.shared,
      Phase.privatePlaceholder,
    }.contains(_phase)) {
      return _tail;
    }
    final visit = _visit!;
    return _run(Phase.revoking, (valid) async {
      // A pending Yes may have committed after the person pressed Back.
      // Resolve the current counter first. Only No can be reasserted.
      var current = await _current(visit);
      if (!valid()) return Phase.locked;
      try {
        await _api.choose(current, false, valid);
      } on ApiFailure catch (failure) {
        if (failure.status != 409 || !valid()) rethrow;
        current = await _current(visit);
        if (!valid()) return Phase.locked;
        await _api.choose(current, false, valid);
      }
      if (!valid()) return Phase.locked;
      final confirmed = await _current(current, display: current.display + 1);
      if (valid()) _watch(confirmed);
      return target;
    });
  }

  Future<void> finish() {
    if (_disposed || _phase == Phase.locked || _phase == Phase.closing)
      return _tail;
    return _reconcile(true);
  }

  /// The Flutter lifecycle adapter calls this before drawing another frame.
  Future<void> background() {
    if (_disposed || _phase == Phase.locked || _phase == Phase.closing)
      return _tail;
    return _reconcile(false);
  }

  /// Finish or background first when possible. Process death is reconciled
  /// by the next connect, even if the transport was already lost.
  void dispose() {
    if (_disposed) return;
    _preview?.cancel();
    _disposed = true;
    _generation++;
    _clear();
    _phase = Phase.locked;
    _api.io.close();
  }
}
