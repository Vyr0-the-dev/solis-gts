import 'package:flutter/services.dart';

import '../../domain/health/sport_catalog.dart';
import '../../domain/models/health_models.dart';

class HealthSyncPayload {
  const HealthSyncPayload({
    required this.stepsHourly,
    required this.hrSamples,
    required this.sleepNights,
    required this.spo2Samples,
    required this.stressSamples,
    required this.workouts,
    this.bpSamples = const [],
    this.breatheSamples = const [],
    this.standingSamples = const [],
  });

  final List<StepHourlyRecord> stepsHourly;
  final List<HrSampleRecord> hrSamples;
  final List<SleepNightRecord> sleepNights;
  final List<Spo2SampleRecord> spo2Samples;
  final List<StressSampleRecord> stressSamples;
  final List<BpSampleRecord> bpSamples;
  final List<BreatheSampleRecord> breatheSamples;
  final List<StandingSampleRecord> standingSamples;
  final List<WorkoutSessionRecord> workouts;
}

/// Platform channel bridge (`com.solis.solis_gts/health`) for QCY Watch GTS
/// biometric TX/RX sync, live sensor measurements, workout control, and Google Health Connect.
class NativeHealthService {
  static const MethodChannel _channel = MethodChannel('com.solis.solis_gts/health');

  Future<HealthSyncPayload> syncAllFromWatch({
    required int heightCm,
    required double weightKg,
    String? sinceTimestamp,
  }) async {
    final res = await _channel.invokeMethod<Map<dynamic, dynamic>>(
      'syncAllHealth',
      {
        'heightCm': heightCm,
        'weightKg': weightKg,
        'sinceTimestamp': ?sinceTimestamp,
      },
    );
    if (res == null || res['ok'] != true) {
      throw StateError((res?['error'] as String?) ?? 'Watch health sync failed');
    }

    List<Map<String, dynamic>> listOfMaps(String key) {
      final raw = res[key] as List? ?? const [];
      return raw.whereType<Map>().map((e) => Map<String, dynamic>.from(e)).toList();
    }

    return HealthSyncPayload(
      stepsHourly: listOfMaps('stepsHourly').map(StepHourlyRecord.fromMap).toList(),
      hrSamples: listOfMaps('hrSamples').map(HrSampleRecord.fromMap).toList(),
      sleepNights: listOfMaps('sleepNights').map(SleepNightRecord.fromNativeMap).toList(),
      spo2Samples: listOfMaps('spo2Samples').map(Spo2SampleRecord.fromMap).toList(),
      stressSamples: listOfMaps('stressSamples').map(StressSampleRecord.fromMap).toList(),
      bpSamples: listOfMaps('bpSamples').map(BpSampleRecord.fromMap).toList(),
      breatheSamples: listOfMaps('breatheSamples').map(BreatheSampleRecord.fromMap).toList(),
      standingSamples: listOfMaps('standingSamples').map(StandingSampleRecord.fromMap).toList(),
      workouts: listOfMaps('workouts').map(WorkoutSessionRecord.fromNativeMap).toList(),
    );
  }

  Future<void> setLiveHeartRate(bool start) async {
    final res = await _channel.invokeMethod<Map<dynamic, dynamic>>(start ? 'startLiveHr' : 'stopLiveHr');
    if (res == null || res['ok'] != true) {
      throw StateError((res?['error'] as String?) ?? 'Live HR command failed');
    }
  }

  Future<void> set24hHeartRateAuto(bool enabled) async {
    final res = await _channel.invokeMethod<Map<dynamic, dynamic>>('set24hHrAuto', {'enabled': enabled});
    if (res == null || res['ok'] != true) {
      throw StateError((res?['error'] as String?) ?? '24h HR toggle failed');
    }
  }

