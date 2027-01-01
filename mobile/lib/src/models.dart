part of '../fitting.dart';

typedef Json = Map<String, Object?>;

enum Collection { men, women }

enum Unit { cm, inches }

enum ItemRole { requested, suggested, set }

enum FitStatus { chartMatch, labelMatch, unconfirmed }

void _require(bool valid) {
  if (!valid) throw const FormatException('Invalid fitting contract');
}

String _text(Object? value) {
  if (value is! String || value.trim().isEmpty) throw const FormatException();
  return value;
}

String _name(String value) {
  final name = _text(value.trim());
  _require(name.runes.length <= 128);
  return name;
}

String _id(Object? value) {
  final id = _text(value);
  _require(
    RegExp(r'^[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}$').hasMatch(id),
  );
  return id;
}

int _counter(Object? value, {int min = 0}) {
  if (value is! int || value < min) throw const FormatException();
  return value;
}

DateTime _instant(Object? value) {
  final time = DateTime.parse(_text(value));
  _require(time.isUtc);
  return time;
}

List<T> _list<T>(Object? values, T Function(Json) decode) =>
    List.unmodifiable((values as List<Object?>).cast<Json>().map(decode));

final class Selection {
  final Collection collection;
  final String category;
  final String requestedType;
  Selection(this.collection, String category, String requestedType)
    : category = _name(category),
      requestedType = _name(requestedType);
  Json _json() => {
    'collection': collection.name,
    'category': category,
    'requested_type': requestedType,
  };
}

/// A chart label has no physical unit. Only a manual waist measurement has one.
sealed class Waist {
  const Waist();
}

final class WaistLabel extends Waist {
  final String label;
  final String system;
  WaistLabel(String label, String system)
    : label = _name(label),
      system = _name(system);
}

final class Measurement extends Waist {
  final num amount;
  final Unit unit;
  Measurement(this.amount, this.unit) {
    _require(
      amount.isFinite &&
          amount > 0 &&
          amount < 1000000 &&
          RegExp(r'^[0-9]+(?:\.[0-9]{1,3})?$').hasMatch(amount.toString()),
    );
  }
  Json _json(String dimension) => {
    'dimension': dimension,
    'source': 'manual',
    'amount': amount,
    'unit': unit == Unit.cm ? 'cm' : 'in',
  };
}

/// Fixed order from the Android pipeline. Values are tenths of a millimetre
/// in the marker plane. The service independently applies the station survey.
final class CameraSections {
  final String station;
  final List<int>? _frames;
  bool get requiresDepth => _frames != null;
  final List<int> _spans;
  bool _consumed = false;
  CameraSections.fromNative(
    Map<Object?, Object?> data, {
    bool requireDepth = const bool.fromEnvironment('FV_STORE_DEPTH'),
  }) : station = _text(data['station']),
       _frames = requireDepth && data['exposures_ns'] is List
           ? List<int>.of(
               (data['exposures_ns'] as List).cast<int>(),
               growable: false,
             )
           : null,
       _spans = List<int>.of(
         (data['spans'] as List).cast<int>(),
         growable: false,
       ) {
    _require(
      data.length == (requireDepth ? 3 : 2) &&
          requiresDepth == requireDepth &&
          RegExp(r'^[1-9][0-9]{0,4}(,[1-9][0-9]{0,4}){4}$').hasMatch(station) &&
          _spans.length == 8 &&
          _spans.every((v) => v >= 800 && v <= 7500),
    );
    for (final i in [0, 1, 4, 5]) {
      _require((_spans[i] - _spans[i + 2]).abs() <= 60);
    }
    if (_frames case final times?) {
      _require(
        times.length == 4 &&
            times.first > 0 &&
            times.last - times.first <= 60000000000,
      );
      for (var i = 1; i < 4; i++) {
        _require(
          times[i] > times[i - 1] &&
              times[i] - times[i - 1] <= (i == 2 ? 25000000000 : 2500000000),
        );
      }
    }
  }
  void _clear() {
    _consumed = true;
    _spans.fillRange(0, _spans.length, 0);
    _frames?.fillRange(0, 4, 0);
  }

