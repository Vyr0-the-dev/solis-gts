class WatchLanguageOption {
  const WatchLanguageOption({
    required this.id,
    required this.label,
    required this.code,
  });

  final int id;
  final String label;
  final String code;

  /// Verified `BandLanguageUtil.java` language IDs (`0xAF AB <id>`).
  static const List<WatchLanguageOption> supported = [
    WatchLanguageOption(id: 16, label: 'Türkçe', code: 'TR'),
    WatchLanguageOption(id: 2, label: 'English', code: 'EN'),
    WatchLanguageOption(id: 5, label: 'Deutsch', code: 'DE'),
    WatchLanguageOption(id: 7, label: 'Français', code: 'FR'),
    WatchLanguageOption(id: 6, label: 'Español', code: 'ES'),
    WatchLanguageOption(id: 8, label: 'Italiano', code: 'IT'),
    WatchLanguageOption(id: 9, label: 'Português', code: 'PT'),
    WatchLanguageOption(id: 14, label: 'Русский', code: 'RU'),
    WatchLanguageOption(id: 13, label: 'Polski', code: 'PL'),
    WatchLanguageOption(id: 15, label: 'Nederlands', code: 'NL'),
    WatchLanguageOption(id: 10, label: 'العربية', code: 'AR'),
    WatchLanguageOption(id: 4, label: '日本語', code: 'JA'),
    WatchLanguageOption(id: 3, label: '한국어', code: 'KO'),
    WatchLanguageOption(id: 1, label: '中文', code: 'CN'),
  ];

  static WatchLanguageOption byId(int id) {
    return supported.firstWhere(
      (e) => e.id == id,
      orElse: () => supported[1], // English default
    );
  }
}

class WatchAlarmItem {
  const WatchAlarmItem({
    required this.id,
    required this.enabled,
    required this.hour,
    required this.minute,
    required this.daysMask,
    required this.label,
  });

  final int id; // 1..5
  final bool enabled;
  final int hour; // 0..23
  final int minute; // 0..59
  /// GlobalVariable bitmask: Sun=1, Mon=2, Tue=4, Wed=8, Thu=16, Fri=32, Sat=64, Everyday=127.
  final int daysMask;
  final String label;

  static const int bitSun = 1;
  static const int bitMon = 2;
  static const int bitTue = 4;
  static const int bitWed = 8;
  static const int bitThu = 16;
  static const int bitFri = 32;
  static const int bitSat = 64;
  static const int everyday = 127;
  static const int weekdays = bitMon | bitTue | bitWed | bitThu | bitFri;

  String get timeFormatted =>
      '${hour.toString().padLeft(2, '0')}:${minute.toString().padLeft(2, '0')}';

  String repeatSummary(bool isTr) {
    if (daysMask == everyday) return isTr ? 'Her gün' : 'Every day';
    if (daysMask == weekdays) return isTr ? 'Hafta içi' : 'Weekdays';
    if (daysMask == (bitSat | bitSun)) return isTr ? 'Hafta sonu' : 'Weekends';
    if (daysMask == 0) return isTr ? 'Tek sefer' : 'Once';
    final labels = isTr
        ? const [(bitMon, 'Pzt'), (bitTue, 'Sal'), (bitWed, 'Çar'), (bitThu, 'Per'), (bitFri, 'Cum'), (bitSat, 'Cmt'), (bitSun, 'Paz')]
        : const [(bitMon, 'Mon'), (bitTue, 'Tue'), (bitWed, 'Wed'), (bitThu, 'Thu'), (bitFri, 'Fri'), (bitSat, 'Sat'), (bitSun, 'Sun')];
    return labels.where((e) => (daysMask & e.$1) != 0).map((e) => e.$2).join(', ');
  }

