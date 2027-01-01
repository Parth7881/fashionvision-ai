import 'dart:async';

import 'package:fashionvision_mobile/fitting.dart';

const fid = 'ae591782-5478-43b0-8507-90f0efd48c14';
const listId = '0503373c-71a7-4ab9-8d3f-2a02a1882e5e';
const path = '/v2/fittings/$fid';
final now = DateTime.utc(2030, 1, 1);
final shirt = Selection(Collection.men, 'formal', 'shirt');
final pant = Selection(Collection.men, 'formal', 'trousers');

/// In-memory fault injector. The separate loopback test runs actual SQL and HTTP.
final class DeviceStub implements DeviceTransport {
  int? featureError;
  Json features = {
    'fitting_version': 2,
    'paired': true,
    'previews': true,
    'camera': 'trial',
    'outfits': true,
    'idle_seconds': 120,
    'max_looks': 10,
  };
  bool cameraRank = false;
  String cameraVersion = 'camera-chart-v1';
  final stock = <Json>[];
  Json pieceOverride = {};
  final requests = <({String path, String? key, Json? body})>[];
  final receipts = <String, Json>{};
  int stockRevision = 4;
  int revision = 0, display = 0, count = 1;
  bool allowed = false, offline = false, malformed = false, deny = false;
  bool conflictOnNo = false, missingState = false;
  String? loseAfterCommit;
  Completer<void>? waiting, release;
  String? pauseAt;

  List<String> get paths => requests.map((r) => r.path).toList();
  void pause(String action) {
    pauseAt = action;
    waiting = Completer<void>();
    release = Completer<void>();
  }

  Json get active => {
    'fitting_id': fid,
    'revision': revision,
    'display_version': display,
    'idle_expires_at': now.add(const Duration(minutes: 2)).toIso8601String(),
    'expires_at': now.add(const Duration(minutes: 15)).toIso8601String(),
  };
  Json get ranked => {
    'shortlist_id': listId,
    'revision': revision,
    'rules_version': cameraRank ? cameraVersion : 'manual',
    'catalogue_revision': 'fixture',
    'stock_revision': 3,
  };
  Json get result => {
    ...ranked,
    'display_version': malformed ? display + 1 : display,
    'current_stock_revision': stockRevision,
    'looks': [
      {
        'look_id': listId,
        'rank': 1,
        'preview_status': 'unavailable',
        'items': [
          {
            'variant_id': fid,
            'revision': 1,
            'brand': 'Test',
            'garment_type': 'shirt',
            'colour': 'grey',
            'size_label': 'M',
            'size_system': 'alpha',
            'display_code': 'T1',
            'role': 'requested',
            'reason': 'manual',
            'fit_status': 'fit_unconfirmed',
            'recommended_size': null,
            'available': true,
            'caption': null,
            ...pieceOverride,
          },
        ],
      },
    ],
  };

  @override
  Future<Json> send(String route, {Json? body, String? key}) async {
    requests.add((path: route, key: key, body: body));
    if (offline) throw const NetworkFailure();
    if (deny) throw const ApiFailure(401);
    if (key != null && receipts.containsKey(key)) return receipts[key]!;
    final action = route.split('?').first.split('/').last;
    Json reply;
    switch (action) {
      case 'capabilities':
        if (featureError != null) throw ApiFailure(featureError!);
        reply = features;
      case 'active-fitting':
        reply = missingState ? {} : {'active': revision == 0 ? null : active};
      case 'catalogue':
        reply = {'stock_revision': stockRevision, 'items': stock};
      case 'fittings':
        revision = 1;
        display = 0;
        allowed = false;
        reply = active;
      case 'activity':
        reply = active;
      case 'revise':
        revision++;
        display = 0;
        allowed = false;
        reply = active;
      case 'camera-recommendations':
      case 'recommendations':
        cameraRank = action == 'camera-recommendations';
        reply = {
          ...ranked,
          'look_count': count,
          'empty_reason': count == 0 ? 'no_eligible_stock' : null,
        };
      case 'display-choice':
        final yes = body!['show_on_device'] as bool;
        if (!yes && conflictOnNo) {
          conflictOnNo = false;
          display++;
          throw const ApiFailure(409);
        }
        if (body['display_version'] != display) throw const ApiFailure(409);
        display++;
        allowed = yes;
        reply = {...active, 'show_on_device': yes};
      case 'shortlist':
        if (!allowed) throw const ApiFailure(403);
        reply = result;
      case 'finish':
        revision = 0;
        display = 0;
        allowed = false;
        reply = {};
      default:
        throw StateError('Unexpected operation');
    }
    if (key != null) receipts[key] = reply;
    if (action == pauseAt) {
      pauseAt = null;
      waiting!.complete();
      await release!.future;
    }
    if (action == loseAfterCommit) {
      loseAfterCommit = null;
      throw const NetworkFailure();
    }
    return reply;
  }

  @override
  void close() {}
}