  Json _json() {
    _require(!_consumed);
    try {
      return {
        'source': requiresDepth ? 'two_view_depth_v2' : 'two_view_v1',
        if (_frames case final times?) 'exposures_ns': times.toList(),
        'station': station,
        'front': [_spans.sublist(0, 2), _spans.sublist(2, 4)],
        'side': [_spans.sublist(4, 6), _spans.sublist(6, 8)],
      };
    } finally {
      _clear();
    }
  }
}

/// A preference can reorder a look, never supply its size or availability.
final class OutfitPreferences {
  final List<Garment> preferred;
  final List<String> colours;
  OutfitPreferences({
    Iterable<Garment> items = const [],
    Iterable<String> selected = const [],
  }) : preferred = List.unmodifiable(items),
       colours = List.unmodifiable(selected) {
    _require(
      preferred.length <= 4 &&
          colours.length <= 4 &&
          preferred.map((g) => g.id).toSet().length == preferred.length &&
          colours.toSet().length == colours.length &&
          colours.every((name) => _name(name) == name),
    );
  }

  Json _json() => {
    'preferred': [
      for (final g in preferred) {'variant_id': g.id, 'revision': g.revision},
    ],
    'colours': colours,
    'colour_opt_in': colours.isNotEmpty,
  };
}

final class Inputs {
  final Measurement? chest;
  final Waist? waist;
  const Inputs({this.chest, this.waist});
  List<Json> _json() => [
    if (chest != null) chest!._json('chest'),
    if (waist case Measurement m) m._json('waist'),
    if (waist case WaistLabel w)
      {
        'dimension': 'waist',
        'source': 'label',
        'size_label': w.label,
        'size_system': w.system,
      },
  ];
}

final class Garment {
  final String id, brand, type, colour, label, system;
  final int revision;
  final String? code;
  Garment._(Json j)
    : id = _id(j['variant_id']),
      revision = _counter(j['revision'], min: 1),
      brand = _text(j['brand']),
      type = _text(j['garment_type']),
      colour = _text(j['colour']),
      label = _text(j['size_label']),
      system = _text(j['size_system']),
      code = j['display_code'] as String?;

  // Never silently trim a catalogue label into a different request.
  bool get selectableLabel =>
      label == label.trim() &&
      system == system.trim() &&
      label.runes.length <= 128 &&
      system.runes.length <= 128;
}

final class Stock {
  final Garment item;
  final int quantity;
  final Collection collection;
  final String category;
  Stock._(Json j)
    : item = Garment._(j),
      quantity = _counter(j['quantity']),
      collection = Collection.values.byName(_text(j['collection'])),
      category = _text(j['category']);
}

final class Catalogue {
  final int revision;
  final List<Stock> items;
  Catalogue._(Json j)
    : revision = _counter(j['stock_revision']),
      items = _list(j['items'], Stock._);
  Iterable<Stock> available(Collection collection, String category) =>
      items.where(
        (s) =>
            s.quantity > 0 &&
            s.collection == collection &&
            s.category == category,
      );
}

final class _Active {
  final String id;
  final int revision, display;
  final DateTime idle, expires;
  _Active(Json j)
    : id = _id(j['fitting_id']),
      revision = _counter(j['revision'], min: 1),
      display = _counter(j['display_version']),
      idle = _instant(j['idle_expires_at']),
      expires = _instant(j['expires_at']) {
    _require(!idle.isAfter(expires));
  }
}