  Future<void> setHeartRateAlerts({
    required bool enabled,
    required int minBpm,
    required int maxBpm,
    int? stepGoal,
    bool tempCelsius = true,
  }) async {
    final res = await _channel.invokeMethod<Map<dynamic, dynamic>>(
      'setHrAlerts',
      {
        'enabled': enabled,
        'minBpm': minBpm,
        'maxBpm': maxBpm,
        'stepGoal': ?stepGoal,
        'tempCelsius': tempCelsius,
      },
    );
    if (res == null || res['ok'] != true) {
      throw StateError((res?['error'] as String?) ?? 'HR alerts command failed');
    }
  }

  Future<void> setLiveSpo2(bool start) async {
    final res = await _channel.invokeMethod<Map<dynamic, dynamic>>(start ? 'startLiveSpo2' : 'stopLiveSpo2');
    if (res == null || res['ok'] != true) {
      throw StateError((res?['error'] as String?) ?? 'Live SpO2 command failed');
    }
  }

  Future<void> setAutoSpo2(bool enabled, {int intervalMinutes = 30}) async {
    final res = await _channel.invokeMethod<Map<dynamic, dynamic>>(
      'setAutoSpo2',
      {'enabled': enabled, 'intervalMinutes': intervalMinutes},
    );
    if (res == null || res['ok'] != true) {
      throw StateError((res?['error'] as String?) ?? 'Auto SpO2 command failed');
    }
  }

  Future<void> setSpo2TimePeriod({
    required bool enabled,
    required int startHour,
    required int endHour,
  }) async {
    final res = await _channel.invokeMethod<Map<dynamic, dynamic>>(
      'setSpo2TimePeriod',
      {'enabled': enabled, 'startHour': startHour, 'startMinute': 0, 'endHour': endHour, 'endMinute': 0},
    );
    if (res == null || res['ok'] != true) {
      throw StateError((res?['error'] as String?) ?? 'SpO2 time window command failed');
    }
  }

  Future<void> setLiveStress(bool start) async {
    final res = await _channel.invokeMethod<Map<dynamic, dynamic>>(start ? 'startLiveStress' : 'stopLiveStress');
    if (res == null || res['ok'] != true) {
      throw StateError((res?['error'] as String?) ?? 'Live Stress command failed');
    }
  }

  Future<void> setAutoStress(bool enabled, {int intervalMinutes = 30}) async {
    final res = await _channel.invokeMethod<Map<dynamic, dynamic>>(
      'setAutoStress',
      {'enabled': enabled, 'intervalMinutes': intervalMinutes},
    );
    if (res == null || res['ok'] != true) {
      throw StateError((res?['error'] as String?) ?? 'Auto Stress command failed');
    }
  }

  Future<void> setStressTimePeriod({
    required bool enabled,
    required int startHour,
    required int endHour,
  }) async {
    final res = await _channel.invokeMethod<Map<dynamic, dynamic>>(
      'setStressTimePeriod',
      {'enabled': enabled, 'startHour': startHour, 'startMinute': 0, 'endHour': endHour, 'endMinute': 0},
    );
    if (res == null || res['ok'] != true) {
      throw StateError((res?['error'] as String?) ?? 'Stress time window command failed');
    }
  }

  Future<void> setLiveBp(bool start) async {
    final res = await _channel.invokeMethod<Map<dynamic, dynamic>>(start ? 'startLiveBp' : 'stopLiveBp');
    if (res == null || res['ok'] != true) {
      throw StateError((res?['error'] as String?) ?? 'Live BP command failed');
    }
  }

  Future<void> setLiveBreathe(bool start) async {
    final res = await _channel.invokeMethod<Map<dynamic, dynamic>>(start ? 'startLiveBreathe' : 'stopLiveBreathe');
    if (res == null || res['ok'] != true) {
      throw StateError((res?['error'] as String?) ?? 'Live Breathe command failed');
    }
  }

