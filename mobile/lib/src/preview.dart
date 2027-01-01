part of '../fitting.dart';

extension PairedPreview on FittingCoordinator {
  PairSession? pair(String? look) {
    final current = _visit;
    if (!paired || current == null || _expired || _disposed) return null;
    if (look == null ? phase != Phase.privatePlaceholder : !canPreview(look))
      return null;
    return PairSession._(this, current, look);
  }
}

final class PairSession {
  PairSession._(this.owner, this.visit, this.look);
  final FittingCoordinator owner;
  final _Active visit;
  final String? look;
  final _token = _key();
  bool _closed = false;
  bool get active =>
      !_closed &&
      !owner._disposed &&
      !owner._expired &&
      owner._visit?.id == visit.id &&
      owner._visit?.revision == visit.revision &&
      owner._visit?.display == visit.display &&
      (look == null
          ? owner.phase == Phase.privatePlaceholder
          : owner.canPreview(look!));
  Future<Json> _send(String action, [String? match]) => owner._api.io.send(
    '/v2/fittings/${visit.id}/pair',
    key: _token,
    body: {
      'revision': visit.revision,
      'display_version': visit.display,
      'look_id': look,
      'action': action,
      if (match != null) 'match': match,
    },
  );
  Future<(String, String?, Uint8List?)> read(
    String action, [
    String? match,
  ]) async {
    _require(active);
    final r = await _send(action, match);
    _require(active);
    final stage = r['stage'] as String;
    _require(
      {
        'issued',
        'matched',
        'connected',
        'intake',
        'approved',
        'rendering',
        'review',
        'ready',
        'rejected',
      }.contains(stage),
    );
    if (look == null)
      _require(
        {'issued', 'matched', 'connected'}.contains(stage) &&
            !r.containsKey('png'),
      );
    if (stage == 'matched')
      _require(RegExp(r'^[0-9]{6}$').hasMatch(r['match'] as String));
    final qr = action == 'open';
    if (qr || stage == 'ready') {
      _require(qr ? stage == 'issued' : look != null);
      final data = r[qr ? 'qr' : 'png'] as String;
      _require(data.length <= 6000000 && data.startsWith('iVBORw0KGgo'));
      final raw = base64Decode(data);
      final header = ByteData.sublistView(raw);
      final w = header.getUint32(16), h = header.getUint32(20);
      _require(
        header.getUint32(12) == 0x49484452 &&
            w > 0 &&
            h > 0 &&
            w <= 4096 &&
            h <= 4096 &&
            w * h <= 6000000 &&
            (!qr || w == h),
      );
      return (stage, null, raw);
    }
    return (stage, r['match'] as String?, null);
  }

  Future<void> close() async {
    if (_closed) return;
    _closed = true;
    try {
      await _send('close');
    } catch (_) {
      /* Display revocation and server expiry remain independent. */
    }
  }
}

/// One explicit opt-in. The client sends only a look ID and current revision.
/// Closing the shared gallery invalidates any outstanding response synchronously.
final class PreviewSession {
  PreviewSession._(this._owner, this._visit, this.look);
  final FittingCoordinator _owner;
  final _Active _visit;
  final String look;
  final String _token = _key();
  bool _started = false;
  bool get active =>
      identical(_owner._preview, this) &&
      _owner.canPreview(look) &&
      _owner._visit?.id == _visit.id &&
      _owner._visit?.display == _visit.display &&
      _owner._visit?.revision == _visit.revision;

  Future<Json> _send(String action) => _owner._api.io.send(
    '/v2/fittings/${_visit.id}/preview',
    key: _token,
    body: {
      'look_id': look,
      'revision': _visit.revision,
      'display_version': _visit.display,
      'action': action,
      'consent': action == 'start',
    },
  );

  Future<Uint8List?> generate() async {
    if (!active || _started) return null;
    _started = true;
    try {
      final clock = Stopwatch()..start();
      for (int seq = 0; seq < 45 && active; seq++) {
        if (seq > 1)
          await Future<void>.delayed(const Duration(milliseconds: 900));
        if (!active || clock.elapsed.inSeconds >= 48) break;
        final reply = await _send(seq == 0 ? 'start' : 'read');
        if (!active || clock.elapsed.inSeconds >= 50) break;
        _require(
          reply['look_id'] == look &&
              reply['display_version'] == _visit.display &&
              reply['revision'] == _visit.revision &&
              reply.length == 5,
        );
        if (reply['state'] == 'pending' && reply['png'] == null) continue;
        if (reply['state'] != 'ready') break;
        final data = reply['png'] as String;
        _require(data.length <= 6000000 && data.startsWith('iVBORw0KGgo'));
        final bytes = base64Decode(data);
        final header = ByteData.sublistView(bytes);
        final w = header.getUint32(16), h = header.getUint32(20);
        _require(
          header.getUint32(12) == 0x49484452 &&
              w >= 256 &&
              h >= 256 &&
              w <= 4096 &&
              h <= 4096 &&
              w * h <= 6000000,
        );
        return bytes;
      }
    } catch (_) {
      // Interrupted requests do not create another generation.
    }
    cancel();
    return null;
  }

  void cancel() {
    if (!identical(_owner._preview, this)) return;
    _owner._preview = null;
    if (_started) unawaited(_revoke());
  }

  Future<void> _revoke() async {
    try {
      await _send('cancel');
    } catch (_) {
      // Display change, expiry and finish independently close server access.
    }
  }
}
