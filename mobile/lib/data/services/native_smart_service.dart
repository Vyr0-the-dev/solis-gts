import 'package:flutter/services.dart';

class InstalledAppEntry {
  const InstalledAppEntry({required this.packageName, required this.label});

  final String packageName;
  final String label;

  factory InstalledAppEntry.fromMap(Map<dynamic, dynamic> m) => InstalledAppEntry(
        packageName: (m['packageName'] as String?) ?? '',
        label: (m['label'] as String?) ?? '',
      );
}

class SmartNotifPrefs {
  const SmartNotifPrefs({
    required this.masterEnabled,
    required this.whatsapp,
    required this.instagram,
    required this.telegram,
    required this.sms,
    required this.gmail,
    required this.twitter,
    required this.otherApps,
    required this.trEmojiCleaner,
    required this.asciiFoldTurkish,
    required this.mediaSyncEnabled,
    required this.mutedKeywords,
    this.callAlertsEnabled = true,
    this.quickSmsReplyEnabled = true,
    this.customPackages = const [],
    this.cooldownSec = 0,
    this.muteGroupChats = false,
    this.vipOnlyMode = false,
    this.vipSenders = '',
    this.quietHoursEnabled = false,
    this.quietFromHour = 23,
    this.quietToHour = 7,
    this.suppressedCount = 0,
  });

  final bool masterEnabled;
  final bool whatsapp;
  final bool instagram;
  final bool telegram;
  final bool sms;
  final bool gmail;
  final bool twitter;
  final bool otherApps;
  final bool trEmojiCleaner;
  final bool asciiFoldTurkish;
  final bool mediaSyncEnabled;
  final String mutedKeywords;
  final bool callAlertsEnabled;
  final bool quickSmsReplyEnabled;
  final List<String> customPackages;
  final int cooldownSec;
  final bool muteGroupChats;
  final bool vipOnlyMode;
  final String vipSenders;
  final bool quietHoursEnabled;
  final int quietFromHour;
  final int quietToHour;
  final int suppressedCount;

  static const SmartNotifPrefs defaults = SmartNotifPrefs(
    masterEnabled: true,
    whatsapp: true,
    instagram: true,
    telegram: true,
    sms: true,
    gmail: true,
    twitter: false,
    otherApps: false,
    trEmojiCleaner: true,
    asciiFoldTurkish: true,
    mediaSyncEnabled: true,
    mutedKeywords: '',
    callAlertsEnabled: true,
    quickSmsReplyEnabled: true,
    customPackages: [],
    cooldownSec: 0,
    muteGroupChats: false,
    vipOnlyMode: false,
    vipSenders: '',
    quietHoursEnabled: false,
    quietFromHour: 23,
    quietToHour: 7,
    suppressedCount: 0,
  );

