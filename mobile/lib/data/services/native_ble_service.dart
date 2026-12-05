import 'dart:async';

import 'package:flutter/services.dart';

import '../../domain/models/watch_telemetry.dart';

/// Typed platform channel bridge to Android's native `GtsForegroundService` & `GtsBleManager`.
class NativeBleService {
  static const MethodChannel _method = MethodChannel('com.solis.solis_gts/ble');
  static const EventChannel _events = EventChannel('com.solis.solis_gts/ble_events');

  Stream<Map<dynamic, dynamic>>? _eventStream;

  Stream<Map<dynamic, dynamic>> get events {
    _eventStream ??= _events
        .receiveBroadcastStream()
        .where((event) => event is Map)
        .cast<Map<dynamic, dynamic>>();
    return _eventStream!;
  }

  Future<DeviceSystemInfo> getDeviceSystemInfo() async {
    final res = await _method.invokeMethod<Map<dynamic, dynamic>>('getDeviceSystemInfo');
    return DeviceSystemInfo.fromMap(res ?? const {});
  }

  Future<void> requestBatteryOptimizationExemption() async {
    await _method.invokeMethod('requestBatteryOptimizationExemption');
  }

  Future<Map<dynamic, dynamic>> getStatus() async {
    final res = await _method.invokeMethod<Map<dynamic, dynamic>>('getStatus');
    return res ?? const {};
  }

  Future<Map<dynamic, dynamic>> startScan({int timeoutMs = 12000}) async {
    final res = await _method.invokeMethod<Map<dynamic, dynamic>>(
      'startScan',
      {'timeoutMs': timeoutMs},
    );
    return res ?? const {'ok': false};
  }

  Future<void> stopScan() async {
    await _method.invokeMethod('stopScan');
  }

  Future<Map<dynamic, dynamic>> connect(String mac) async {
    final res = await _method.invokeMethod<Map<dynamic, dynamic>>(
      'connect',
      {'mac': mac},
    );
    return res ?? const {'ok': false, 'error': 'Empty response'};
  }

  Future<void> disconnect() async {
    await _method.invokeMethod('disconnect');
  }

  Future<Map<dynamic, dynamic>> probeWatch({bool deep = false}) async {
    final res = await _method.invokeMethod<Map<dynamic, dynamic>>(
      'probeWatch',
      {'deep': deep},
    );
    return res ?? const {'ok': false, 'error': 'Empty probe response'};
  }

  Future<Map<dynamic, dynamic>> syncTime() async {
    final res = await _method.invokeMethod<Map<dynamic, dynamic>>('syncTime');
    return res ?? const {'ok': false, 'error': 'Empty time-sync response'};
  }

  Future<Map<dynamic, dynamic>> uploadWatchface(Uint8List bytes) async {
    final res = await _method.invokeMethod<Map<dynamic, dynamic>>(
      'uploadWatchface',
      {'bytes': bytes},
    );
    return res ?? const {'ok': false, 'error': 'Empty upload response'};
  }

  Future<void> cancelUpload() async {
    await _method.invokeMethod('cancelUpload');
  }

  Future<Map<dynamic, dynamic>> runLabDiagnostic(String kind) async {
    final res = await _method.invokeMethod<Map<dynamic, dynamic>>(
      'runLabDiagnostic',
      {'kind': kind},
    );
    return res ?? const {'ok': false, 'error': 'Empty diagnostic response'};
  }
}