  WatchAlarmItem copyWith({
    int? id,
    bool? enabled,
    int? hour,
    int? minute,
    int? daysMask,
    String? label,
  }) =>
      WatchAlarmItem(
        id: id ?? this.id,
        enabled: enabled ?? this.enabled,
        hour: hour ?? this.hour,
        minute: minute ?? this.minute,
        daysMask: daysMask ?? this.daysMask,
        label: label ?? this.label,
      );

  Map<String, dynamic> toJson() => {
        'id': id,
        'enabled': enabled,
        'hour': hour,
        'minute': minute,
        'daysMask': daysMask,
        'label': label,
      };

  factory WatchAlarmItem.fromJson(Map<String, dynamic> map) => WatchAlarmItem(
        id: (map['id'] as num?)?.toInt() ?? 1,
        enabled: map['enabled'] == true,
        hour: (map['hour'] as num?)?.toInt() ?? 7,
        minute: (map['minute'] as num?)?.toInt() ?? 0,
        daysMask: (map['daysMask'] as num?)?.toInt() ?? everyday,
        label: (map['label'] as String?) ?? '',
      );
}

class WatchSettingsPrefs {
  const WatchSettingsPrefs({
    this.alarms = const [],
    this.dndEnabled = false,
    this.dndMuteMessages = true,
    this.dndMuteVibration = true,
    this.dndFromHour = 22,
    this.dndFromMinute = 30,
    this.dndToHour = 7,
    this.dndToMinute = 0,
    this.sedentaryEnabled = false,
    this.sedentaryIntervalMin = 60,
    this.sedentaryFromHour = 9,
    this.sedentaryToHour = 18,
    this.sedentaryNoonDnd = true,
    this.waterEnabled = false,
    this.waterIntervalMin = 90,
    this.waterFromHour = 8,
    this.waterToHour = 21,
    this.waterNoonDnd = false,
    this.raiseToWake = true,
    this.screenTimeoutSec = 10,
    this.antiLostEnabled = false,
    this.isLeftHand = true,
    this.watchLanguageId = 16, // Turkish default
    this.is24Hour = true,
    this.isMetric = true,
    this.isCelsius = true,
    this.bt3Enabled = true,
    this.autoReconnect = true,
    this.autoWeatherSync = true,
    this.menstrualEnabled = false,
    this.menstrualStartDate = '20261201',
    this.menstrualPeriodDays = 5,
    this.menstrualCycleDays = 28,
  });

  final List<WatchAlarmItem> alarms;
  final bool dndEnabled;
  final bool dndMuteMessages;
  final bool dndMuteVibration;
  final int dndFromHour;
  final int dndFromMinute;
  final int dndToHour;
  final int dndToMinute;

  final bool sedentaryEnabled;
  final int sedentaryIntervalMin;
  final int sedentaryFromHour;
  final int sedentaryToHour;
  final bool sedentaryNoonDnd;

  final bool waterEnabled;
  final int waterIntervalMin;
  final int waterFromHour;
  final int waterToHour;
  final bool waterNoonDnd;

  final bool raiseToWake;
  final int screenTimeoutSec; // 5..30
  final bool antiLostEnabled;
  final bool isLeftHand;
  final int watchLanguageId;
  final bool is24Hour;
  final bool isMetric;
  final bool isCelsius;
  final bool bt3Enabled;
  final bool autoReconnect;
  final bool autoWeatherSync;
  final bool menstrualEnabled;
  final String menstrualStartDate;
  final int menstrualPeriodDays;
  final int menstrualCycleDays;

