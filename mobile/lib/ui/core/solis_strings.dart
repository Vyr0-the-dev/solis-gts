enum SolisLocale { tr, en }

/// Complete Turkish (default) and English string catalog for SOLIS.
class SolisStrings {
  const SolisStrings(this.locale);

  final SolisLocale locale;
  bool get isTr => locale == SolisLocale.tr;

  // Navigation tabs
  String get navHome => isTr ? 'Özet' : 'Home';
  String get navWatchfaces => isTr ? 'Kadranlar' : 'Dials';
  String get navHealth => isTr ? 'Sağlık' : 'Health';
  String get navNotify => isTr ? 'Bildirim' : 'Alerts';
  String get navWatch => isTr ? 'Saat' : 'Watch';

  // Connection states
  String get connected => isTr ? 'Bağlı' : 'Connected';
  String get disconnected => isTr ? 'Bağlı Değil' : 'Disconnected';
  String get connecting => isTr ? 'Bağlanıyor…' : 'Connecting…';
  String get discovering => isTr ? 'Servisler okunuyor…' : 'Discovering…';
  String get scanning => isTr ? 'Taranıyor…' : 'Scanning…';
  String get uploading => isTr ? 'Kadran yükleniyor…' : 'Uploading dial…';

  // Dashboard
  String get syncNow => isTr ? 'Eşitle' : 'Sync Now';
  String get connectWatch => isTr ? 'Saate Bağlan' : 'Connect Watch';
  String get disconnectWatch => isTr ? 'Bağlantıyı Kes' : 'Disconnect';
  String get scanWatches => isTr ? 'Saat Ara' : 'Scan Watches';
  String get trueBatteryA2 => isTr ? 'Gerçek Pil (A2)' : 'True Battery (A2)';
  String get activeDial => isTr ? 'Aktif Kadran' : 'Active Watchface';
  String get firmwareLabel => isTr ? 'Yazılım Sürümü' : 'Firmware';
  String get signalLink => isTr ? 'BLE5 Bağlantısı' : 'BLE5 Link';
  String get dfuShieldActive => isTr ? 'DFU Güvenlik Duvarı · Kilitli' : 'DFU Firewall · Locked';
  String get watchProbeTitle => isTr ? 'Donanım Teşhisi' : 'Diagnostics · Watch Probe';
  String get batteryAnalysisTitle => isTr ? 'Pil Analizi' : 'Battery Analysis';
  String get lastSync => isTr ? 'Son okuma' : 'Last probe';

  // Watchfaces
  String get tabCustom13 => isTr ? 'Özel 13' : 'Custom 13';
  String get tabQcyStore => isTr ? 'QCY 110+' : 'QCY 110+';
  String get tabStudio => isTr ? 'Stüdyo' : 'Studio';
  String get importBin => isTr ? '.bin İçe Aktar' : 'Import .bin';
  String get activeBadge => isTr ? 'Aktif' : 'Active';
  String get uploadToWatch => isTr ? 'Saate Yükle' : 'Upload to Watch';
  String get turboRleTitle => isTr ? 'Hızlı RLE Aktarım' : 'Turbo RLE Transfer';
  String get cancel => isTr ? 'İptal' : 'Cancel';
  String get close => isTr ? 'Kapat' : 'Close';

  // Upload phases
  String uploadPhaseLabel(String phase) {
    switch (phase) {
      case 'handshake':
        return isTr ? 'El sıkışma & zaman eşitleme…' : 'Handshake & time sync…';
      case 'transfer':
        return isTr ? 'BLE5 RLE paket aktarımı…' : 'BLE5 RLE packet transfer…';
      case 'finalizing':
        return isTr ? 'Saate kaydediliyor…' : 'Committing dial…';
      case 'verifying':
        return isTr ? 'Aktif kadran doğrulanıyor…' : 'Verifying active dial…';
      case 'complete':
        return isTr ? 'Kadran başarıyla yüklendi' : 'Watchface uploaded cleanly';
      case 'error':
        return isTr ? 'Aktarım hatası' : 'Transfer failed';
      default:
        return isTr ? 'Doğrulandı · Gönderime hazır' : 'Validated · Ready to send';
    }
  }

  // Settings & Samsung S20 FE
  String get settingsTitle => isTr ? 'Saat Ayarları' : 'Watch Settings';
  String get syncTimeAction => isTr ? 'Saat & Tarihi Eşitle' : 'Sync Clock';
  String get deepProbeAction => isTr ? 'Derin Teşhis Taraması' : 'Deep Diagnostic Probe';
  String get batteryOptTitle => isTr
      ? 'Arka Plan Pil Muafiyeti (Samsung)'
      : 'Background Battery Exemption';
  String get batteryOptOk => isTr ? 'Kısıtlamasız · Arka plan aktif' : 'Unrestricted · Active';
  String get batteryOptNeeded => isTr
      ? 'Kesintisiz BLE için "Kısıtlanmamış" yap'
      : 'Set Unrestricted for stable BLE';
  String get languageSetting => isTr ? 'Uygulama Dili' : 'App Language';

  // Capability names (33F1)
  String capabilityLabel(String key) {
    final mapTr = <String, String>{
      'weather7Day': 'Hava 7G',
      'spo2Oxygen': 'SpO2',
      'moodPressureFatigue': 'Stres',
      'bt3Calling': 'BT3 Arama',
      'sosContacts': 'Acil SOS',
      'songInfoPush': 'Müzik',
      'multipleSports': '100+ Spor',
      'customSmsReply': 'Hızlı SMS',
      'unicodeTextPush': 'Bildirim',
      'findPhone': 'Telefonu Bul',
      'sedentaryReminder': 'Hareketsizlik',
      'alertMinHeart': 'Nabız Alarmı',
    };
    final mapEn = <String, String>{
      'weather7Day': 'Weather 7D',
      'spo2Oxygen': 'SpO2',
      'moodPressureFatigue': 'Stress',
      'bt3Calling': 'BT3 Call',
      'sosContacts': 'SOS',
      'songInfoPush': 'Music',
      'multipleSports': '100+ Sport',
      'customSmsReply': 'Quick SMS',
      'unicodeTextPush': 'Notifications',
      'findPhone': 'Find Phone',
      'sedentaryReminder': 'Sedentary',
      'alertMinHeart': 'HR Alert',
    };
    return (isTr ? mapTr[key] : mapEn[key]) ?? key;
  }
}
