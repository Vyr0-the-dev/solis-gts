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
  }) async {
    final res = await _channel.invokeMethod<Map<dynamic, dynamic>>(
      'setDeviceParams',
      {
        'screenTimeoutSec': ?screenTimeoutSec,
        'raiseToWake': ?raiseToWake,
        'antiLost': ?antiLost,
        'tempCelsius': ?tempCelsius,
      },
    );
    if (res == null || res['ok'] != true) {
      throw StateError((res?['error'] as String?) ?? 'Device parameters failed');
    }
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
}