final class Summary {
  final String _idValue, rulesVersion, catalogueRevision;
  final int stockRevision, count;
  final String? emptyReason;
  // Retain only the input kinds and requested label for this revision.
  // Chart arithmetic and live availability remain server-owned.
  final bool _chestMeasured, _waistMeasured;
  final WaistLabel? _label;
  bool get camera =>
      rulesVersion == 'camera-chart-v1' || rulesVersion == 'camera-depth-v2';
  Summary._(
    Json j,
    _Active visit,
    Inputs inputs, {
    bool fromCamera = false,
    bool requireDepth = false,
  }) : _chestMeasured = fromCamera || inputs.chest != null,
       _waistMeasured = fromCamera || inputs.waist is Measurement,
       _label = switch (inputs.waist) {
         WaistLabel w => w,
         _ => null,
       },
       _idValue = _id(j['shortlist_id']),
       rulesVersion = _text(j['rules_version']),
       catalogueRevision = _text(j['catalogue_revision']),
       stockRevision = _counter(j['stock_revision']),
       count = _counter(j['look_count']),
       emptyReason = j['empty_reason'] as String? {
    _require(
      camera == fromCamera &&
          (!requireDepth || rulesVersion == 'camera-depth-v2') &&
          _counter(j['revision']) == visit.revision &&
          count <= 10 &&
          (count == 0
              ? emptyReason == 'no_eligible_stock'
              : emptyReason == null),
    );
  }

  bool _supports(Piece p) => switch (p.status) {
    FitStatus.unconfirmed => true,
    FitStatus.labelMatch =>
      p.item.type == 'trousers' &&
          p.reason == 'requested_label' &&
          _label?.label == p.item.label &&
          _label?.system == p.item.system,
    FitStatus.chartMatch =>
      p.reason == 'within_body_range' &&
          switch (p.item.type) {
            'shirt' => _chestMeasured,
            'trousers' => _waistMeasured,
            _ => false,
          },
  };
}

final class Piece {
  final Garment item;
  final String reason;
  final String? recommendedSize, caption;
  final ItemRole role;
  final FitStatus status;
  final bool available;
  Piece._(Json j)
    : item = Garment._(j),
      reason = _text(j['reason']),
      recommendedSize = j['recommended_size'] as String?,
      caption = j['caption'] as String?,
      available = j['available'] as bool,
      role = ItemRole.values.byName(_text(j['role'])),
      status = switch (j['fit_status']) {
        'chart_match' => FitStatus.chartMatch,
        'label_match' => FitStatus.labelMatch,
        'fit_unconfirmed' => FitStatus.unconfirmed,
        _ => throw const FormatException(),
      } {
    _require(
      status == FitStatus.unconfirmed
          ? recommendedSize == null
          : recommendedSize == item.label,
    );
    if (role == ItemRole.suggested)
      _require(caption == 'This is suggested for you');
  }
}

final class Look {
  final String id;
  final int rank;
  final List<Piece> items;
  Look._(Json j)
    : id = _id(j['look_id']),
      rank = _counter(j['rank'], min: 1),
      items = _list(j['items'], Piece._) {
    _require(items.isNotEmpty && j['preview_status'] == 'unavailable');
  }
}

final class Results {
  final bool camera;
  final int currentStockRevision;
  final List<Look> looks;
  Results._(Json j, _Active visit, Summary summary)
    : camera = summary.camera,
      currentStockRevision = _counter(j['current_stock_revision']),
      looks = _list(j['looks'], Look._) {
    _require(
      j['shortlist_id'] == summary._idValue &&
          _counter(j['revision']) == visit.revision &&
          _counter(j['display_version']) == visit.display &&
          j['rules_version'] == summary.rulesVersion &&
          j['catalogue_revision'] == summary.catalogueRevision &&
          _counter(j['stock_revision']) == summary.stockRevision &&
          currentStockRevision >= summary.stockRevision &&
          looks.length == summary.count &&
          looks.map((look) => look.id).toSet().length == looks.length,
    );
    for (var i = 0; i < looks.length; i++) {
      _require(looks[i].rank == i + 1);
      _require(looks[i].items.every(summary._supports));
    }
  }
}
