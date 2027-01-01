import 'package:fashionvision_mobile/fitting.dart';
import 'package:fashionvision_mobile/store_phone.dart';
import 'package:flutter/widgets.dart';
import 'package:flutter_test/flutter_test.dart';
import 'device_stub.dart';

void main() {
  StorePhone setup(DeviceStub device) {
    for (final kind in ['shirt', 'trousers', 'kurti']) {
      device.stock.add({
        'collection': kind == 'kurti' ? 'women' : 'men',
        'garment_type': kind,
        'category': kind == 'kurti' ? 'traditional' : 'formal',
        'variant_id': fid,
        'revision': 1,
        'brand': 'Test',
        'colour': 'grey',
        'size_label': 'M',
        'size_system': 'alpha',
        'display_code': kind,
        'quantity': 1,
      });
    }
    final phone = StorePhone(device);
    addTearDown(phone.dispose);
    phone.didChangeAppLifecycleState(AppLifecycleState.resumed);
    return phone;
  }

  testWidgets('Visible menu tracks stock and drops a vanished category', (
    t,
  ) async {
    final device = DeviceStub();
    final phone = setup(device);
    await phone.connect();
    phone.chooseCollection(Collection.men);
    phone.chooseCategory('formal');
    device.stock.first['quantity'] = 0;
    device.stockRevision++;
    await t.pump(const Duration(seconds: 10));
    expect(phone.garments, ['trousers']);
    device.stock[1]['quantity'] = 0;
    device.stockRevision++;
    await t.pump(const Duration(seconds: 10));
    expect(phone.page, PhonePage.category);
    expect(phone.categories, isEmpty);
    device.stock.first['quantity'] = 1;
    device.stockRevision++;
    await t.pump(const Duration(seconds: 10));
    expect(phone.categories, ['formal']);
    await phone.back();
    final count = device.paths.length;
    await t.pump(const Duration(seconds: 30));
    expect(device.paths, hasLength(count));
  });

  testWidgets('Late stock response cannot overwrite a started visit', (
    t,
  ) async {
    final device = DeviceStub();
    final phone = setup(device);
    await phone.connect();
    phone.chooseCollection(Collection.men);
    phone.chooseCategory('formal');
    device.pause('catalogue');
    device.stock.clear();
    await t.pump(const Duration(seconds: 10));
    expect(device.waiting!.isCompleted, isTrue);
    final selection = phone.select('shirt');
    device.release!.complete();
    await selection;
    await t.pump(const Duration(seconds: 20));
    expect(phone.page, PhonePage.input);
    expect(phone.fitting.catalogue, isNull);
    expect(device.paths.where((p) => p.endsWith('/catalogue')), hasLength(2));
    await phone.fitting.finish();
  });

  for (final shared in [true, false]) {
    testWidgets('manual journey ends on page ${shared ? 7 : 8} and resets', (
      tester,
    ) async {
      final stub = DeviceStub();
      final phone = setup(stub);
      final pages = <int>[];
      void record() => pages.add(phone.page.number);
      phone.chooseCollection(Collection.men);
      expect(phone.canChooseCollection, isFalse);
      record();
      phone.openAccess();
      record();
      await phone.connect();
      expect(phone.canChooseCollection, isTrue);
      record();
      phone.chooseCollection(Collection.men);
      expect(phone.categories, ['formal']);
      record();
      phone.chooseCategory('formal');
      expect(phone.garments, ['shirt', 'trousers', 'full_set']);
      record();
      await phone.select('shirt');
      record();
      final ranking = phone.fitting.rank();
      record();
      await ranking;
      record();
      if (shared) {
        await phone.fitting.showOnPhone();
      } else {
        await phone.fitting.privateOnly();
        expect(phone.fitting.results, isNull);
      }
      record();
      await phone.fitting.finish();
      record();
      expect(pages, [1, 9, 1, 2, 3, 4, 5, 6, shared ? 7 : 8, 1]);
      expect(phone.garments, isEmpty);
      expect(phone.fitting.results, isNull);
      expect(stub.revision, 0);
    });
  }

  testWidgets('Back revokes before edits and revises the current fitting', (
    tester,
  ) async {
    final stub = DeviceStub();
    final phone = setup(stub);
    await phone.connect();
    phone.chooseCollection(Collection.men);
    phone.chooseCategory('formal');
    await phone.select('shirt');
    await phone.fitting.rank();
    await phone.fitting.showOnPhone();
    final back = phone.back();
    expect(phone.fitting.results, isNull);
    await back;
    expect(stub.allowed, isFalse);
    expect(phone.page, PhonePage.choice);
    await phone.back();
    expect(phone.page, PhonePage.input);
    await phone.back();
    expect(phone.page, PhonePage.garment);
    await phone.select('trousers');
    expect(stub.revision, 3);
    expect(stub.paths.where((p) => p == '/v2/fittings').length, 1);
    await phone.fitting.finish();
  });

  testWidgets('cancelled login stays locked and collections cannot mix', (
    tester,
  ) async {
    final stub = DeviceStub();
    final phone = setup(stub);
    phone.openAccess();
    await phone.back();
    expect(phone.canChooseCollection, isFalse);
    await phone.connect();
    phone.chooseCollection(Collection.women);
    expect(phone.categories, ['traditional']);
    phone.chooseCategory('formal');
    expect(phone.page, PhonePage.category);
    phone.chooseCategory('traditional');
    expect(phone.garments, ['kurti']);
    await phone.select('full_set');
    expect(stub.revision, 0);
    await phone.back();
    await phone.back();
    expect(phone.canChooseCollection, isTrue);
  });
}