  SmartNotifPrefs copyWith({
    bool? masterEnabled,
    bool? whatsapp,
    bool? instagram,
    bool? telegram,
    bool? sms,
    bool? gmail,
    bool? twitter,
    bool? otherApps,
    bool? trEmojiCleaner,
    bool? asciiFoldTurkish,
    bool? mediaSyncEnabled,
    String? mutedKeywords,
    bool? callAlertsEnabled,
    bool? quickSmsReplyEnabled,
    List<String>? customPackages,
    int? cooldownSec,
    bool? muteGroupChats,
    bool? vipOnlyMode,
    String? vipSenders,
    bool? quietHoursEnabled,
    int? quietFromHour,
    int? quietToHour,
    int? suppressedCount,
  }) {
    return SmartNotifPrefs(
      masterEnabled: masterEnabled ?? this.masterEnabled,
      whatsapp: whatsapp ?? this.whatsapp,
      instagram: instagram ?? this.instagram,
      telegram: telegram ?? this.telegram,
      sms: sms ?? this.sms,
      gmail: gmail ?? this.gmail,
      twitter: twitter ?? this.twitter,
      otherApps: otherApps ?? this.otherApps,
      trEmojiCleaner: trEmojiCleaner ?? this.trEmojiCleaner,
      asciiFoldTurkish: asciiFoldTurkish ?? this.asciiFoldTurkish,
      mediaSyncEnabled: mediaSyncEnabled ?? this.mediaSyncEnabled,
      mutedKeywords: mutedKeywords ?? this.mutedKeywords,
      callAlertsEnabled: callAlertsEnabled ?? this.callAlertsEnabled,
      quickSmsReplyEnabled: quickSmsReplyEnabled ?? this.quickSmsReplyEnabled,
      customPackages: customPackages ?? this.customPackages,
      cooldownSec: cooldownSec ?? this.cooldownSec,
      muteGroupChats: muteGroupChats ?? this.muteGroupChats,
      vipOnlyMode: vipOnlyMode ?? this.vipOnlyMode,
      vipSenders: vipSenders ?? this.vipSenders,
      quietHoursEnabled: quietHoursEnabled ?? this.quietHoursEnabled,
      quietFromHour: quietFromHour ?? this.quietFromHour,
      quietToHour: quietToHour ?? this.quietToHour,
      suppressedCount: suppressedCount ?? this.suppressedCount,
    );
  }

  factory SmartNotifPrefs.fromMap(Map<dynamic, dynamic>? m) {
    if (m == null) return defaults;
    final rawPkgs = (m['customPackages'] as List?) ?? const [];
    return SmartNotifPrefs(
      masterEnabled: (m['masterEnabled'] as bool?) ?? true,
      whatsapp: (m['whatsapp'] as bool?) ?? true,
      instagram: (m['instagram'] as bool?) ?? true,
      telegram: (m['telegram'] as bool?) ?? true,
      sms: (m['sms'] as bool?) ?? true,
      gmail: (m['gmail'] as bool?) ?? true,
      twitter: (m['twitter'] as bool?) ?? false,
      otherApps: (m['otherApps'] as bool?) ?? false,
      trEmojiCleaner: (m['trEmojiCleaner'] as bool?) ?? true,
      asciiFoldTurkish: (m['asciiFoldTurkish'] as bool?) ?? true,
      mediaSyncEnabled: (m['mediaSyncEnabled'] as bool?) ?? true,
      mutedKeywords: (m['mutedKeywords'] as String?) ?? '',
      callAlertsEnabled: (m['callAlertsEnabled'] as bool?) ?? true,
      quickSmsReplyEnabled: (m['quickSmsReplyEnabled'] as bool?) ?? true,
      customPackages: rawPkgs.map((e) => e.toString()).toList(),
      cooldownSec: (m['cooldownSec'] as num?)?.toInt() ?? 0,
      muteGroupChats: (m['muteGroupChats'] as bool?) ?? false,
      vipOnlyMode: (m['vipOnlyMode'] as bool?) ?? false,
      vipSenders: (m['vipSenders'] as String?) ?? '',
      quietHoursEnabled: (m['quietHoursEnabled'] as bool?) ?? false,
      quietFromHour: (m['quietFromHour'] as num?)?.toInt() ?? 23,
      quietToHour: (m['quietToHour'] as num?)?.toInt() ?? 7,
      suppressedCount: (m['suppressedCount'] as num?)?.toInt() ?? 0,
    );
  }

  Map<String, dynamic> toMap() => {
        'masterEnabled': masterEnabled,
        'whatsapp': whatsapp,
        'instagram': instagram,
        'telegram': telegram,
        'sms': sms,
        'gmail': gmail,
        'twitter': twitter,
        'otherApps': otherApps,
        'trEmojiCleaner': trEmojiCleaner,
        'asciiFoldTurkish': asciiFoldTurkish,
        'mediaSyncEnabled': mediaSyncEnabled,
        'mutedKeywords': mutedKeywords,
        'callAlertsEnabled': callAlertsEnabled,
        'quickSmsReplyEnabled': quickSmsReplyEnabled,
        'customPackages': customPackages,
        'cooldownSec': cooldownSec,
        'muteGroupChats': muteGroupChats,
        'vipOnlyMode': vipOnlyMode,
        'vipSenders': vipSenders,
        'quietHoursEnabled': quietHoursEnabled,
        'quietFromHour': quietFromHour,
        'quietToHour': quietToHour,
      };
}

