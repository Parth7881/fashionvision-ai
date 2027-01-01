import 'package:fashionvision_mobile/store_release.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  const api = 'https://api.retailfixture.dev';
  const identity = 'https://id.retailfixture.dev';
  const public = 'sb_publishable_synthetic_only';
  final binding = 'a' * 64;
  const depth = bool.fromEnvironment('FV_STORE_DEPTH');
  const station = String.fromEnvironment('FV_STATION_SURVEY');
  const trial = bool.fromEnvironment('FV_STORE_CAMERA');
  if (trial || depth != station.isNotEmpty) {
    test('mixed or incomplete managed build stays locked', () {
      expect(
        storeRelease(
          api: api,
          identity: identity,
          publishable: public,
          binding: binding,
        ).enrolWithBranchChoice,
        isNull,
      );
    });
    return;
  }
  test('release entry permits configured branch enrolment only', () {
    expect(storeRelease().enrolWithBranchChoice, isNull);
    expect(
      storeRelease(
        api: api,
        identity: identity,
        publishable: public,
        binding: binding,
      ).enrolWithBranchChoice,
      isNotNull,
    );
    for (final bad in [
      'http://site.dev',
      identity,
      'https://store.invalid',
      'https://foo.example.org',
      'https://127.0.0.1',
      '$api/path',
      '$api:443',
      'https://user@store.dev',
      'https://store-.dev',
    ]) {
      expect(
        storeRelease(
          api: bad,
          identity: identity,
          publishable: public,
          binding: binding,
        ).enrolWithBranchChoice,
        isNull,
        reason: bad,
      );
    }
    for (final wrong in ['', '0' * 64, 'f' * 63, 'A' * 64]) {
      expect(
        storeRelease(
          api: api,
          identity: identity,
          publishable: public,
          binding: wrong,
        ).enrolWithBranchChoice,
        isNull,
      );
    }
    expect(
      storeRelease(
        api: api,
        identity: identity,
        publishable: 'secret',
        binding: binding,
      ).enrolWithBranchChoice,
      isNull,
    );
  });
}
