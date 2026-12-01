import 'package:flutter_test/flutter_test.dart';
import 'package:solis_gts/domain/models/watch_settings_models.dart';

void main() {
  group('Phase 5 Watch Settings Models', () {
    test('WatchAlarmItem formats time & weekday summaries cleanly', () {
      const a = WatchAlarmItem(
        id: 1,
        enabled: true,
        hour: 7,
        minute: 5,
        daysMask: WatchAlarmItem.weekdays,
        label: 'Sabah',
      );
      expect(a.timeFormatted, equals('07:05'));
      expect(a.repeatSummary(true), equals('Hafta içi'));
      expect(a.repeatSummary(false), equals('Weekdays'));
      expect(a.copyWith(daysMask: WatchAlarmItem.everyday).repeatSummary(true), equals('Her gün'));
    });

    test('WatchSettingsPrefs round-trips full Phase 5 JSON cleanly', () {
      const prefs = WatchSettingsPrefs(
        alarms: [
          WatchAlarmItem(id: 1, enabled: true, hour: 8, minute: 15, daysMask: 127, label: 'Spor'),
        ],
        dndEnabled: true,
        dndFromHour: 23,
        dndToHour: 7,
        sedentaryEnabled: true,
        sedentaryIntervalMin: 45,
        waterEnabled: true,
        waterIntervalMin: 90,
        raiseToWake: true,
        screenTimeoutSec: 15,
        antiLostEnabled: true,
        isLeftHand: false,
        watchLanguageId: 16,
        is24Hour: true,
        isMetric: true,
        isCelsius: true,
      );
      final restored = WatchSettingsPrefs.fromJson(prefs.toJson());
      expect(restored.alarms.length, equals(1));
      expect(restored.alarms.first.label, equals('Spor'));
      expect(restored.dndEnabled, isTrue);
      expect(restored.sedentaryIntervalMin, equals(45));
      expect(restored.waterIntervalMin, equals(90));
      expect(restored.screenTimeoutSec, equals(15));
      expect(restored.isLeftHand, isFalse);
      expect(restored.watchLanguageId, equals(16));
      expect(WatchLanguageOption.byId(16).code, equals('TR'));
      expect(WatchLanguageOption.byId(2).code, equals('EN'));
    });
  });
}