class MediaNowPlaying {
  const MediaNowPlaying({
    required this.title,
    required this.artist,
    required this.app,
    required this.isPlaying,
  });

  final String title;
  final String artist;
  final String app;
  final bool isPlaying;

  static const MediaNowPlaying empty = MediaNowPlaying(
    title: '',
    artist: '',
    app: '',
    isPlaying: false,
  );

  bool get hasTrack => title.isNotEmpty || artist.isNotEmpty;

  factory MediaNowPlaying.fromMap(Map<dynamic, dynamic>? m) {
    if (m == null) return empty;
    return MediaNowPlaying(
      title: (m['title'] as String?) ?? '',
      artist: (m['artist'] as String?) ?? '',
      app: (m['app'] as String?) ?? '',
      isPlaying: (m['isPlaying'] as bool?) ?? false,
    );
  }
}

class PhoneContactEntry {
  const PhoneContactEntry({required this.name, required this.phone});

  final String name;
  final String phone;

  Map<String, String> toMap() => {'name': name, 'phone': phone};

  factory PhoneContactEntry.fromMap(Map<dynamic, dynamic> m) => PhoneContactEntry(
        name: (m['name'] as String?) ?? '',
        phone: (m['phone'] as String?) ?? '',
      );
}

/// Typed Flutter bridge to native Android `com.solis.solis_gts/smart` features.
class NativeSmartService {
  static const MethodChannel _channel = MethodChannel('com.solis.solis_gts/smart');

  Future<bool> isNotificationListenerEnabled() async {
    return (await _channel.invokeMethod<bool>('isNotificationListenerEnabled')) ?? false;
  }

  Future<void> openNotificationListenerSettings() async {
    await _channel.invokeMethod('openNotificationListenerSettings');
  }

  Future<SmartNotifPrefs> getSmartPrefs() async {
    final map = await _channel.invokeMethod<Map<dynamic, dynamic>>('getSmartPrefs');
    return SmartNotifPrefs.fromMap(map);
  }

  Future<void> saveSmartPrefs(SmartNotifPrefs prefs) async {
    await _channel.invokeMethod('saveSmartPrefs', prefs.toMap());
  }

  Future<Map<dynamic, dynamic>> sendTestNotification(String text, {int messageType = 7}) async {
    final res = await _channel.invokeMethod<Map<dynamic, dynamic>>(
      'sendTestNotification',
      {'text': text, 'messageType': messageType},
    );
    return res ?? const {'ok': false};
  }

  Future<Map<dynamic, dynamic>> syncSevenDayWeather({
    required String city,
    required int currentTemp,
    required int humidity,
    required int uvIndex,
    required List<Map<String, dynamic>> days,
  }) async {
    final res = await _channel.invokeMethod<Map<dynamic, dynamic>>(
      'syncSevenDayWeather',
      {
        'city': city,
        'currentTemp': currentTemp,
        'humidity': humidity,
        'uvIndex': uvIndex,
        'days': days,
      },
    );
    return res ?? const {'ok': false};
  }

  Future<MediaNowPlaying> getCurrentMedia() async {
    final map = await _channel.invokeMethod<Map<dynamic, dynamic>>('getCurrentMedia');
    return MediaNowPlaying.fromMap(map);
  }

  Future<void> dispatchMediaAction(String action) async {
    await _channel.invokeMethod('dispatchMediaAction', {'action': action});
  }

  Future<Map<dynamic, dynamic>> pushCurrentMediaToWatch() async {
    final res = await _channel.invokeMethod<Map<dynamic, dynamic>>('pushCurrentMediaToWatch');
    return res ?? const {'ok': false};
  }

