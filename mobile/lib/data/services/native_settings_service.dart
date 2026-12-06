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

  Future<WatchfaceScheduleState> getWatchfaceSchedule() async {
    final res = await _channel.invokeMethod<Map<dynamic, dynamic>>('getWatchfaceSchedule');
    if (res == null || res['ok'] != true) return WatchfaceScheduleState.defaults;
    final raw = (res['rules'] as List?) ?? const [];
    return WatchfaceScheduleState(
      enabled: res['enabled'] == true,
      rules: raw.whereType<Map>().map((e) => WatchfaceScheduleRuleItem.fromMap(Map<String, dynamic>.from(e))).toList(),
    );
  }

  Future<void> saveWatchfaceSchedule({
    required bool enabled,
    required List<WatchfaceScheduleRuleItem> rules,
  }) async {
    await _channel.invokeMethod<Map<dynamic, dynamic>>(
      'saveWatchfaceSchedule',
      {'enabled': enabled, 'rules': rules.map((r) => r.toMap()).toList()},
    );
  }

  Future<Map<String, dynamic>> applyWatchfaceScheduleNow() async {
    final res = await _channel.invokeMethod<Map<dynamic, dynamic>>('applyWatchfaceScheduleNow');
    return Map<String, dynamic>.from(res ?? const {'ok': false});
  }
}

class WatchfaceScheduleRuleItem {
  const WatchfaceScheduleRuleItem({
    required this.id,
    required this.enabled,
    required this.hour,
    required this.minute,
    required this.slotIndex,
    this.daysMask = 0x7F,
    this.label = '',
  });

  final String id;
  final bool enabled;
  final int hour;
  final int minute;
  final int slotIndex;
  final int daysMask;
  final String label;

  String get timeText => '${hour.toString().padLeft(2, '0')}:${minute.toString().padLeft(2, '0')}';

  WatchfaceScheduleRuleItem copyWith({
    bool? enabled,
    int? hour,
    int? minute,
    int? slotIndex,
    int? daysMask,
    String? label,
  }) =>
      WatchfaceScheduleRuleItem(
        id: id,
        enabled: enabled ?? this.enabled,
        hour: hour ?? this.hour,
        minute: minute ?? this.minute,
        slotIndex: slotIndex ?? this.slotIndex,
        daysMask: daysMask ?? this.daysMask,
        label: label ?? this.label,
      );

  Map<String, dynamic> toMap() => {
        'id': id,
        'enabled': enabled,
        'hour': hour,
        'minute': minute,
        'slotIndex': slotIndex,
        'daysMask': daysMask,
        'label': label,
      };

  factory WatchfaceScheduleRuleItem.fromMap(Map<String, dynamic> m) => WatchfaceScheduleRuleItem(
        id: (m['id'] as String?) ?? 'rule_${DateTime.now().millisecondsSinceEpoch}',
        enabled: m['enabled'] != false,
        hour: ((m['hour'] as num?)?.toInt() ?? 8).clamp(0, 23),
        minute: ((m['minute'] as num?)?.toInt() ?? 0).clamp(0, 59),
        slotIndex: ((m['slotIndex'] as num?)?.toInt() ?? 1).clamp(1, 6),
        daysMask: ((m['daysMask'] as num?)?.toInt() ?? 0x7F) & 0x7F,
        label: (m['label'] as String?) ?? '',
      );
}

class WatchfaceScheduleState {
  const WatchfaceScheduleState({required this.enabled, required this.rules});

  final bool enabled;
  final List<WatchfaceScheduleRuleItem> rules;

  static const WatchfaceScheduleState defaults = WatchfaceScheduleState(
    enabled: false,
    rules: [
      WatchfaceScheduleRuleItem(id: 'morning', enabled: true, hour: 8, minute: 0, slotIndex: 1, label: 'Sabah'),
      WatchfaceScheduleRuleItem(id: 'evening', enabled: true, hour: 19, minute: 0, slotIndex: 6, label: 'Akşam Özel'),
      WatchfaceScheduleRuleItem(id: 'night', enabled: true, hour: 23, minute: 0, slotIndex: 2, label: 'Gece'),
    ],
  );
}
