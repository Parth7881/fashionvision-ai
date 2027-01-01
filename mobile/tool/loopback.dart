import 'dart:convert';
import 'dart:io';

import '../lib/fitting.dart';

void check(bool condition, String stage) {
  if (!condition) throw StateError('Unexpected fitting state at $stage');
}

Future<void> main() async {
  final setup = jsonDecode(stdin.readLineSync()!) as Json;
  final uri = Uri.http('127.0.0.1:${setup['port']}', '/');
  final rejected = FittingCoordinator(DeviceHttp(uri, 'invalid-test-device'));
  try {
    await rejected.connect();
    check(
      rejected.phase == Phase.locked && rejected.issue == Issue.denied,
      'unknown device',
    );
  } finally {
    rejected.dispose();
  }
  FittingCoordinator login() => FittingCoordinator(
    DeviceHttp(uri, setup['token'] as String),
    previews: true,
  );
  final shirt = Selection(Collection.men, 'formal', 'shirt');
  final trousers = Selection(Collection.men, 'formal', 'trousers');
  var flow = login();
  try {
    await flow.connect();
    check(
      flow.catalogue?.available(Collection.men, 'formal').length == 2,
      'catalogue',
    );
    CameraSections sections(List<Object?> values) => CameraSections.fromNative({
      'station': '2000,2000,1,1,500',
      'spans': values,
    });
    for (final (i, spans) in (setup['generated'] as List).indexed) {
      await flow.begin(shirt);
      await flow.rankCamera(sections(spans as List));
      if (i == 0 || i == 1) {
        check(
          flow.phase == Phase.choice && flow.results == null,
          'private camera summary',
        );
        await flow.showOnPhone();
        final item = flow.results!.looks.single.items.single;
        check(
          item.recommendedSize == 'M' && flow.results!.camera,
          'generated shirt estimate',
        );
      } else {
        check(flow.phase == Phase.empty, 'generated uncertain shirt');
      }
      await flow.finish();
    }
    final preferred = flow.catalogue!.items
        .firstWhere((s) => s.item.type == 'shirt')
        .item;
    await flow.begin(Selection(Collection.men, 'formal', 'full_set'));
    await flow.rankCamera(
      sections([3600, 3000, 3600, 3000, 2600, 2150, 2600, 2150]),
      preferences: OutfitPreferences(items: [preferred], selected: ['teal']),
    );
    check(
      flow.phase == Phase.choice && flow.results == null,
      'private camera summary',
    );
    await flow.showOnPhone();
    final cameraItems = flow.results!.looks.single.items;
    check(
      flow.results!.camera &&
          cameraItems.first.recommendedSize == 'M' &&
          cameraItems.last.recommendedSize == '32',
      'camera full set',
    );
    await flow.finish();
    // 32 inches = 81.28 cm within the fixture's 80–83 cm waist range.
    // No chest input may be inferred from the matching trousers.
    await flow.begin(Selection(Collection.men, 'formal', 'full_set'));
    await flow.rank(Inputs(waist: Measurement(32, Unit.inches)));
    await flow.showOnPhone();
    final set = flow.results!.looks.single.items;
    check(
      set.first.status == FitStatus.unconfirmed &&
          set.first.recommendedSize == null &&
          set.last.status == FitStatus.chartMatch &&
          set.last.recommendedSize == '32',
      'inch waist and skipped chest',
    );
    await flow.backToChoice();
    await flow.revise(trousers);
    await flow.rank(Inputs(waist: Measurement(32, Unit.cm)));
    check(flow.phase == Phase.empty, '32 cm must not match a label of 32');
    await flow.revise(trousers);
    await flow.rank(Inputs(waist: WaistLabel('32', 'other-system')));
    check(flow.phase == Phase.empty, 'wrong system must not match');
    await flow.finish();
    await flow.begin(shirt);
    await flow.activity();
    await flow.rank(
      Inputs(
        chest: Measurement(98, Unit.cm),
        waist: WaistLabel('32', 'waist-us'),
      ),
      OutfitPreferences(items: [preferred], selected: ['teal']),
    );
    check(flow.summary?.count == 1 && flow.results == null, 'rank');
    await flow.privateOnly();
    check(
      flow.phase == Phase.privatePlaceholder && flow.results == null,
      'private',
    );
    await flow.backToChoice();
    await flow.showOnPhone();
    check(flow.phase == Phase.shared, 'authorization');
    final look = flow.results!.looks.single;
    check(
      look.items.first.role == ItemRole.requested &&
          look.items.first.recommendedSize == 'M' &&
          look.items.first.available,
      'requested',
    );
    check(
      look.items.last.role == ItemRole.suggested &&
          look.items.last.recommendedSize == '32' &&
          look.items.last.status == FitStatus.labelMatch,
      'companion',
    );
    final job = flow.requestPreview(look.id)!;
    final photo = await job.generate();
    check(photo != null && photo.length > 1024, 'approved replay');
    job.cancel();
    final revision = flow.results!.currentStockRevision;
    stdout.writeln('other');
    check(stdin.readLineSync() == 'isolated', 'other branch');
    await flow.recheckDetails();
    check(
      flow.results!.currentStockRevision == revision &&
          flow.results!.looks.single.items.first.available,
      'same tag at other branch',
    );
    stdout.writeln('sell');
    check(stdin.readLineSync() == 'sold', 'stock event');
    await flow.refreshStock();
    final soldRevision = flow.results!.currentStockRevision;
    check(soldRevision > revision, 'sale revision');
    final updated = flow.results!.looks.single;
    check(flow.requestPreview(updated.id) == null, 'sold preview unavailable');
    check(
      updated.id == look.id &&
          !updated.items.first.available &&
          updated.items.first.recommendedSize == null &&
          updated.items.first.status == FitStatus.unconfirmed &&
          updated.items.first.reason == 'size_unavailable' &&
          updated.items.last.available,
      'sold out',
    );
    stdout.writeln('return');
    check(stdin.readLineSync() == 'restored', 'return event');
    await flow.recheckDetails();
    final restored = flow.results!.looks.single;
    check(
      flow.results!.currentStockRevision > soldRevision &&
          restored.id == look.id &&
          restored.rank == look.rank &&
          restored.items.first.item.id == look.items.first.item.id &&
          restored.items.first.recommendedSize == 'M' &&
          restored.items.first.status == FitStatus.chartMatch &&
          restored.items.last.recommendedSize == '32' &&
          restored.items.every((piece) => piece.available) &&
          flow.canPreview(look.id),
      'inspected return',
    );
    stdout.writeln('resell');
    check(stdin.readLineSync() == 'sold', 'resale event');
    await flow.backToChoice();
    await flow.revise(trousers);
    await flow.rank();
    await flow.showOnPhone();
    check(
      flow.results!.looks.single.items.first.status == FitStatus.unconfirmed,
      'waist cleared',
    );
    // A new coordinator has no local knowledge of the prior device visit.
    flow.dispose();
    flow = login();
    await flow.connect();
    check(
      flow.phase == Phase.home && flow.results == null,
      'cold start cleanup',
    );
    await flow.begin(shirt);
    await flow.rank();
    check(
      flow.phase == Phase.empty &&
          flow.summary?.emptyReason == 'no_eligible_stock',
      'empty',
    );
    await flow.finish();
    check(flow.phase == Phase.home, 'finish');
    stdout.writeln('done');
  } finally {
    flow.dispose();
  }
}