  Future<Map<dynamic, dynamic>> setCameraMode(bool open) async {
    final res = await _channel.invokeMethod<Map<dynamic, dynamic>>('setCameraMode', {'open': open});
    return res ?? const {'ok': false};
  }

  Future<Map<dynamic, dynamic>> findWatch({bool vibrate = true}) async {
    final res = await _channel.invokeMethod<Map<dynamic, dynamic>>('findWatch', {'vibrate': vibrate});
    return res ?? const {'ok': false};
  }

  Future<Map<dynamic, dynamic>> getCurrentCityLocation() async {
    final res = await _channel.invokeMethod<Map<dynamic, dynamic>>('getCurrentCityLocation');
    return res ?? const {'ok': false, 'error': 'Location failed'};
  }

  Future<void> stopFindPhoneAlarm() async {
    await _channel.invokeMethod('stopFindPhoneAlarm');
  }

  Future<bool> isFindPhoneRinging() async {
    return (await _channel.invokeMethod<bool>('isFindPhoneRinging')) ?? false;
  }

  Future<List<PhoneContactEntry>> loadDeviceContacts() async {
    final res = await _channel.invokeMethod<Map<dynamic, dynamic>>('loadDeviceContacts');
    if (res == null || res['ok'] != true) {
      throw StateError((res?['error'] as String?) ?? 'Contacts unavailable');
    }
    final list = (res['contacts'] as List<dynamic>? ?? const []);
    return list
        .whereType<Map<dynamic, dynamic>>()
        .map(PhoneContactEntry.fromMap)
        .toList();
  }

  Future<Map<dynamic, dynamic>> syncContacts(List<PhoneContactEntry> contacts) async {
    final res = await _channel.invokeMethod<Map<dynamic, dynamic>>(
      'syncContacts',
      {'contacts': contacts.map((c) => c.toMap()).toList()},
    );
    return res ?? const {'ok': false};
  }

  Future<Map<dynamic, dynamic>> syncSosContacts(List<PhoneContactEntry> contacts) async {
    final res = await _channel.invokeMethod<Map<dynamic, dynamic>>(
      'syncSosContacts',
      {'contacts': contacts.map((c) => c.toMap()).toList()},
    );
    return res ?? const {'ok': false};
  }

  Future<Map<dynamic, dynamic>> syncQuickSmsReplies(List<String> templates) async {
    final res = await _channel.invokeMethod<Map<dynamic, dynamic>>(
      'syncQuickSmsReplies',
      {'templates': templates},
    );
    return res ?? const {'ok': false};
  }

  Future<Map<dynamic, dynamic>> setEndCallReplySmsStatus(bool enabled) async {
    final res = await _channel.invokeMethod<Map<dynamic, dynamic>>(
      'setEndCallReplySmsStatus',
      {'enabled': enabled},
    );
    return res ?? const {'ok': false};
  }

  Future<List<InstalledAppEntry>> getInstalledApps() async {
    final res = await _channel.invokeMethod<Map<dynamic, dynamic>>('getInstalledApps');
    if (res == null || res['ok'] != true) return const [];
    final list = (res['apps'] as List<dynamic>? ?? const []);
    return list.whereType<Map<dynamic, dynamic>>().map(InstalledAppEntry.fromMap).toList();
  }

  Future<Map<dynamic, dynamic>> savePhotoToGallery(String path) async {
    final res = await _channel.invokeMethod<Map<dynamic, dynamic>>(
      'savePhotoToGallery',
      {'path': path},
    );
    return res ?? const {'ok': false};
  }

  Future<Map<dynamic, dynamic>> syncMusicVolume({int? volumePercent}) async {
    final res = await _channel.invokeMethod<Map<dynamic, dynamic>>(
      'syncMusicVolume',
      {'volumePercent': ?volumePercent},
    );
    return res ?? const {'ok': false};
  }
}
