import 'package:flutter/services.dart';

import '../../domain/models/watch_settings_models.dart';

/// Platform channel bridge (`com.solis.solis_gts/settings`) for Phase 5 full watch settings.
class NativeSettingsService {
  static const MethodChannel _channel = MethodChannel('com.solis.solis_gts/settings');

  Future<void> syncLabelAlarms(List<WatchAlarmItem> alarms) async {
    final res = await _channel.invokeMethod<Map<dynamic, dynamic>>(
      'syncLabelAlarms',
      {'alarms': alarms.map((a) => a.toJson()).toList()},
    );
    if (res == null || res['ok'] != true) {
      throw StateError((res?['error'] as String?) ?? 'Alarm sync failed');
    }
  }

  Future<void> setDnd({
    required bool enabled,
    required bool muteMessages,
    required bool muteVibration,
    required int fromHour,
    required int fromMinute,
    required int toHour,
    required int toMinute,
  }) async {
    final res = await _channel.invokeMethod<Map<dynamic, dynamic>>(
      'setDnd',
      {
        'enabled': enabled,
        'muteMessages': muteMessages,
        'muteVibration': muteVibration,
        'fromHour': fromHour,
        'fromMinute': fromMinute,
        'toHour': toHour,
        'toMinute': toMinute,
      },
    );
    if (res == null || res['ok'] != true) {
      throw StateError((res?['error'] as String?) ?? 'DND sync failed');
    }
  }

  Future<void> setSedentary({
    required bool enabled,
    required int intervalMinutes,
    required int fromHour,
    required int toHour,
    required bool noDisturbNoon,
  }) async {
    final res = await _channel.invokeMethod<Map<dynamic, dynamic>>(
      'setSedentary',
      {
        'enabled': enabled,
        'intervalMinutes': intervalMinutes,
        'fromHour': fromHour,
        'fromMinute': 0,
        'toHour': toHour,
        'toMinute': 0,
        'noDisturbNoon': noDisturbNoon,
      },
    );
    if (res == null || res['ok'] != true) {
      throw StateError((res?['error'] as String?) ?? 'Sedentary reminder failed');
    }
  }

  Future<void> setDrinkWater({
    required bool enabled,
    required int intervalMinutes,
    required int fromHour,
    required int toHour,
    required bool noDisturbNoon,
  }) async {
    final res = await _channel.invokeMethod<Map<dynamic, dynamic>>(
      'setDrinkWater',
      {
        'enabled': enabled,
        'intervalMinutes': intervalMinutes,
        'fromHour': fromHour,
        'fromMinute': 0,
        'toHour': toHour,
        'toMinute': 0,
        'noDisturbNoon': noDisturbNoon,
      },
    );
    if (res == null || res['ok'] != true) {
      throw StateError((res?['error'] as String?) ?? 'Drink water reminder failed');
    }
  }

  Future<void> setDeviceParams({
    int? screenTimeoutSec,
    bool? raiseToWake,
    bool? antiLost,
    bool? tempCelsius,
    int? heightCm,
    int? weightKg,
    int? age,
    bool? isMale,
  }) async {
    final res = await _channel.invokeMethod<Map<dynamic, dynamic>>(
      'setDeviceParams',
      {
        'screenTimeoutSec': ?screenTimeoutSec,
        'raiseToWake': ?raiseToWake,
        'antiLost': ?antiLost,
        'tempCelsius': ?tempCelsius,
        'heightCm': ?heightCm,
        'weightKg': ?weightKg,
        'age': ?age,
        'isMale': ?isMale,
      },
    );
    if (res == null || res['ok'] != true) {
      throw StateError((res?['error'] as String?) ?? 'Device parameters failed');
    }
  }

  Future<void> setTodayTargets({
    required int steps,
    required int caloriesKcal,
    required int distanceMeters,
  }) async {
    final res = await _channel.invokeMethod<Map<dynamic, dynamic>>(
      'setTodayTargets',
      {
        'steps': steps,
        'caloriesKcal': caloriesKcal,
        'distanceMeters': distanceMeters,
      },
    );
    if (res == null || res['ok'] != true) {
      throw StateError((res?['error'] as String?) ?? 'Daily targets sync failed');
    }
  }

  Future<void> setMenstrualCycle({
    required bool enabled,
    required String startDate,
    required int periodDays,
    required int cycleDays,
  }) async {
    final res = await _channel.invokeMethod<Map<dynamic, dynamic>>(
      'setMenstrualCycle',
      {
        'enabled': enabled,
        'startDate': startDate,
        'periodDays': periodDays,
        'cycleDays': cycleDays,
      },
    );
    if (res == null || res['ok'] != true) {
      throw StateError((res?['error'] as String?) ?? 'Menstrual cycle sync failed');
    }
  }

  Future<Map<String, dynamic>> queryBt3State() async {
    final res = await _channel.invokeMethod<Map<dynamic, dynamic>>('queryBt3State');
    if (res == null || res['ok'] != true) {
      throw StateError((res?['error'] as String?) ?? 'BT 3.0 state query failed');
    }
    return Map<String, dynamic>.from(res);
  }

  Future<void> setBt3Enabled(bool enabled) async {
    final res = await _channel.invokeMethod<Map<dynamic, dynamic>>(
      'setBt3Enabled',
      {'enabled': enabled},
    );
    if (res == null || res['ok'] != true) {
      throw StateError((res?['error'] as String?) ?? 'BT 3.0 toggle failed');
    }
  }

  Future<void> setAutoReconnect(bool enabled) async {
    await _channel.invokeMethod<Map<dynamic, dynamic>>(
      'setAutoReconnect',
      {'enabled': enabled},
    );
  }

  Future<void> setUnitAndClock({
    required bool metric,
    required bool is24Hour,
  }) async {
    final res = await _channel.invokeMethod<Map<dynamic, dynamic>>(
      'setUnitAndClock',
      {'metric': metric, 'is24Hour': is24Hour},
    );
    if (res == null || res['ok'] != true) {
      throw StateError((res?['error'] as String?) ?? 'Unit & clock format failed');
    }
  }

  Future<void> setWatchLanguage(int langId) async {
    final res = await _channel.invokeMethod<Map<dynamic, dynamic>>(
      'setWatchLanguage',
      {'langId': langId},
    );
    if (res == null || res['ok'] != true) {
      throw StateError((res?['error'] as String?) ?? 'Watch language failed');
    }
  }

  Future<void> setWristHand(bool isLeftHand) async {
    final res = await _channel.invokeMethod<Map<dynamic, dynamic>>(
      'setWristHand',
      {'isLeftHand': isLeftHand},
    );
    if (res == null || res['ok'] != true) {
      throw StateError((res?['error'] as String?) ?? 'Wrist hand failed');
    }
  }

  Future<void> setActiveWatchFace(int slotIndex) async {
    final res = await _channel.invokeMethod<Map<dynamic, dynamic>>(
      'setActiveWatchFace',
      {'slotIndex': slotIndex},
    );
    if (res == null || res['ok'] != true) {
      throw StateError((res?['error'] as String?) ?? 'Switch watchface failed');
    }
  }
}
