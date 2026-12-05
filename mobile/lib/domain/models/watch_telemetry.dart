import '../protocol/gts_protocol_decoders.dart';

enum WatchLinkState {
  disconnected,
  scanning,
  connecting,
  discovering,
  ready,
  uploading,
}

WatchLinkState parseWatchLinkState(String? raw) {
  switch (raw) {
    case 'scanning':
      return WatchLinkState.scanning;
    case 'connecting':
      return WatchLinkState.connecting;
    case 'discovering':
      return WatchLinkState.discovering;
    case 'ready':
      return WatchLinkState.ready;
    case 'uploading':
      return WatchLinkState.uploading;
    default:
      return WatchLinkState.disconnected;
  }
}

class ScannedWatchDevice {
  const ScannedWatchDevice({
    required this.mac,
    required this.name,
    required this.rssi,
    required this.source,
    required this.bonded,
    required this.isQcyGts,
  });

  final String mac;
  final String name;
  final int rssi;
  final String source;
  final bool bonded;
  final bool isQcyGts;

  factory ScannedWatchDevice.fromMap(Map<dynamic, dynamic> map) {
    return ScannedWatchDevice(
      mac: (map['mac'] as String?) ?? '',
      name: (map['name'] as String?) ?? 'BLE Device',
      rssi: (map['rssi'] as num?)?.toInt() ?? -99,
      source: (map['source'] as String?) ?? 'scan',
      bonded: (map['bonded'] as bool?) ?? false,
      isQcyGts: (map['isQcyGts'] as bool?) ?? false,
    );
  }
}

class FirewallStatus {
  const FirewallStatus({
    required this.active,
    required this.blockedServices,
    required this.blockedCharacteristics,
    required this.allowedWriteChannels,
    required this.blockedAttempts,
    this.blockedOpcodes = const [
      '0x33 01 (Unbind)',
      '0xAD (Reset)',
      '0xE8 (PowerOff)',
      '0xA8 (Flash)',
      '0xF2 (Flash)',
    ],
  });

  final bool active;
  final List<String> blockedServices;
  final List<String> blockedCharacteristics;
  final List<String> allowedWriteChannels;
  final int blockedAttempts;
  final List<String> blockedOpcodes;

  static const FirewallStatus defaultActive = FirewallStatus(
    active: true,
    blockedServices: ['0000D0FF (RealSil DFU)', '00006287 (Silent DFU)', '000002FD (Vendor)'],
    blockedCharacteristics: ['FFD1', '6387', '6487'],
    allowedWriteChannels: ['55FF/33F1', '56FF/34F1'],
    blockedAttempts: 0,
  );

  factory FirewallStatus.fromMap(Map<dynamic, dynamic>? map) {
    if (map == null) return defaultActive;
    final rawOps = (map['blockedOpcodes'] as List?)?.map((e) => e.toString()).toList();
    return FirewallStatus(
      active: (map['active'] as bool?) ?? true,
      blockedServices: ((map['blockedServices'] as List?) ?? const [])
          .map((e) => e.toString())
          .toList(),
      blockedCharacteristics: ((map['blockedCharacteristics'] as List?) ?? const [])
          .map((e) => e.toString())
          .toList(),
      allowedWriteChannels: ((map['allowedWriteChannels'] as List?) ?? const [])
          .map((e) => e.toString())
          .toList(),
      blockedAttempts: (map['blockedAttempts'] as num?)?.toInt() ?? 0,
      blockedOpcodes: (rawOps != null && rawOps.isNotEmpty)
          ? rawOps
          : defaultActive.blockedOpcodes,
    );
  }
}

class DeviceSystemInfo {
  const DeviceSystemInfo({
    required this.manufacturer,
    required this.model,
    required this.sdkInt,
    required this.ignoringBatteryOptimizations,
    required this.firewall,
  });

  final String manufacturer;
  final String model;
  final int sdkInt;
  final bool ignoringBatteryOptimizations;
  final FirewallStatus firewall;

  bool get isSamsung => manufacturer.toLowerCase().contains('samsung');

  factory DeviceSystemInfo.fromMap(Map<dynamic, dynamic> map) {
    return DeviceSystemInfo(
      manufacturer: (map['manufacturer'] as String?) ?? 'Android',
      model: (map['model'] as String?) ?? '',
      sdkInt: (map['sdkInt'] as num?)?.toInt() ?? 33,
      ignoringBatteryOptimizations:
          (map['ignoringBatteryOptimizations'] as bool?) ?? false,
      firewall: FirewallStatus.fromMap(map['firewall'] as Map<dynamic, dynamic>?),
    );
  }
}

class WatchProbeSnapshot {
  const WatchProbeSnapshot({
    required this.mac,
    required this.deviceName,
    required this.rssi,
    required this.mtu,
    required this.maxCommLen,
    required this.firmwareVersion,
    required this.batteryA2,
    required this.batteryGatt2A19,
    required this.dialConfig,
    required this.slot0,
    required this.featureBitmap,
    required this.ble5Info,
    required this.singleBankOta,
    required this.realSilDfuDetected,
    required this.silentDfuDetected,
    required this.firewall,
    required this.timestamp,
    this.languageId,
    this.sosCount,
    this.spo2Status,
    this.quickSwitchSupportedHex,
    this.quickSwitchStatusHex,
    this.pushMsgSettingsHex,
    this.btMacHex,
    this.moodAlgoName,
    this.moodActiveHex,
  });