  Future<void> setAutoBreathe(bool enabled, {int intervalMinutes = 30}) async {
    final res = await _channel.invokeMethod<Map<dynamic, dynamic>>(
      'setAutoBreathe',
      {'enabled': enabled, 'intervalMinutes': intervalMinutes},
    );
    if (res == null || res['ok'] != true) {
      throw StateError((res?['error'] as String?) ?? 'Auto Breathe command failed');
    }
  }

  Future<void> startWatchWorkout(int sportId) async {
    final res = await _channel.invokeMethod<Map<dynamic, dynamic>>('startWatchWorkout', {'sportId': sportId});
    if (res == null || res['ok'] != true) {
      throw StateError((res?['error'] as String?) ?? 'Start workout failed');
    }
  }

  Future<void> stopWatchWorkout(int sportId) async {
    final res = await _channel.invokeMethod<Map<dynamic, dynamic>>('stopWatchWorkout', {'sportId': sportId});
    if (res == null || res['ok'] != true) {
      throw StateError((res?['error'] as String?) ?? 'Stop workout failed');
    }
  }

  Future<void> pauseResumeWorkout({
    required bool pause,
    required int sportId,
    required int durationSec,
  }) async {
    final res = await _channel.invokeMethod<Map<dynamic, dynamic>>(
      'pauseResumeWorkout',
      {'pause': pause, 'sportId': sportId, 'durationSec': durationSec},
    );
    if (res == null || res['ok'] != true) {
      throw StateError((res?['error'] as String?) ?? 'Pause/resume workout failed');
    }
  }

  Future<void> pushWorkoutGps({
    required int sportId,
    required int durationSec,
    required double distanceMeters,
    required int calories,
    required int paceSec,
  }) async {
    final res = await _channel.invokeMethod<Map<dynamic, dynamic>>(
      'pushWorkoutGps',
      {
        'sportId': sportId,
        'durationSec': durationSec,
        'distanceMeters': distanceMeters,
        'calories': calories,
        'paceSec': paceSec,
      },
    );
    if (res == null || res['ok'] != true) {
      throw StateError((res?['error'] as String?) ?? 'Workout GPS push failed');
    }
  }

  Future<List<int>> querySupportedSports() async {
    final res = await _channel.invokeMethod<Map<dynamic, dynamic>>('querySupportedSports');
    if (res == null || res['ok'] != true) {
      throw StateError((res?['error'] as String?) ?? 'Supported sports query failed');
    }
    return ((res['sportIds'] as List?) ?? const []).whereType<num>().map((e) => e.toInt()).toList();
  }

  Future<({bool isActive, int sportId})> queryCurrentSport() async {
    final res = await _channel.invokeMethod<Map<dynamic, dynamic>>('queryCurrentSport');
    if (res == null || res['ok'] != true) {
      throw StateError((res?['error'] as String?) ?? 'Current sport query failed');
    }
    return (isActive: res['isActive'] == true, sportId: (res['sportId'] as num?)?.toInt() ?? 0);
  }

  Future<List<int>> queryDisplaySports() async {
    final res = await _channel.invokeMethod<Map<dynamic, dynamic>>('queryDisplaySports');
    if (res == null || res['ok'] != true) {
      throw StateError((res?['error'] as String?) ?? 'Display sports query failed');
    }
    return ((res['sportIds'] as List?) ?? const []).whereType<num>().map((e) => e.toInt()).toList();
  }

  Future<void> setDisplaySports(List<int> sportIds) async {
    final res = await _channel.invokeMethod<Map<dynamic, dynamic>>('setDisplaySports', {'sportIds': sportIds});
    if (res == null || res['ok'] != true) {
      throw StateError((res?['error'] as String?) ?? 'Display sports update failed');
    }
  }

  Future<void> deleteWatchStressHistory() async {
    final res = await _channel.invokeMethod<Map<dynamic, dynamic>>('deleteWatchStressHistory');
    if (res == null || res['ok'] != true) {
      throw StateError((res?['error'] as String?) ?? 'Delete watch stress history failed');
    }
  }

