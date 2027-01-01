import 'dart:async';

import 'package:flutter/widgets.dart';

import 'fitting.dart';

enum PhonePage {
  home(1),
  category(2),
  garment(3),
  input(4),
  analysis(5),
  choice(6),
  results(7),
  privatePlaceholder(8),
  access(9);

  final int number;
  const PhonePage(this.number);
}

/// An unknown sign-out failure. Deliberately detail free: the host shows its
/// existing uncertain-result message and this device must obtain fresh access.
final class SignOutUnconfirmed implements Exception {
  const SignOutUnconfirmed();
}

/// One per signed-in device session. Screens read the current phase on every
/// build and never cache prior results. The host must lock any route on exit.
final class StorePhone extends ChangeNotifier with WidgetsBindingObserver {
  late final FittingCoordinator fitting;
  bool _foreground = true;
  bool _signingOut = false;
  bool _retired = false;
  int _accessAttempt = 0;
  int get accessAttempt => _accessAttempt;
  bool get retired => _retired;
  bool _disposed = false;
  PhonePage _menu = PhonePage.home;
  Timer? _menuCheck;
  Collection? _collection;
  String? _category;
  Selection? _selected;
  final Map<String, Set<String>> _options = {};
  final bool _outfits;
  bool get outfits => _outfits && fitting.allowsOutfits;
  final List<Stock> _outfitMenu = [];
  final Map<String, Set<(String, String)>> _trouserLabels = {};

  StorePhone(
    DeviceTransport transport, {
    bool previews = const bool.fromEnvironment('FV_PREVIEW'),
    bool paired = const bool.fromEnvironment('FV_PAIRED_TRY_ON'),
    bool outfits = const bool.fromEnvironment('FV_OUTFIT_RANKING'),
  }) : _outfits = outfits {
    fitting = FittingCoordinator(
      transport,
      onChange: _changed,
      previews: previews,
      paired: paired,
    );
    WidgetsBinding.instance.addObserver(this);
    _foreground =
        WidgetsBinding.instance.lifecycleState == null ||
        WidgetsBinding.instance.lifecycleState == AppLifecycleState.resumed;
  }

  void _resetMenu() {
    _menuCheck?.cancel();
    _menu = PhonePage.home;
    _collection = null;
    _category = null;
    _selected = null;
    _options.clear();
    _outfitMenu.clear();
    _trouserLabels.clear();
  }

  void _changed() {
    if ({
      Phase.locked,
      Phase.blocked,
      Phase.reconciling,
      Phase.closing,
    }.contains(fitting.phase)) {
      _resetMenu();
    }
    notifyListeners();
  }

  PhonePage get page {
    if (!_foreground) return PhonePage.home;
    return switch (fitting.phase) {
      Phase.locked || Phase.home => _menu,
      Phase.input => _menu == PhonePage.home ? PhonePage.input : _menu,
      Phase.starting => PhonePage.input,
      Phase.ranking => PhonePage.analysis,
      Phase.empty ||
      Phase.choice ||
      Phase.updatingChoice ||
      Phase.authorizing ||
      Phase.loading ||
      Phase.revoking => PhonePage.choice,
      Phase.shared => PhonePage.results,
      Phase.privatePlaceholder => PhonePage.privatePlaceholder,
      _ => PhonePage.home,
    };
  }

  bool get canChooseCollection =>
      _foreground &&
      !_signingOut &&
      !_retired &&
      fitting.phase == Phase.home &&
      page == PhonePage.home;

  bool get signingOut => _signingOut;

  /// The host authenticates staff and revokes this device session only.
  /// A successful logout requires a new transport on the next staff sign-in.
  Future<void> requestSignOut(Future<bool> Function() confirmAndRevoke) async {
    if (!canChooseCollection) return;
    _signingOut = true;
    notifyListeners();
    try {
      if (await confirmAndRevoke() && !_disposed) {
        _retired = true;
        _resetMenu();
        fitting.dispose();
      }
    } catch (failure) {
      // A lost response might mean revocation succeeded. Require fresh access.
      // A Dart Error is not an Exception, so every unknown failure, not just
      // Exception, must retire this session and block reconnection.
      if (!_disposed) {
        _retired = true;
        _resetMenu();
        fitting.dispose();
      }
      if (failure is Exception) rethrow;
      // The host only renders its generic uncertain-result message, so an
      // unknown failure must never carry its own text or stack into the UI.
      throw const SignOutUnconfirmed();
    } finally {
      _signingOut = false;
      if (!_disposed) notifyListeners();
    }
  }

  void openAccess() {
    if (!_foreground || _signingOut || fitting.phase != Phase.locked) return;
    _accessAttempt++;
    _menu = PhonePage.access;
    notifyListeners();
  }

  Future<void> connect() async {
    if (_foreground && !_retired && !_signingOut) await fitting.connect();
  }

  void chooseCollection(Collection collection) {
    if (!canChooseCollection) return;
    _collection = collection;
    _loadOptions(collection);
    _menu = PhonePage.category;
    _watchMenu();
    notifyListeners();
  }

