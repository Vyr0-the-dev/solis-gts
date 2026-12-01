import 'package:flutter_test/flutter_test.dart';
import 'package:solis_gts/domain/health/sport_catalog.dart';
import 'package:solis_gts/domain/models/health_models.dart';

void main() {
  group('Phase 4 Health Models & 100+ Sport Catalog', () {
    test('SportCatalog contains 100+ verified unique UTE2 sport modes', () {
      expect(SportCatalog.all.length, greaterThanOrEqualTo(100));
      final ids = SportCatalog.all.map((e) => e.id).toSet();
      expect(ids.length, equals(SportCatalog.all.length));
      expect(SportCatalog.resolve(1).enName, equals('Outdoor Running'));
      expect(SportCatalog.resolve(19).trName, equals('Yoga'));
      expect(SportCatalog.resolve(999).id, equals(999));
    });

    test('SleepNightRecord computes realistic score & bedtime/wake window', () {
      const night = SleepNightRecord(
        dateKey: '20261122',
        totalMin: 445,
        deepMin: 105,
        lightMin: 245,
        remMin: 95,
        awakeMin: 10,
        awakeCount: 1,
        segments: [
          SleepSegment(startMin: 23 * 60 + 30, endMin: 1 * 60, durationMin: 90, stage: 0),
          SleepSegment(startMin: 1 * 60, endMin: 5 * 60 + 5, durationMin: 245, stage: 1),
          SleepSegment(startMin: 5 * 60 + 5, endMin: 6 * 60 + 40, durationMin: 95, stage: 3),
          SleepSegment(startMin: 6 * 60 + 40, endMin: 6 * 60 + 55, durationMin: 15, stage: 0),
        ],
      );
      expect(night.sleepScore, greaterThanOrEqualTo(85));
      expect(night.sleepScore, lessThanOrEqualTo(100));
      expect(night.bedtimeLabel, equals('23:30'));
      expect(night.wakeTimeLabel, equals('06:55'));
    });

    test('WorkoutSessionRecord calculates Z1-Z5 heart rate zones accurately', () {
      const workout = WorkoutSessionRecord(
        id: '1_1700000000000',
        sportId: 1,
        startMs: 1700000000000,
        durationSec: 600,
        steps: 1500,
        calories: 120,
        distanceKm: 1.25,
        avgHr: 145,
        maxHr: 178,
        minHr: 105,
        paceSec: 320,
        hrIntervalSec: 10,
        hrSamples: [105, 125, 145, 165, 178],
      );
      final zones = workout.computeHrZones(maxHrEstimate: 192);
      expect(zones.z1WarmupSec, equals(10));
      expect(zones.z2FatBurnSec, equals(10));
      expect(zones.z3AerobicSec, equals(10));
      expect(zones.z4AnaerobicSec, equals(10));
      expect(zones.z5PeakSec, equals(10));
      expect(zones.totalSec, equals(50));
    });

    test('HealthMonitorPrefs round-trips JSON cleanly', () {
      const prefs = HealthMonitorPrefs(
        hr24hEnabled: true,
        hrAlertsEnabled: true,
        hrMinBpm: 52,
        hrMaxBpm: 165,
        stepGoal: 10000,
        autoSpo2Enabled: true,
        autoStressEnabled: true,
      );
      final restored = HealthMonitorPrefs.fromJson(prefs.toJson());
      expect(restored.hr24hEnabled, isTrue);
      expect(restored.hrAlertsEnabled, isTrue);
      expect(restored.hrMinBpm, equals(52));
      expect(restored.hrMaxBpm, equals(165));
      expect(restored.stepGoal, equals(10000));
      expect(restored.autoSpo2Enabled, isTrue);
      expect(restored.autoStressEnabled, isTrue);
    });
  });
}