  WatchSettingsPrefs copyWith({
    List<WatchAlarmItem>? alarms,
    bool? dndEnabled,
    bool? dndMuteMessages,
    bool? dndMuteVibration,
    int? dndFromHour,
    int? dndFromMinute,
    int? dndToHour,
    int? dndToMinute,
    bool? sedentaryEnabled,
    int? sedentaryIntervalMin,
    int? sedentaryFromHour,
    int? sedentaryToHour,
    bool? sedentaryNoonDnd,
    bool? waterEnabled,
    int? waterIntervalMin,
    int? waterFromHour,
    int? waterToHour,
    bool? waterNoonDnd,
    bool? raiseToWake,
    int? screenTimeoutSec,
    bool? antiLostEnabled,
    bool? isLeftHand,
    int? watchLanguageId,
    bool? is24Hour,
    bool? isMetric,
    bool? isCelsius,
    bool? bt3Enabled,
    bool? autoReconnect,
    bool? autoWeatherSync,
    bool? menstrualEnabled,
    String? menstrualStartDate,
    int? menstrualPeriodDays,
    int? menstrualCycleDays,
  }) =>
      WatchSettingsPrefs(
        alarms: alarms ?? this.alarms,
        dndEnabled: dndEnabled ?? this.dndEnabled,
        dndMuteMessages: dndMuteMessages ?? this.dndMuteMessages,
        dndMuteVibration: dndMuteVibration ?? this.dndMuteVibration,
        dndFromHour: dndFromHour ?? this.dndFromHour,
        dndFromMinute: dndFromMinute ?? this.dndFromMinute,
        dndToHour: dndToHour ?? this.dndToHour,
        dndToMinute: dndToMinute ?? this.dndToMinute,
        sedentaryEnabled: sedentaryEnabled ?? this.sedentaryEnabled,
        sedentaryIntervalMin: sedentaryIntervalMin ?? this.sedentaryIntervalMin,
        sedentaryFromHour: sedentaryFromHour ?? this.sedentaryFromHour,
        sedentaryToHour: sedentaryToHour ?? this.sedentaryToHour,
        sedentaryNoonDnd: sedentaryNoonDnd ?? this.sedentaryNoonDnd,
        waterEnabled: waterEnabled ?? this.waterEnabled,
        waterIntervalMin: waterIntervalMin ?? this.waterIntervalMin,
        waterFromHour: waterFromHour ?? this.waterFromHour,
        waterToHour: waterToHour ?? this.waterToHour,
        waterNoonDnd: waterNoonDnd ?? this.waterNoonDnd,
        raiseToWake: raiseToWake ?? this.raiseToWake,
        screenTimeoutSec: screenTimeoutSec ?? this.screenTimeoutSec,
        antiLostEnabled: antiLostEnabled ?? this.antiLostEnabled,
        isLeftHand: isLeftHand ?? this.isLeftHand,
        watchLanguageId: watchLanguageId ?? this.watchLanguageId,
        is24Hour: is24Hour ?? this.is24Hour,
        isMetric: isMetric ?? this.isMetric,
        isCelsius: isCelsius ?? this.isCelsius,
        bt3Enabled: bt3Enabled ?? this.bt3Enabled,
        autoReconnect: autoReconnect ?? this.autoReconnect,
        autoWeatherSync: autoWeatherSync ?? this.autoWeatherSync,
        menstrualEnabled: menstrualEnabled ?? this.menstrualEnabled,
        menstrualStartDate: menstrualStartDate ?? this.menstrualStartDate,
        menstrualPeriodDays: menstrualPeriodDays ?? this.menstrualPeriodDays,
        menstrualCycleDays: menstrualCycleDays ?? this.menstrualCycleDays,
      );

