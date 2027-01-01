part of '../fitting.dart';

extension GuestAccess on FittingCoordinator {
  GuestSession? guestSession() {
    final visit = _visit;
    if (!guest ||
        visit == null ||
        _expired ||
        _disposed ||
        !{Phase.shared, Phase.privatePlaceholder}.contains(phase))
      return null;
    return GuestSession._(this, visit);
  }
}

final class GuestSession {
  GuestSession._(this.owner, this.visit);
  final FittingCoordinator owner;
  final _Active visit;
  final _issue = _key();
  String? _pass, _reservation;
  bool _closed = false;
  String get _path => '/v3/fittings/${visit.id}/handoffs';
  bool get active =>
      !_closed &&
      !owner._disposed &&
      !owner._expired &&
      owner.guest &&
      owner._visit?.id == visit.id &&
      owner._visit?.revision == visit.revision &&
      owner._visit?.display == visit.display &&
      {Phase.shared, Phase.privatePlaceholder}.contains(owner.phase);

  void close() {
    _closed = true;
  }

  Json get _scope => {
    'revision': visit.revision,
    'display_version': visit.display,
  };
  Future<Json> _command(String path, String key, Json body) async {
    _require(active);
    try {
      return await owner._api.io.send(path, key: key, body: body);
    } on NetworkFailure {
      _require(active);
      return owner._api.io.send(path, key: key, body: body);
    }
  }

  Future<Uint8List> open() async {
    final data = await _command(_path, _issue, _scope);
    _require(active);
    _pass = _id(data['pass_id']);
    _instant(data['expires']);
    final png = data['qr'] as String;
    _require(png.length <= 100000 && png.startsWith('iVBORw0KGgo'));
    final bytes = base64Decode(png);
    final header = ByteData.sublistView(bytes);
    final width = header.getUint32(16);
    _require(width > 0 && width <= 1024 && width == header.getUint32(20));
    return bytes;
  }

  Future<(String, String?)> check([bool? approve]) async {
    _require(active && _pass != null);
    final Json r;
    if (approve == null) {
      r = await owner._api.io.send(
        '$_path/$_pass?revision=${visit.revision}&display_version=${visit.display}',
      );
    } else {
      _require(_reservation != null);
      r = await _command('/v3/reservations/$_reservation/decision', _key(), {
        ..._scope,
        'fitting_id': visit.id,
        'pass_id': _pass,
        'action': approve ? 'approve' : 'reject',
      });
    }
    _require(active);
    final stage = r['stage'] as String;
    _instant(r['expires']);
    _require({'issued', 'pending', 'approved', 'closed'}.contains(stage));
    if (stage != 'issued' && stage != 'closed') {
      final id = _id(r['reservation_id']);
      _require(_reservation == null || id == _reservation);
      _reservation = id;
    }
    final code = r['match_code'] as String?;
    _require(
      stage == 'pending'
          ? code != null && RegExp(r'^[0-9]{6}$').hasMatch(code)
          : code == null,
    );
    return (stage, code);
  }
}
