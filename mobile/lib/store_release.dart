/// Entry point for the managed store APK. Uses the existing owner login flow.
library;

import 'package:material_ui/material_ui.dart';

import 'main.dart' show StoreApp;
import 'pilot.dart' show pilotApp;

void main() => runApp(storeRelease());

bool _origin(String value) {
  if (!RegExp(
        r'^https://(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}$',
      ).hasMatch(value) ||
      value.length > 120) {
    return false;
  }
  return !RegExp(
    r'(^|\.)(invalid|test|localhost|local|example|example\.com|example\.org|example\.net)$',
  ).hasMatch(value.substring(8));
}

/// Invalid configuration must never expose the enrolment action.
StoreApp storeRelease({
  String api = const String.fromEnvironment('FV_API_URL'),
  String identity = const String.fromEnvironment('FV_STAFF_URL'),
  String publishable = const String.fromEnvironment('FV_STAFF_PUBLISHABLE_KEY'),
  String binding = const String.fromEnvironment('FV_RELEASE_CONFIG'),
}) {
  const depth = bool.fromEnvironment('FV_STORE_DEPTH');
  const survey = String.fromEnvironment('FV_STATION_SURVEY');
  if (!_origin(api) ||
      !_origin(identity) ||
      api == identity ||
      !RegExp(r'^sb_publishable_[a-zA-Z0-9_-]{8,160}$').hasMatch(publishable) ||
      !RegExp(r'^[a-f0-9]{64}$').hasMatch(binding) ||
      binding == '0' * 64 ||
      const bool.fromEnvironment('FV_STORE_CAMERA') ||
      (depth
          ? !RegExp(r'^[1-9][0-9]{0,4}(,[1-9][0-9]{0,4}){4}$').hasMatch(survey)
          : survey.isNotEmpty) ||
      const bool.fromEnvironment('FV_PREVIEW')) {
    return const StoreApp();
  }
  return pilotApp(staffUrl: identity, apiUrl: api, publishableKey: publishable);
}