  Map<String, dynamic> toJson() => {
        'alarms': alarms.map((a) => a.toJson()).toList(),
        'dndEnabled': dndEnabled,
        'dndMuteMessages': dndMuteMessages,
        'dndMuteVibration': dndMuteVibration,
        'dndFromHour': dndFromHour,
        'dndFromMinute': dndFromMinute,
        'dndToHour': dndToHour,
        'dndToMinute': dndToMinute,
        'sedentaryEnabled': sedentaryEnabled,
        'sedentaryIntervalMin': sedentaryIntervalMin,
        'sedentaryFromHour': sedentaryFromHour,
        'sedentaryToHour': sedentaryToHour,
        'sedentaryNoonDnd': sedentaryNoonDnd,
        'waterEnabled': waterEnabled,
        'waterIntervalMin': waterIntervalMin,
        'waterFromHour': waterFromHour,
        'waterToHour': waterToHour,
        'waterNoonDnd': waterNoonDnd,
        'raiseToWake': raiseToWake,
        'screenTimeoutSec': screenTimeoutSec,
        'antiLostEnabled': antiLostEnabled,
        'isLeftHand': isLeftHand,
        'watchLanguageId': watchLanguageId,
        'is24Hour': is24Hour,
        'isMetric': isMetric,
        'isCelsius': isCelsius,
        'bt3Enabled': bt3Enabled,
        'autoReconnect': autoReconnect,
        'autoWeatherSync': autoWeatherSync,
        'menstrualEnabled': menstrualEnabled,
        'menstrualStartDate': menstrualStartDate,
        'menstrualPeriodDays': menstrualPeriodDays,
        'menstrualCycleDays': menstrualCycleDays,
      };

  factory WatchSettingsPrefs.fromJson(Map<String, dynamic> map) {
    final rawAlarms = (map['alarms'] as List?) ?? const [];
    return WatchSettingsPrefs(
      alarms: rawAlarms
          .whereType<Map>()
          .map((e) => WatchAlarmItem.fromJson(Map<String, dynamic>.from(e)))
          .toList(),
      dndEnabled: map['dndEnabled'] == true,
      dndMuteMessages: map['dndMuteMessages'] != false,
      dndMuteVibration: map['dndMuteVibration'] != false,
      dndFromHour: (map['dndFromHour'] as num?)?.toInt() ?? 22,
      dndFromMinute: (map['dndFromMinute'] as num?)?.toInt() ?? 30,
      dndToHour: (map['dndToHour'] as num?)?.toInt() ?? 7,
      dndToMinute: (map['dndToMinute'] as num?)?.toInt() ?? 0,
      sedentaryEnabled: map['sedentaryEnabled'] == true,
      sedentaryIntervalMin: (map['sedentaryIntervalMin'] as num?)?.toInt() ?? 60,
      sedentaryFromHour: (map['sedentaryFromHour'] as num?)?.toInt() ?? 9,
      sedentaryToHour: (map['sedentaryToHour'] as num?)?.toInt() ?? 18,
      sedentaryNoonDnd: map['sedentaryNoonDnd'] != false,
      waterEnabled: map['waterEnabled'] == true,
      waterIntervalMin: (map['waterIntervalMin'] as num?)?.toInt() ?? 90,
      waterFromHour: (map['waterFromHour'] as num?)?.toInt() ?? 8,
      waterToHour: (map['waterToHour'] as num?)?.toInt() ?? 21,
      waterNoonDnd: map['waterNoonDnd'] == true,
      raiseToWake: map['raiseToWake'] != false,
      screenTimeoutSec: (map['screenTimeoutSec'] as num?)?.toInt() ?? 10,
      antiLostEnabled: map['antiLostEnabled'] == true,
      isLeftHand: map['isLeftHand'] != false,
      watchLanguageId: (map['watchLanguageId'] as num?)?.toInt() ?? 16,
      is24Hour: map['is24Hour'] != false,
      isMetric: map['isMetric'] != false,
      isCelsius: map['isCelsius'] != false,
      bt3Enabled: map['bt3Enabled'] != false,
      autoReconnect: map['autoReconnect'] != false,
      autoWeatherSync: map['autoWeatherSync'] != false,
      menstrualEnabled: map['menstrualEnabled'] == true,
      menstrualStartDate: (map['menstrualStartDate'] as String?) ?? '20261201',
      menstrualPeriodDays: (map['menstrualPeriodDays'] as num?)?.toInt() ?? 5,
      menstrualCycleDays: (map['menstrualCycleDays'] as num?)?.toInt() ?? 28,
    );
  }
}