  Future<Map<String, dynamic>> startGpsWorkout({
    required int sportId,
    required double weightKg,
    bool syncToWatch = true,
  }) async {
    final res = await _channel.invokeMethod<Map<dynamic, dynamic>>(
      'startGpsWorkout',
      {'sportId': sportId, 'weightKg': weightKg, 'syncToWatch': syncToWatch},
    );
    if (res == null || res['ok'] != true) {
      throw StateError((res?['error'] as String?) ?? 'GPS workout start failed');
    }
    return Map<String, dynamic>.from(res['state'] as Map? ?? const {});
  }

  Future<Map<String, dynamic>> pauseGpsWorkout({bool syncToWatch = true}) async {
    final res = await _channel.invokeMethod<Map<dynamic, dynamic>>('pauseGpsWorkout', {'syncToWatch': syncToWatch});
    return Map<String, dynamic>.from(res?['state'] as Map? ?? const {});
  }

  Future<Map<String, dynamic>> resumeGpsWorkout({bool syncToWatch = true}) async {
    final res = await _channel.invokeMethod<Map<dynamic, dynamic>>('resumeGpsWorkout', {'syncToWatch': syncToWatch});
    return Map<String, dynamic>.from(res?['state'] as Map? ?? const {});
  }

  Future<Map<String, dynamic>> stopGpsWorkout({bool syncToWatch = true}) async {
    final res = await _channel.invokeMethod<Map<dynamic, dynamic>>('stopGpsWorkout', {'syncToWatch': syncToWatch});
    return Map<String, dynamic>.from(res?['workout'] as Map? ?? const {});
  }

  Future<Map<String, dynamic>> getGpsWorkoutState() async {
    final res = await _channel.invokeMethod<Map<dynamic, dynamic>>('getGpsWorkoutState');
    return Map<String, dynamic>.from(res ?? const {});
  }

  Future<HealthConnectStatus> getHealthConnectStatus() async {
    final res = await _channel.invokeMethod<Map<dynamic, dynamic>>('healthConnectStatus');
    return HealthConnectStatus.fromMap(Map<String, dynamic>.from(res ?? const {}));
  }

  Future<HealthConnectStatus> requestHealthConnectPermissions() async {
    final res = await _channel.invokeMethod<Map<dynamic, dynamic>>('requestHealthConnectPermissions');
    if (res == null || res['ok'] != true) {
      throw StateError((res?['error'] as String?) ?? 'Health Connect permission request failed');
    }
    return HealthConnectStatus(
      availability: 'available',
      hasPermissions: res['hasPermissions'] == true,
      grantedCount: (res['grantedCount'] as num?)?.toInt() ?? 0,
      requiredCount: (res['requiredCount'] as num?)?.toInt() ?? 7,
    );
  }

  Future<int> pushToHealthConnect({
    required List<StepHourlyRecord> stepsHourly,
    required List<HrSampleRecord> hrSamples,
    required List<SleepNightRecord> sleepNights,
    required List<Spo2SampleRecord> spo2Samples,
    required List<WorkoutSessionRecord> workouts,
    required bool isTr,
  }) async {
    final res = await _channel.invokeMethod<Map<dynamic, dynamic>>(
      'pushHealthConnect',
      {
        'stepsHourly': stepsHourly.map((e) => e.toNativeMap()).toList(),
        'hrSamples': hrSamples.map((e) => e.toNativeMap()).toList(),
        'sleepNights': sleepNights.map((e) => e.toNativeMap()).toList(),
        'spo2Samples': spo2Samples.map((e) => e.toNativeMap()).toList(),
        'workouts': workouts.map((w) => w.toNativeMap(SportCatalog.resolve(w.sportId).label(isTr))).toList(),
      },
    );
    if (res == null || res['ok'] != true) {
      throw StateError((res?['error'] as String?) ?? 'Health Connect sync failed');
    }
    return (res['insertedCount'] as num?)?.toInt() ?? 0;
  }
}