  // A single timer per visible menu. No reads on idle Home, in a fitting
  // or after a pause. A late answer cannot reopen a previous collection.
  void _watchMenu() {
    _menuCheck?.cancel();
    _menuCheck = Timer(const Duration(seconds: 10), () async {
      if (!_browsing) return;
      final watch = _menuCheck;
      await fitting.recheckCatalogue();
      if (!_browsing || watch != _menuCheck) return;
      _loadOptions(_collection!);
      if (_category != null && !_options.containsKey(_category)) {
        _category = null;
        _menu = PhonePage.category;
      }
      _watchMenu();
      notifyListeners();
    });
  }

  bool get _browsing =>
      !_disposed &&
      _foreground &&
      fitting.phase == Phase.home &&
      _collection != null &&
      (page == PhonePage.category || page == PhonePage.garment);

  void _loadOptions(Collection collection) {
    // Keep display options only. Never use cached availability to rank.
    _options.clear();
    _trouserLabels.clear();
    _outfitMenu.clear();
    for (final stock in fitting.catalogue!.items) {
      if (stock.collection == collection &&
          stock.quantity > 0 &&
          stock.item.type != 'full_set') {
        (_options[stock.category] ??= {}).add(stock.item.type);
        if (outfits) _outfitMenu.add(stock);
        if (stock.item.type == 'trousers' && stock.item.selectableLabel) {
          (_trouserLabels[stock.category] ??= {}).add((
            stock.item.label,
            stock.item.system,
          ));
        }
      }
    }
  }

  Collection? get currentCollection =>
      page == PhonePage.category || page == PhonePage.garment
      ? _collection
      : null;

  Selection? get currentSelection => page == PhonePage.input ? _selected : null;

  List<Garment> get outfitOptions {
    final request = currentSelection?.requestedType;
    if (!outfits || request == null || fitting.phase != Phase.input)
      return const [];
    final types = const {'shirt', 'trousers', 'full_set'}.contains(request)
        ? {'shirt', 'trousers'}
        : {request};
    return List.unmodifiable(
      _outfitMenu
          .where((s) => s.category == _category && types.contains(s.item.type))
          .map((s) => s.item),
    );
  }

  // Menu choices only. The service rechecks live availability and chart evidence.
  bool get offersChest =>
      currentSelection != null &&
      (_options[_category]?.contains('shirt') ?? false);

  bool get offersWaist =>
      currentSelection != null &&
      (_options[_category]?.contains('trousers') ?? false);

  List<(String, String)> get trouserLabels => currentSelection == null
      ? const []
      : List.unmodifiable(
          _trouserLabels[_category] ?? const <(String, String)>{},
        );

  String? get currentCategory => page == PhonePage.garment ? _category : null;

  List<String> get categories =>
      page == PhonePage.category ? List.unmodifiable(_options.keys) : const [];

  void chooseCategory(String category) {
    if (!categories.contains(category)) return;
    _category = category;
    _menu = PhonePage.garment;
    notifyListeners();
  }

  List<String> get garments {
    if (page != PhonePage.garment) return const [];
    final options = _options[_category]!;
    return List.unmodifiable([
      ...options,
      if (options.containsAll(['shirt', 'trousers'])) 'full_set',
    ]);
  }

  Future<void> select(String garment) async {
    if (!garments.contains(garment)) return;
    _menuCheck?.cancel();
    final selection = Selection(_collection!, _category!, garment);
    _selected = selection;
    _menu = PhonePage.home;
    if (fitting.phase == Phase.input) {
      await fitting.revise(selection);
    } else {
      await fitting.begin(selection);
    }
  }

  Future<void> back() async {
    if (!_foreground) return;
    switch (page) {
      case PhonePage.access:
        _resetMenu();
      case PhonePage.category:
        if (fitting.phase == Phase.input) {
          await fitting.finish();
          return;
        }
        _resetMenu();
      case PhonePage.garment:
        _category = null;
        _menu = PhonePage.category;
      case PhonePage.input:
        if (fitting.phase != Phase.input || _selected == null) {
          await fitting.finish();
          return;
        }
        _menu = PhonePage.garment;
      case PhonePage.analysis:
        await fitting.finish();
        return;
      case PhonePage.choice:
        if ({Phase.authorizing, Phase.loading}.contains(fitting.phase)) {
          await fitting.backToChoice();
        } else if (fitting.phase != Phase.revoking && _selected != null) {
          await fitting.revise(_selected!);
        }
        return;
      case PhonePage.results:
      case PhonePage.privatePlaceholder:
        await fitting.backToChoice();
        return;
      case PhonePage.home:
        return;
    }
    notifyListeners();
  }

  @override
  void didChangeAppLifecycleState(AppLifecycleState state) {
    final wasForeground = _foreground;
    _foreground = state == AppLifecycleState.resumed;
    if (wasForeground && !_foreground) {
      _resetMenu();
      unawaited(fitting.background());
      if (fitting.phase == Phase.locked) notifyListeners();
    }
    // Returning to foreground does not restore a shopper or unlock the app.
  }

  @override
  void dispose() {
    _disposed = true;
    WidgetsBinding.instance.removeObserver(this);
    _resetMenu();
    fitting.dispose();
    super.dispose();
  }
}