  final String? mac;
  final String deviceName;
  final int? rssi;
  final int mtu;
  final int maxCommLen;
  final String? firmwareVersion;
  final int? batteryA2;
  final int? batteryGatt2A19;
  final DialConfig2601? dialConfig;
  final DialSlot2605? slot0;
  final FeatureBitmap33F1? featureBitmap;
  final Ble5Info34F1? ble5Info;
  final bool singleBankOta;
  final bool realSilDfuDetected;
  final bool silentDfuDetected;
  final FirewallStatus firewall;
  final DateTime timestamp;
  final int? languageId;
  final int? sosCount;
  final int? spo2Status;
  final String? quickSwitchSupportedHex;
  final String? quickSwitchStatusHex;
  final String? pushMsgSettingsHex;
  final String? btMacHex;
  final String? moodAlgoName;
  final String? moodActiveHex;

  factory WatchProbeSnapshot.fromMap(Map<dynamic, dynamic> map) {
    return WatchProbeSnapshot(
      mac: map['mac'] as String?,
      deviceName: (map['deviceName'] as String?) ?? 'QCY Watch GTS',
      rssi: (map['rssi'] as num?)?.toInt(),
      mtu: (map['mtu'] as num?)?.toInt() ?? 23,
      maxCommLen: (map['maxCommLen'] as num?)?.toInt() ?? 244,
      firmwareVersion: map['firmwareVersion'] as String?,
      batteryA2: (map['batteryA2'] as num?)?.toInt(),
      batteryGatt2A19: (map['batteryGatt2A19'] as num?)?.toInt(),
      dialConfig: GtsProtocolDecoders.decodeDialConfig2601(map['dialConfigHex'] as String?),
      slot0: GtsProtocolDecoders.decodeDialSlot2605(map['slot0Hex'] as String?),
      featureBitmap: GtsProtocolDecoders.decodeFeatureBitmap33F1(
        map['featureBitmap33F1Hex'] as String?,
      ),
      ble5Info: GtsProtocolDecoders.decodeBle5Info34F1(map['ble5Info34F1Hex'] as String?),
      singleBankOta: (map['singleBankOta'] as bool?) ?? true,
      realSilDfuDetected: (map['realSilDfuDetected'] as bool?) ?? false,
      silentDfuDetected: (map['silentDfuDetected'] as bool?) ?? false,
      firewall: FirewallStatus.fromMap(map['firewall'] as Map<dynamic, dynamic>?),
      timestamp: DateTime.fromMillisecondsSinceEpoch(
        (map['timestampMs'] as num?)?.toInt() ?? DateTime.now().millisecondsSinceEpoch,
      ),
      languageId: GtsProtocolDecoders.decodeLanguageId(map['languageHex'] as String?),
      sosCount: GtsProtocolDecoders.decodeSosCount(map['sosCountHex'] as String?),
      spo2Status: GtsProtocolDecoders.decodeSpo2Status(map['spo2StatusHex'] as String?),
      quickSwitchSupportedHex: map['quickSwitchSupportedHex'] as String?,
      quickSwitchStatusHex: map['quickSwitchStatusHex'] as String?,
      pushMsgSettingsHex: map['pushMsgSettingsHex'] as String?,
      btMacHex: map['btMacHex'] as String?,
      moodAlgoName: map['moodAlgoName'] as String?,
      moodActiveHex: map['moodActiveHex'] as String?,
    );
  }
}

class UploadProgressState {
  const UploadProgressState({
    required this.phase,
    required this.bytesSent,
    required this.totalBytes,
    required this.percent,
    required this.speedKiBs,
    required this.etaSeconds,
    required this.ackCount,
    this.error,
  });

  final String phase; // idle, handshake, transfer, finalizing, verifying, complete, error
  final int bytesSent;
  final int totalBytes;
  final double percent;
  final double speedKiBs;
  final double etaSeconds;
  final int ackCount;
  final String? error;

  static const UploadProgressState idle = UploadProgressState(
    phase: 'idle',
    bytesSent: 0,
    totalBytes: 0,
    percent: 0,
    speedKiBs: 0,
    etaSeconds: 0,
    ackCount: 0,
  );

  bool get isActive =>
      phase == 'handshake' ||
      phase == 'transfer' ||
      phase == 'finalizing' ||
      phase == 'verifying';

  factory UploadProgressState.fromMap(Map<dynamic, dynamic> map) {
    return UploadProgressState(
      phase: (map['phase'] as String?) ?? 'idle',
      bytesSent: (map['bytesSent'] as num?)?.toInt() ?? 0,
      totalBytes: (map['totalBytes'] as num?)?.toInt() ?? 0,
      percent: (map['percent'] as num?)?.toDouble() ?? 0.0,
      speedKiBs: (map['speedKiBs'] as num?)?.toDouble() ?? 0.0,
      etaSeconds: (map['etaSeconds'] as num?)?.toDouble() ?? 0.0,
      ackCount: (map['ackCount'] as num?)?.toInt() ?? 0,
      error: map['error'] as String?,
    );
  }
}

class BatterySample {
  const BatterySample({
    required this.timestamp,
    required this.batteryA2,
    this.batteryGatt2A19,
    this.mac,
  });

  final DateTime timestamp;
  final int batteryA2;
  final int? batteryGatt2A19;
  final String? mac;
}

class UploadHistoryRecord {
  const UploadHistoryRecord({
    required this.timestamp,
    required this.dialName,
    required this.snNo,
    required this.sizeBytes,
    required this.durationSeconds,
    required this.speedKiBs,
    required this.verifiedSnNo,
    required this.success,
  });

  final DateTime timestamp;
  final String dialName;
  final int snNo;
  final int sizeBytes;
  final double durationSeconds;
  final double speedKiBs;
  final int? verifiedSnNo;
  final bool success;
}
