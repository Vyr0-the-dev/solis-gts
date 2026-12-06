import 'dart:async';
import 'dart:convert';
import 'dart:io';
import 'dart:ui' as ui;

import 'package:file_picker/file_picker.dart';
import 'package:flutter/foundation.dart';
import 'package:flutter/painting.dart';
import 'package:path/path.dart' as p;
import 'package:path_provider/path_provider.dart';
import 'package:permission_handler/permission_handler.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../../domain/models/health_models.dart';
import '../../domain/models/qcy_store_models.dart';
import '../../domain/models/watch_settings_models.dart';
import '../../domain/models/watch_telemetry.dart';
import '../../domain/models/watchface_item.dart';
import '../../domain/protocol/gts_protocol_decoders.dart';
import '../../domain/watchface/depth_watchface_compiler.dart';
import '../../domain/watchface/rle_codec.dart';
import '../../domain/watchface/watchface_binary.dart';
import '../../ui/core/solis_strings.dart';
import '../services/local_database_service.dart';
import '../services/native_ble_service.dart';
import '../services/native_health_service.dart';
import '../services/native_settings_service.dart';
import '../services/native_smart_service.dart';
import '../services/native_studio_service.dart';
import '../services/open_meteo_service.dart';
import '../services/qcy_store_service.dart';
import '../services/watchface_catalog_service.dart';

/// Central application store & BLE coordinator for SOLIS.
class SolisWatchController extends ChangeNotifier {
  SolisWatchController({
    required NativeBleService bleService,
    required LocalDatabaseService dbService,
    required WatchfaceCatalogService catalogService,
    required QcyStoreService storeService,
    required NativeStudioService studioService,
    required NativeSmartService smartService,
    required OpenMeteoService weatherService,
    required NativeHealthService healthService,
    required NativeSettingsService settingsService,
  })  : _ble = bleService,
        _db = dbService,
        _catalog = catalogService,
        _store = storeService,
        _studio = studioService,
        _smart = smartService,
        _weather = weatherService,
        _health = healthService,
        _settings = settingsService;

  static const String _prefLastMac = 'solis_last_mac';
  static const String _prefLocale = 'solis_locale';
  static const String _prefCityName = 'solis_weather_city';
  static const String _prefCityLat = 'solis_weather_lat';
  static const String _prefCityLon = 'solis_weather_lon';
  static const String _prefQuickSms = 'solis_quick_sms_templates';
  static const String _prefSosJson = 'solis_sos_contacts';
  static const String _prefHealthJson = 'solis_health_monitor_prefs';
  static const String _prefWatchSettingsJson = 'solis_watch_settings_prefs';
  static const String _prefHiddenBundledIds = 'solis_hidden_bundled_watchfaces';
  static const String _prefLastHealthSyncTs = 'solis_last_health_sync_ts';
  static const String _prefHomeCardOrder = 'solis_home_card_order';
  static const String _prefHomeCardHidden = 'solis_home_card_hidden';

  static const List<String> defaultHomeCardOrder = [
    'steps_ring',
    'gps_tracker',
    'biometrics',
    'weather',
    'media',
    'quick_actions',
    'active_dial',
  ];

  final NativeBleService _ble;
  final LocalDatabaseService _db;
  final WatchfaceCatalogService _catalog;
  final QcyStoreService _store;
  final NativeStudioService _studio;
  final NativeSmartService _smart;
  final OpenMeteoService _weather;
  final NativeHealthService _health;
  final NativeSettingsService _settings;

  StreamSubscription<Map<dynamic, dynamic>>? _eventSub;
  final StreamController<String> _cameraShutterController = StreamController<String>.broadcast();
  Stream<String> get cameraShutterStream => _cameraShutterController.stream;

  SolisLocale _locale = SolisLocale.tr;
  SolisLocale get locale => _locale;
  SolisStrings get s => SolisStrings(_locale);

  WatchLinkState _linkState = WatchLinkState.disconnected;
  WatchLinkState get linkState => _linkState;
  bool get isConnected =>
      _linkState == WatchLinkState.ready || _linkState == WatchLinkState.uploading;

  String? _connectedMac;
  String? get connectedMac => _connectedMac;

  String? _connectedName;
  String? get connectedName => _connectedName;

  String? _lastKnownMac;
  String? get lastKnownMac => _lastKnownMac;

  int _mtu = 23;
  int get mtu => _mtu;

  int _maxCommLen = 244;
  int get maxCommLen => _maxCommLen;

  int? _rssi;
  int? get rssi => _rssi;

  bool _isScanning = false;
  bool get isScanning => _isScanning;

  bool _isProbing = false;
  bool get isProbing => _isProbing;

  bool _isSyncingTime = false;
  bool get isSyncingTime => _isSyncingTime;

  String? _lastError;
  String? get lastError => _lastError;

  String? _lastStatusMessage;
  String? get lastStatusMessage => _lastStatusMessage;

  FirewallStatus _firewall = FirewallStatus.defaultActive;
  FirewallStatus get firewall => _firewall;

  DeviceSystemInfo? _systemInfo;
  DeviceSystemInfo? get systemInfo => _systemInfo;

  WatchProbeSnapshot? _probe;
  WatchProbeSnapshot? get probe => _probe;

  UploadProgressState _uploadProgress = UploadProgressState.idle;
  UploadProgressState get uploadProgress => _uploadProgress;

  // Phase 2: Anonymous QCY 110+ Store & Studio
  QcyStoreCatalog? _qcyStoreCatalog;
  QcyStoreCatalog? get qcyStoreCatalog => _qcyStoreCatalog;

  bool _isLoadingStore = false;
  bool get isLoadingStore => _isLoadingStore;

  String? _storeError;
  String? get storeError => _storeError;

  int? _preparingStoreDialId;
  int? get preparingStoreDialId => _preparingStoreDialId;

  List<WatchfaceItem> _studioWatchfaces = const [];
  List<WatchfaceItem> get studioWatchfaces => _studioWatchfaces;

  // Phase 3: Notifications, Weather, Media, Find Phone, Contacts/SOS/SMS
  bool _notificationListenerEnabled = false;
  bool get notificationListenerEnabled => _notificationListenerEnabled;

  SmartNotifPrefs _smartPrefs = SmartNotifPrefs.defaults;
  SmartNotifPrefs get smartPrefs => _smartPrefs;

  MediaNowPlaying _mediaNowPlaying = MediaNowPlaying.empty;
  MediaNowPlaying get mediaNowPlaying => _mediaNowPlaying;

  bool _isFindPhoneRinging = false;
  bool get isFindPhoneRinging => _isFindPhoneRinging;

  String _weatherCityName = 'İstanbul';
  String get weatherCityName => _weatherCityName;
  double _weatherLat = 41.0082;
  double get weatherLat => _weatherLat;
  double _weatherLon = 28.9784;
  double get weatherLon => _weatherLon;

  CityWeatherForecast? _weatherForecast;
  CityWeatherForecast? get weatherForecast => _weatherForecast;

  bool _isLoadingWeather = false;
  bool get isLoadingWeather => _isLoadingWeather;

  bool _isSyncingWeather = false;
  bool get isSyncingWeather => _isSyncingWeather;

  String? _weatherError;
  String? get weatherError => _weatherError;

  List<String> _quickSmsTemplates = const [
    'Toplantıdayım, sonra arayacağım.',
    'Şu an müsait değilim.',
    'Yoldayım, birazdan ulaşacağım.',
  ];
  List<String> get quickSmsTemplates => _quickSmsTemplates;

  List<PhoneContactEntry> _sosContacts = const [];
  List<PhoneContactEntry> get sosContacts => _sosContacts;

  int _relayedNotificationCount = 0;
  int get relayedNotificationCount => _relayedNotificationCount;

  final Map<String, ScannedWatchDevice> _scannedMap = {};
  List<ScannedWatchDevice> get scannedDevices {
    final list = _scannedMap.values.toList();
    list.sort((a, b) {
      if (a.isQcyGts != b.isQcyGts) return a.isQcyGts ? -1 : 1;
      if (a.bonded != b.bonded) return a.bonded ? -1 : 1;
      return b.rssi.compareTo(a.rssi);
    });
    return list;
  }

  List<WatchfaceItem> _bundledWatchfaces = const [];
  List<WatchfaceItem> get bundledWatchfaces => _bundledWatchfaces;

  final Set<String> _hiddenBundledIds = {};
  int get hiddenBundledCount => _hiddenBundledIds.length;

  final List<WatchfaceItem> _importedWatchfaces = [];
  List<WatchfaceItem> get importedWatchfaces => List.unmodifiable(_importedWatchfaces);

  List<WatchfaceItem> get visibleBundledWatchfaces =>
      _bundledWatchfaces.where((w) => !_hiddenBundledIds.contains(w.id)).toList();

  List<WatchfaceItem> get allCustomWatchfaces => [
        ..._importedWatchfaces,
        ...visibleBundledWatchfaces,
      ];

  List<WatchfaceItem> get allKnownWatchfaces => [
        ..._studioWatchfaces,
        ..._importedWatchfaces,
        ..._bundledWatchfaces,
      ];

  List<BatterySample> _batteryHistory = const [];
  List<BatterySample> get batteryHistory => _batteryHistory;

  List<UploadHistoryRecord> _uploadHistory = const [];
  List<UploadHistoryRecord> get uploadHistory => _uploadHistory;

  // --- Phase 4: Health Biometrics, 100+ Sports & Google Health Connect ---
  List<StepHourlyRecord> _stepsHourly = const [];
  List<StepHourlyRecord> get stepsHourly => _stepsHourly;

  List<HrSampleRecord> _hrSamples = const [];
  List<HrSampleRecord> get hrSamples => _hrSamples;

  List<SleepNightRecord> _sleepNights = const [];
  List<SleepNightRecord> get sleepNights => _sleepNights;

  List<Spo2SampleRecord> _spo2Samples = const [];
  List<Spo2SampleRecord> get spo2Samples => _spo2Samples;

  List<StressSampleRecord> _stressSamples = const [];
  List<StressSampleRecord> get stressSamples => _stressSamples;

  List<WorkoutSessionRecord> _workouts = const [];
  List<WorkoutSessionRecord> get workouts => _workouts;

  List<BpSampleRecord> _bpSamples = const [];
  List<BpSampleRecord> get bpSamples => _bpSamples;

  List<BreatheSampleRecord> _breatheSamples = const [];
  List<BreatheSampleRecord> get breatheSamples => _breatheSamples;

  List<StandingSampleRecord> _standingSamples = const [];
  List<StandingSampleRecord> get standingSamples => _standingSamples;

  List<WeightSampleRecord> _weightSamples = const [];
  List<WeightSampleRecord> get weightSamples => _weightSamples;

  List<GpsWorkoutRecord> _gpsWorkouts = const [];
  List<GpsWorkoutRecord> get gpsWorkouts => _gpsWorkouts;

  Map<String, dynamic> _liveGpsState = const {};
  Map<String, dynamic> get liveGpsState => _liveGpsState;

  final List<GpsTrackPointRecord> _liveGpsPoints = [];
  List<GpsTrackPointRecord> get liveGpsPoints => List.unmodifiable(_liveGpsPoints);

  bool get isGpsWorkoutActive => _liveGpsState['isActive'] == true;
  bool get isGpsWorkoutPaused => _liveGpsState['isPaused'] == true;

  List<int> _displaySportIds = const [];
  List<int> get displaySportIds => _displaySportIds;

  List<String> _homeCardOrder = List<String>.from(defaultHomeCardOrder);
  List<String> get homeCardOrder => List.unmodifiable(_homeCardOrder);

  final Set<String> _hiddenHomeCards = <String>{};
  Set<String> get hiddenHomeCards => Set.unmodifiable(_hiddenHomeCards);

  WatchfaceScheduleState _watchfaceSchedule = WatchfaceScheduleState.defaults;
  WatchfaceScheduleState get watchfaceSchedule => _watchfaceSchedule;

  int get todayStandingHours {
    final key = todayDateKey();
    final hours = <int>{};
    for (final s in _standingSamples) {
      if (s.dateKey == key) {
        hours.add(s.startMinute ~/ 60);
      }
    }
    return hours.length;
  }

  double get currentWeightKg =>
      _weightSamples.isNotEmpty ? _weightSamples.first.weightKg : _healthPrefs.weightKg;

  double get currentBmi {
    final h = _healthPrefs.heightCm / 100.0;
    if (h <= 0.5) return 0;
    return currentWeightKg / (h * h);
  }

  HealthMonitorPrefs _healthPrefs = const HealthMonitorPrefs();
  HealthMonitorPrefs get healthPrefs => _healthPrefs;

  HealthConnectStatus _healthConnectStatus = const HealthConnectStatus(
    availability: 'unavailable',
    hasPermissions: false,
    grantedCount: 0,
    requiredCount: 7,
  );
  HealthConnectStatus get healthConnectStatus => _healthConnectStatus;

  bool _isSyncingHealth = false;
  bool get isSyncingHealth => _isSyncingHealth;

  String _healthSyncStage = '';
  String get healthSyncStage => _healthSyncStage;

  int _healthSyncPercent = 0;
  int get healthSyncPercent => _healthSyncPercent;

  DateTime? _lastHealthSyncAt;
  DateTime? get lastHealthSyncAt => _lastHealthSyncAt;

  String? _lastHealthSyncTs;

  bool _isMeasuringLiveHr = false;
  bool get isMeasuringLiveHr => _isMeasuringLiveHr;

  int? _liveHrBpm;
  int? get liveHrBpm => _liveHrBpm;

  bool _isMeasuringLiveSpo2 = false;
  bool get isMeasuringLiveSpo2 => _isMeasuringLiveSpo2;

  int? _liveSpo2Percent;
  int? get liveSpo2Percent => _liveSpo2Percent;

  bool _isMeasuringLiveStress = false;
  bool get isMeasuringLiveStress => _isMeasuringLiveStress;

  StressSampleRecord? _liveStressSample;
  StressSampleRecord? get liveStressSample => _liveStressSample;

  bool _isMeasuringLiveBp = false;
  bool get isMeasuringLiveBp => _isMeasuringLiveBp;

  BpSampleRecord? _liveBpSample;
  BpSampleRecord? get liveBpSample => _liveBpSample;

  bool _isMeasuringLiveBreathe = false;
  bool get isMeasuringLiveBreathe => _isMeasuringLiveBreathe;

  int? _liveBreatheRate;
  int? get liveBreatheRate => _liveBreatheRate;

  int? _activeWorkoutSportId;
  int? get activeWorkoutSportId => _activeWorkoutSportId;

  bool _isWorkoutPaused = false;
  bool get isWorkoutPaused => _isWorkoutPaused;

  DateTime? _activeWorkoutStartedAt;

  List<int> _supportedSportIds = const [];
  List<int> get supportedSportIds => _supportedSportIds;

  LiveWorkoutTelemetry? _liveWorkout;
  LiveWorkoutTelemetry? get liveWorkout => _liveWorkout;

  bool _isPushingHealthConnect = false;
  bool get isPushingHealthConnect => _isPushingHealthConnect;

  Map<String, dynamic>? _bt3State;
  Map<String, dynamic>? get bt3State => _bt3State;

  Map<String, dynamic>? _lastOtaCheck;
  Map<String, dynamic>? get lastOtaCheck => _lastOtaCheck;

  bool _isCheckingOta = false;
  bool get isCheckingOta => _isCheckingOta;

  Map<String, dynamic>? _lastLabDiagnostic;
  Map<String, dynamic>? get lastLabDiagnostic => _lastLabDiagnostic;

  bool _isRunningLab = false;
  bool get isRunningLab => _isRunningLab;

  Timer? _autoWeatherTimer;
  DateTime? _lastWeatherPushedAt;

  // --- Phase 5: Full Watch Settings (Alarms, DND, Reminders, Display, Language, Units) ---
  WatchSettingsPrefs _watchSettings = const WatchSettingsPrefs();
  WatchSettingsPrefs get watchSettings => _watchSettings;

  bool _isSyncingWatchSettings = false;
  bool get isSyncingWatchSettings => _isSyncingWatchSettings;

  static String todayDateKey() {
    final now = DateTime.now();
    return '${now.year.toString().padLeft(4, '0')}'
        '${now.month.toString().padLeft(2, '0')}'
        '${now.day.toString().padLeft(2, '0')}';
  }

  /// Active date key for daily step/HR view (today if synced, else latest available date).
  String get activeHealthDateKey {
    final today = todayDateKey();
    if (_stepsHourly.any((e) => e.dateKey == today) || _hrSamples.any((e) => e.dateKey == today)) {
      return today;
    }
    if (_stepsHourly.isNotEmpty) return _stepsHourly.first.dateKey;
    if (_hrSamples.isNotEmpty) return _hrSamples.last.dateKey;
    return today;
  }

  int get todayTotalSteps {
    final key = activeHealthDateKey;
    return _stepsHourly.where((e) => e.dateKey == key).fold<int>(0, (acc, e) => acc + e.steps);
  }

  double get todayTotalCalories {
    final key = activeHealthDateKey;
    return _stepsHourly.where((e) => e.dateKey == key).fold<double>(0.0, (acc, e) => acc + e.calories);
  }

  double get todayTotalDistanceKm {
    final key = activeHealthDateKey;
    return _stepsHourly.where((e) => e.dateKey == key).fold<double>(0.0, (acc, e) => acc + e.distanceKm);
  }

  Map<int, int> get todayHourlyStepsMap {
    final key = activeHealthDateKey;
    final map = <int, int>{};
    for (final s in _stepsHourly.where((e) => e.dateKey == key)) {
      map[s.hour] = (map[s.hour] ?? 0) + s.steps;
    }
    return map;
  }

  List<HrSampleRecord> get activeDayHrSamples {
    final key = activeHealthDateKey;
    return _hrSamples.where((e) => e.dateKey == key).toList();
  }

  int? get latestHeartRateBpm => _liveHrBpm ?? _hrSamples.lastOrNull?.bpm;
  int? get latestSpo2Percent => _liveSpo2Percent ?? _spo2Samples.lastOrNull?.spo2;
  StressSampleRecord? get latestStressSample => _liveStressSample ?? _stressSamples.lastOrNull;
  BpSampleRecord? get latestBpSample => _liveBpSample ?? _bpSamples.lastOrNull;
  int? get latestBreatheRate => _liveBreatheRate ?? _breatheSamples.lastOrNull?.breathsPerMin;
  SleepNightRecord? get latestSleepNight => _sleepNights.firstOrNull;

  int? get liveBatteryA2 => _probe?.batteryA2 ?? _batteryHistory.lastOrNull?.batteryA2;

  WatchfaceItem? get activeWatchfaceMatch {
    final activeId = _probe?.dialConfig?.activeDialId ?? _probe?.slot0?.dialId;
    if (activeId == null) return null;
    for (final wf in allKnownWatchfaces) {
      if (wf.snNo == activeId) return wf;
    }
    return null;
  }

  String get activeDialDisplayName {
    final matched = activeWatchfaceMatch;
    if (matched != null) return matched.name;
    final activeHex = _probe?.dialConfig?.activeDialIdHex ?? _probe?.slot0?.dialIdHex;
    return activeHex ?? '—';
  }

  Future<void> initialize() async {
    final prefs = await SharedPreferences.getInstance();
    _lastKnownMac = prefs.getString(_prefLastMac);
    final savedLocale = prefs.getString(_prefLocale);
    _locale = savedLocale == 'en' ? SolisLocale.en : SolisLocale.tr;

    _weatherCityName = prefs.getString(_prefCityName) ?? 'İstanbul';
    _weatherLat = prefs.getDouble(_prefCityLat) ?? 41.0082;
    _weatherLon = prefs.getDouble(_prefCityLon) ?? 28.9784;

    final savedSms = prefs.getStringList(_prefQuickSms);
    if (savedSms != null && savedSms.isNotEmpty) {
      _quickSmsTemplates = savedSms;
    }
    final savedSos = prefs.getString(_prefSosJson);
    if (savedSos != null && savedSos.isNotEmpty) {
      try {
        final decoded = (jsonDecode(savedSos) as List<dynamic>)
            .whereType<Map<dynamic, dynamic>>()
            .map(PhoneContactEntry.fromMap)
            .toList();
        _sosContacts = decoded;
      } catch (_) {}
    }

    final savedHealth = prefs.getString(_prefHealthJson);
    if (savedHealth != null && savedHealth.isNotEmpty) {
      try {
        _healthPrefs = HealthMonitorPrefs.fromJson(
          Map<String, dynamic>.from(jsonDecode(savedHealth) as Map),
        );
      } catch (e) {
        debugPrint('Could not decode saved health prefs: $e');
      }
    }
    final savedWatchSettings = prefs.getString(_prefWatchSettingsJson);
    if (savedWatchSettings != null && savedWatchSettings.isNotEmpty) {
      try {
        _watchSettings = WatchSettingsPrefs.fromJson(
          Map<String, dynamic>.from(jsonDecode(savedWatchSettings) as Map),
        );
      } catch (e) {
        debugPrint('Could not decode saved watch settings: $e');
      }
    }

    _lastHealthSyncTs = prefs.getString(_prefLastHealthSyncTs);

    final savedHiddenBundled = prefs.getStringList(_prefHiddenBundledIds);
    if (savedHiddenBundled != null) {
      _hiddenBundledIds
        ..clear()
        ..addAll(savedHiddenBundled);
    }

    final savedCardOrder = prefs.getStringList(_prefHomeCardOrder);
    if (savedCardOrder != null && savedCardOrder.isNotEmpty) {
      final merged = <String>[
        for (final id in savedCardOrder)
          if (defaultHomeCardOrder.contains(id)) id,
        for (final id in defaultHomeCardOrder)
          if (!savedCardOrder.contains(id)) id,
      ];
      _homeCardOrder = merged;
    }
    final savedCardHidden = prefs.getStringList(_prefHomeCardHidden);
    if (savedCardHidden != null) {
      _hiddenHomeCards
        ..clear()
        ..addAll(savedCardHidden);
    }

    _bundledWatchfaces = await _catalog.loadBundledWatchfaces();
    _studioWatchfaces = await _db.loadStudioWatchfaces();
    _batteryHistory = await _db.recentBatterySamples();
    _uploadHistory = await _db.recentUploads();
    await _reloadHealthFromDb();
    _qcyStoreCatalog = await _store.loadCachedCatalog();
    await refreshSystemInfo();
    await refreshSmartState();
    await refreshHealthConnectStatus();
    await loadWatchfaceSchedule();
    await _settings.setAutoReconnect(_watchSettings.autoReconnect).catchError((_) {});

    _eventSub = _ble.events.listen(_handleNativeEvent, onError: (Object err) {
      _lastError = err.toString();
      notifyListeners();
    });

    _autoWeatherTimer?.cancel();
    _autoWeatherTimer = Timer.periodic(const Duration(minutes: 60), (_) {
      if (isConnected && _watchSettings.autoWeatherSync && !_isSyncingWeather) {
        refreshWeather(pushToWatchIfConnected: true);
      }
    });

    final status = await _ble.getStatus();
    _applyNativeStatus(status);
    notifyListeners();
  }

  Future<void> reloadWatchfaceCatalog() async {
    PaintingBinding.instance.imageCache.clear();
    PaintingBinding.instance.imageCache.clearLiveImages();
    _bundledWatchfaces = await _catalog.loadBundledWatchfaces();
    notifyListeners();
  }

  @override
  void dispose() {
    _autoWeatherTimer?.cancel();
    _eventSub?.cancel();
    _cameraShutterController.close();
    super.dispose();
  }

  Future<void> setLocale(SolisLocale newLocale) async {
    _locale = newLocale;
    final prefs = await SharedPreferences.getInstance();
    await prefs.setString(_prefLocale, newLocale == SolisLocale.en ? 'en' : 'tr');
    notifyListeners();
  }

  Future<void> refreshSystemInfo() async {
    try {
      _systemInfo = await _ble.getDeviceSystemInfo();
      _firewall = _systemInfo!.firewall;
      notifyListeners();
    } catch (e) {
      _lastError = e.toString();
      notifyListeners();
    }
  }

  Future<void> refreshSmartState() async {
    try {
      _notificationListenerEnabled = await _smart.isNotificationListenerEnabled();
      _smartPrefs = await _smart.getSmartPrefs();
      _mediaNowPlaying = await _smart.getCurrentMedia();
      _isFindPhoneRinging = await _smart.isFindPhoneRinging();
      notifyListeners();
    } catch (_) {}
  }

  Future<void> openNotificationListenerSettings() async {
    await _smart.openNotificationListenerSettings();
  }

  Future<void> updateSmartPrefs(SmartNotifPrefs updated) async {
    _smartPrefs = updated;
    notifyListeners();
    await _smart.saveSmartPrefs(updated);
  }

  Future<String?> sendTestWatchNotification() async {
    if (!isConnected) {
      _lastError = s.isTr ? 'Önce saate bağlan.' : 'Connect to watch first.';
      notifyListeners();
      return null;
    }
    final sample = s.isTr
        ? 'SOLIS: Şişli’de görüşürüz ❤️🔥 Test başarılı!'
        : 'SOLIS: Watch notification test ❤️🔥 Ready!';
    final res = await _smart.sendTestNotification(sample, messageType: 7);
    if (res['ok'] == true) {
      final cleaned = (res['cleanedText'] as String?) ?? sample;
      _lastStatusMessage = s.isTr
          ? 'Test bildirimi gönderildi: "$cleaned"'
          : 'Test alert sent: "$cleaned"';
      notifyListeners();
      return cleaned;
    }
    _lastError = (res['error'] as String?) ?? 'Notification failed';
    notifyListeners();
    return null;
  }

  // --- Phase 3: Open-Meteo 7-Day Weather (CB) ---

  Future<List<GeocodedCity>> searchWeatherCity(String query) =>
      _weather.searchCity(query);

  Future<bool> detectGpsWeatherCity() async {
    _weatherError = null;
    final perm = await Permission.locationWhenInUse.request();
    if (!perm.isGranted) {
      _weatherError = s.isTr
          ? 'Konum izni gerekli (veya listeden şehir seçebilirsin).'
          : 'Location permission required (or choose a city from the list).';
      notifyListeners();
      return false;
    }
    _isLoadingWeather = true;
    notifyListeners();
    GeocodedCity? detected;
    try {
      final res = await _smart.getCurrentCityLocation();
      if (res['ok'] != true) {
        _weatherError = (res['error'] as String?) ?? 'Location unavailable';
        return false;
      }
      final name = (res['name'] as String?) ?? 'Konumum';
      final lat = (res['latitude'] as num).toDouble();
      final lon = (res['longitude'] as num).toDouble();
      detected = GeocodedCity(name: name, country: 'TR', admin1: '', latitude: lat, longitude: lon);
    } finally {
      _isLoadingWeather = false;
      notifyListeners();
    }
    await selectWeatherCity(detected);
    return true;
  }

  Future<void> selectWeatherCity(GeocodedCity city) async {
    _weatherCityName = city.name;
    _weatherLat = city.latitude;
    _weatherLon = city.longitude;
    final prefs = await SharedPreferences.getInstance();
    await prefs.setString(_prefCityName, city.name);
    await prefs.setDouble(_prefCityLat, city.latitude);
    await prefs.setDouble(_prefCityLon, city.longitude);
    notifyListeners();
    await refreshWeather(pushToWatchIfConnected: true);
  }

  Future<void> refreshWeather({bool pushToWatchIfConnected = false}) async {
    if (_isLoadingWeather) return;
    _isLoadingWeather = true;
    _weatherError = null;
    notifyListeners();
    try {
      _weatherForecast = await _weather.fetchSevenDayForecast(
        cityName: _weatherCityName,
        latitude: _weatherLat,
        longitude: _weatherLon,
      );
      if (pushToWatchIfConnected && isConnected) {
        await pushWeatherToWatch();
      }
    } catch (e) {
      _weatherError = e.toString();
    } finally {
      _isLoadingWeather = false;
      notifyListeners();
    }
  }

  Future<bool> pushWeatherToWatch() async {
    _weatherError = null;
    final fx = _weatherForecast;
    if (fx == null) {
      await refreshWeather(pushToWatchIfConnected: false);
    }
    final latest = _weatherForecast;
    if (latest == null) {
      _weatherError ??= s.isTr ? 'Hava durumu verisi alınamadı.' : 'Weather data unavailable.';
      notifyListeners();
      return false;
    }
    if (!isConnected) {
      _weatherError = s.isTr ? 'Önce saate bağlan.' : 'Connect to watch first.';
      notifyListeners();
      return false;
    }
    _isSyncingWeather = true;
    notifyListeners();
    try {
      // Ensure watch temperature display unit (°C/°F) matches user setting before pushing °C payloads
      // (heals firmware 0x020B56BC uninitialized-r8 Fahrenheit corruption from prior 0xA9 calls).
      await _settings.setDeviceParams(
        screenTimeoutSec: _watchSettings.screenTimeoutSec,
        raiseToWake: _watchSettings.raiseToWake,
        antiLost: _watchSettings.antiLostEnabled,
        tempCelsius: _watchSettings.isCelsius,
      );
      final res = await _smart.syncSevenDayWeather(
        city: latest.cityName,
        currentTemp: latest.currentTempC,
        humidity: latest.humidityPercent,
        uvIndex: latest.uvIndex,
        days: latest.days.map((d) => d.toBleMap()).toList(),
      );
      if (res['ok'] == true) {
        _lastWeatherPushedAt = DateTime.now();
        _lastStatusMessage = s.isTr
            ? '7 günlük hava durumu saate işlendi (${latest.cityName})'
            : '7-day weather synced (${latest.cityName})';
        return true;
      }
      _weatherError = (res['error'] as String?) ?? 'Weather sync failed';
      return false;
    } finally {
      _isSyncingWeather = false;
      notifyListeners();
    }
  }

  // --- Phase 3: Media, Camera, Find Watch / Find Phone ---

  Future<void> dispatchMediaAction(String action) async {
    await _smart.dispatchMediaAction(action);
    await Future<void>.delayed(const Duration(milliseconds: 250));
    _mediaNowPlaying = await _smart.getCurrentMedia();
    notifyListeners();
  }

  Future<bool> pushCurrentMediaToWatch() async {
    if (!isConnected) return false;
    final res = await _smart.pushCurrentMediaToWatch();
    return res['ok'] == true;
  }

  Future<bool> setWatchCameraMode(bool open) async {
    if (!isConnected) return false;
    final res = await _smart.setCameraMode(open);
    return res['ok'] == true;
  }

  Future<bool> ringWatch({bool vibrate = true}) async {
    if (!isConnected) {
      _lastError = s.isTr ? 'Önce saate bağlan.' : 'Connect to watch first.';
      notifyListeners();
      return false;
    }
    final res = await _smart.findWatch(vibrate: vibrate);
    if (res['ok'] == true) {
      _lastStatusMessage = vibrate
          ? (s.isTr
              ? 'Saate bulma titreşimi gönderildi (AB · 02 07 01)'
              : 'Find-watch vibration sent (AB · 02 07 01)')
          : (s.isTr ? 'Saat titreşimi durduruldu' : 'Watch vibration stopped');
      notifyListeners();
      return true;
    }
    _lastError = (res['error'] as String?) ?? 'Find watch failed';
    notifyListeners();
    return false;
  }

  Future<void> stopFindPhoneAlarm() async {
    await _smart.stopFindPhoneAlarm();
    _isFindPhoneRinging = false;
    notifyListeners();
  }

  // --- Phase 3: 99 Contacts, SOS (0x37), Quick SMS (0x46) ---

  Future<List<PhoneContactEntry>> loadPhoneContacts() async {
    final status = await Permission.contacts.request();
    if (!status.isGranted) {
      throw StateError(
        s.isTr ? 'Rehber okuma izni gerekli.' : 'Contacts permission is required.',
      );
    }
    return _smart.loadDeviceContacts();
  }

  Future<bool> syncContactsToWatch(List<PhoneContactEntry> contacts) async {
    if (!isConnected) return false;
    final res = await _smart.syncContacts(contacts);
    if (res['ok'] == true) {
      _lastStatusMessage = s.isTr
          ? '${contacts.length} kişi saate aktarıldı'
          : '${contacts.length} contacts synced to watch';
      notifyListeners();
      return true;
    }
    _lastError = (res['error'] as String?) ?? 'Contacts sync failed';
    notifyListeners();
    return false;
  }

  Future<bool> saveAndSyncSosContacts(List<PhoneContactEntry> contacts) async {
    _sosContacts = contacts.take(5).toList();
    final prefs = await SharedPreferences.getInstance();
    await prefs.setString(
      _prefSosJson,
      jsonEncode(_sosContacts.map((e) => e.toMap()).toList()),
    );
    notifyListeners();
    if (!isConnected) return true;
    final res = await _smart.syncSosContacts(_sosContacts);
    if (res['ok'] == true) {
      _lastStatusMessage = s.isTr
          ? 'Acil SOS kişileri saate kaydedildi (${_sosContacts.length})'
          : 'Emergency SOS contacts synced (${_sosContacts.length})';
      notifyListeners();
      return true;
    }
    _lastError = (res['error'] as String?) ?? 'SOS sync failed';
    notifyListeners();
    return false;
  }

  Future<bool> saveAndSyncQuickSms(List<String> templates) async {
    _quickSmsTemplates = templates
        .map((e) => e.trim())
        .where((e) => e.isNotEmpty)
        .take(5)
        .toList();
    final prefs = await SharedPreferences.getInstance();
    await prefs.setStringList(_prefQuickSms, _quickSmsTemplates);
    notifyListeners();
    if (!isConnected) return true;
    final res = await _smart.syncQuickSmsReplies(_quickSmsTemplates);
    if (res['ok'] == true) {
      _lastStatusMessage = s.isTr
          ? 'Hızlı SMS şablonları saate aktarıldı (${_quickSmsTemplates.length})'
          : 'Quick SMS replies synced (${_quickSmsTemplates.length})';
      notifyListeners();
      return true;
    }
    _lastError = (res['error'] as String?) ?? 'Quick SMS sync failed';
    notifyListeners();
    return false;
  }

  Future<void> requestBatteryExemption() async {
    await _ble.requestBatteryOptimizationExemption();
    await Future<void>.delayed(const Duration(milliseconds: 800));
    await refreshSystemInfo();
  }

  Future<bool> ensureBlePermissions() async {
    final statuses = await [
      Permission.bluetoothScan,
      Permission.bluetoothConnect,
      Permission.notification,
    ].request();
    final scanOk = statuses[Permission.bluetoothScan]?.isGranted ?? false;
    final connectOk = statuses[Permission.bluetoothConnect]?.isGranted ?? false;
    if (!scanOk || !connectOk) {
      _lastError = s.isTr
          ? 'Bluetooth tarama ve bağlantı izinleri gerekli.'
          : 'Bluetooth scan and connect permissions are required.';
      notifyListeners();
      return false;
    }
    return true;
  }

  Future<void> startScan() async {
    _lastError = null;
    if (!await ensureBlePermissions()) return;

    _scannedMap.clear();
    _isScanning = true;
    notifyListeners();

    final res = await _ble.startScan(timeoutMs: 12000);
    if (res['ok'] != true) {
      _isScanning = false;
      _lastError = (res['error'] as String?) ?? 'Scan failed';
      notifyListeners();
    }
  }

  Future<void> stopScan() async {
    await _ble.stopScan();
    _isScanning = false;
    notifyListeners();
  }

  Future<bool> connectToWatch(String mac) async {
    _lastError = null;
    if (!await ensureBlePermissions()) return false;

    _linkState = WatchLinkState.connecting;
    notifyListeners();

    final res = await _ble.connect(mac);
    if (res['ok'] != true) {
      _linkState = WatchLinkState.disconnected;
      _lastError = (res['error'] as String?) ?? 'Connection failed';
      notifyListeners();
      return false;
    }

    _connectedMac = (res['mac'] as String?) ?? mac;
    _connectedName = (res['name'] as String?) ?? 'QCY Watch GTS';
    _mtu = (res['mtu'] as num?)?.toInt() ?? _mtu;
    _maxCommLen = (res['maxCommLen'] as num?)?.toInt() ?? _maxCommLen;
    _linkState = WatchLinkState.ready;

    final prefs = await SharedPreferences.getInstance();
    await prefs.setString(_prefLastMac, _connectedMac!);
    _lastKnownMac = _connectedMac;
    notifyListeners();

    await probeWatch(deep: false);
    if (_watchSettings.autoWeatherSync) {
      final stale = _lastWeatherPushedAt == null ||
          DateTime.now().difference(_lastWeatherPushedAt!).inMinutes >= 55;
      if (stale) {
        unawaited(refreshWeather(pushToWatchIfConnected: true));
      }
    }
    return true;
  }

  Future<void> disconnectWatch() async {
    await _ble.disconnect();
    _linkState = WatchLinkState.disconnected;
    notifyListeners();
  }

  Future<bool> probeWatch({bool deep = false}) async {
    if (!isConnected || _isProbing) return false;
    _isProbing = true;
    _lastError = null;
    notifyListeners();

    try {
      final res = await _ble.probeWatch(deep: deep);
      if (res['ok'] != true) {
        _lastError = (res['error'] as String?) ?? 'Probe failed';
        return false;
      }

      final snapshot = WatchProbeSnapshot.fromMap(res);
      _probe = snapshot;
      _mtu = snapshot.mtu;
      _maxCommLen = snapshot.maxCommLen;
      _rssi = snapshot.rssi;
      _firewall = snapshot.firewall;

      if (snapshot.batteryA2 != null) {
        await _db.insertBatterySample(
          BatterySample(
            timestamp: snapshot.timestamp,
            batteryA2: snapshot.batteryA2!,
            batteryGatt2A19: snapshot.batteryGatt2A19,
            mac: snapshot.mac,
          ),
        );
        _batteryHistory = await _db.recentBatterySamples();
      }
      return true;
    } catch (e) {
      _lastError = e.toString();
      return false;
    } finally {
      _isProbing = false;
      notifyListeners();
    }
  }

  Future<bool> syncWatchClockAndProbe() async {
    if (!isConnected || _isSyncingTime) return false;
    _isSyncingTime = true;
    _lastError = null;
    _lastStatusMessage = null;
    notifyListeners();

    try {
      final res = await _ble.syncTime();
      if (res['ok'] != true) {
        _lastError = (res['error'] as String?) ?? 'Time sync failed';
        return false;
      }
      _lastStatusMessage = s.isTr
          ? 'Saat & tarih eşitlendi'
          : 'Clock synchronized';
      await probeWatch(deep: false);
      return true;
    } catch (e) {
      _lastError = e.toString();
      return false;
    } finally {
      _isSyncingTime = false;
      notifyListeners();
    }
  }

  // --- Phase 2: Anonymous QCY 110+ Store ---

  Future<void> loadQcyStore({bool forceRefresh = false}) async {
    if (_isLoadingStore) return;
    _isLoadingStore = true;
    _storeError = null;
    notifyListeners();

    try {
      _qcyStoreCatalog = await _store.fetchLiveCatalog(forceRefresh: forceRefresh);
    } catch (e) {
      _storeError = e.toString();
    } finally {
      _isLoadingStore = false;
      notifyListeners();
    }
  }

  Future<WatchfaceItem?> prepareQcyStoreDial(QcyStoreDial dial) async {
    if (_preparingStoreDialId != null) return null;
    _preparingStoreDialId = dial.id;
    _storeError = null;
    notifyListeners();

    try {
      return await _store.prepareWatchfaceForUpload(dial);
    } catch (e) {
      _storeError = e.toString();
      return null;
    } finally {
      _preparingStoreDialId = null;
      notifyListeners();
    }
  }

  // --- Phase 2: On-Device ML Kit Depth Studio ---

  Future<SegmentedPhotoResult> segmentPhotoForStudio(String imagePath) {
    return _studio.segmentPhoto(imagePath);
  }

  Future<WatchfaceItem> compileAndSaveStudioWatchface({
    Uint8List? bgRgba,
    List<Uint8List>? bgFramesRgba,
    Uint8List? fgMask,
    required DepthStudioConfig config,
  }) async {
    final nowMs = DateTime.now().millisecondsSinceEpoch;
    final snNo = 0x00F10000 | ((nowMs & 0xFFFE) + 1);
    final compiled = await DepthWatchfaceCompiler.compile(
      bgRgba: bgRgba,
      bgFramesRgba: bgFramesRgba,
      fgMask: fgMask,
      config: config,
      snNo: snNo,
    );

    final docs = await getApplicationDocumentsDirectory();
    final studioDir = Directory(p.join(docs.path, 'studio_dials'));
    if (!studioDir.existsSync()) {
      studioDir.createSync(recursive: true);
    }

    final id = 'studio_$nowMs';
    final binPath = p.join(studioDir.path, '$id.bin');
    final pngPath = p.join(studioDir.path, '$id.png');
    await File(binPath).writeAsBytes(compiled.binBytes, flush: true);

    final pngBytes = await _encodeRgbaToPng(
      compiled.previewRgba,
      DepthWatchfaceCompiler.screenW,
      DepthWatchfaceCompiler.screenH,
    );
    await File(pngPath).writeAsBytes(pngBytes, flush: true);

    final cleanName = config.name.trim().isEmpty
        ? (s.isTr ? 'Derinlik Kadranı' : 'Depth Dial')
        : config.name.trim();

    final item = WatchfaceItem(
      id: id,
      snNo: compiled.snNo,
      snNoHex: compiled.snNoHex,
      name: cleanName,
      sizeBytes: compiled.binBytes.length,
      originalSizeBytes: compiled.rawSizeBytes,
      compressionMode: 2,
      source: WatchfaceSource.studioCreated,
      localFilePath: binPath,
      previewFilePath: pngPath,
      localBytes: compiled.binBytes,
      previewRgba: compiled.previewRgba,
    );

    await _db.upsertStudioWatchface(item);
    _studioWatchfaces = await _db.loadStudioWatchfaces();
    notifyListeners();
    return item;
  }

  Future<void> deleteStudioWatchface(WatchfaceItem item) async {
    await _db.deleteStudioWatchface(item.id);
    if (item.localFilePath != null) {
      final f = File(item.localFilePath!);
      if (f.existsSync()) f.deleteSync();
    }
    if (item.previewFilePath != null) {
      final f = File(item.previewFilePath!);
      if (f.existsSync()) f.deleteSync();
    }
    _studioWatchfaces = await _db.loadStudioWatchfaces();
    notifyListeners();
  }

  /// Deletes a user-created Studio watchface or local `.bin` import permanently,
  /// or removes a bundled custom watchface from the user's visible list (restorable).
  Future<void> deleteCustomOrStudioWatchface(WatchfaceItem item) async {
    switch (item.source) {
      case WatchfaceSource.studioCreated:
        await deleteStudioWatchface(item);
        return;
      case WatchfaceSource.localImport:
        _importedWatchfaces.removeWhere((w) => w.id == item.id);
        if (item.localFilePath != null) {
          final f = File(item.localFilePath!);
          if (f.existsSync()) f.deleteSync();
        }
        notifyListeners();
        return;
      case WatchfaceSource.customBundled:
        _hiddenBundledIds.add(item.id);
        final prefs = await SharedPreferences.getInstance();
        await prefs.setStringList(_prefHiddenBundledIds, _hiddenBundledIds.toList());
        notifyListeners();
        return;
      case WatchfaceSource.qcyStore:
        return;
    }
  }

  Future<void> restoreHiddenBundledWatchfaces() async {
    if (_hiddenBundledIds.isEmpty) return;
    _hiddenBundledIds.clear();
    final prefs = await SharedPreferences.getInstance();
    await prefs.remove(_prefHiddenBundledIds);
    notifyListeners();
  }

  Future<Uint8List> loadWatchfaceBinaryBytes(WatchfaceItem item) {
    return _catalog.loadWatchfaceBytes(item);
  }

  /// Persists a watchface modified in the full-detail Binary Watchface Editor.
  /// Supports both in-place override (updating bundled/external/studio/imported dials)
  /// and non-destructive "Save as Copy" with a fresh unique `snNo`.
  Future<WatchfaceItem> saveEditedWatchface({
    required WatchfaceItem original,
    required Uint8List binBytes,
    required Uint8List previewRgba,
    required String name,
    required int snNo,
    required bool isAnimated,
    required bool saveAsCopy,
  }) async {
    final cleanName = name.trim().isEmpty ? original.name : name.trim();
    final pngBytes = await _encodeRgbaToPng(previewRgba, 240, 280);

    if (!saveAsCopy && original.source == WatchfaceSource.studioCreated) {
      final docs = await getApplicationDocumentsDirectory();
      final studioDir = Directory(p.join(docs.path, 'studio_dials'));
      if (!studioDir.existsSync()) {
        studioDir.createSync(recursive: true);
      }
      final binPath = original.localFilePath ?? p.join(studioDir.path, '${original.id}.bin');
      final pngPath = original.previewFilePath ?? p.join(studioDir.path, '${original.id}.png');
      await File(binPath).writeAsBytes(binBytes, flush: true);
      await File(pngPath).writeAsBytes(pngBytes, flush: true);
      await FileImage(File(pngPath)).evict();

      final snHex = '0x${snNo.toRadixString(16).toUpperCase().padLeft(8, '0')}';
      final updated = WatchfaceItem(
        id: original.id,
        snNo: snNo,
        snNoHex: snHex,
        name: cleanName,
        sizeBytes: binBytes.length,
        compressionMode: 2,
        source: WatchfaceSource.studioCreated,
        isAnimated: isAnimated,
        localFilePath: binPath,
        previewFilePath: pngPath,
        localBytes: binBytes,
        previewRgba: previewRgba,
        previewWidth: 240,
        previewHeight: 280,
      );
      await _db.upsertStudioWatchface(updated);
      _studioWatchfaces = await _db.loadStudioWatchfaces();
      _lastStatusMessage = s.isTr
          ? '"$cleanName" kaydedildi (${updated.sizeKiB.toStringAsFixed(1)} KB)'
          : 'Saved "$cleanName" (${updated.sizeKiB.toStringAsFixed(1)} KB)';
      notifyListeners();
      return updated;
    }

    var targetSnNo = snNo;
    if (saveAsCopy && targetSnNo == original.snNo) {
      final nowMs = DateTime.now().millisecondsSinceEpoch;
      targetSnNo = 0x00F20000 | ((nowMs & 0xFFFE) + 1);
    }

    final saved = await _catalog.saveEditedWatchface(
      binBytes: binBytes,
      previewPngBytes: pngBytes,
      previewRgba: previewRgba,
      name: cleanName,
      snNo: targetSnNo,
      isAnimated: isAnimated,
      existingId: saveAsCopy ? null : original.id,
    );
    if (saved.previewFilePath != null) {
      await FileImage(File(saved.previewFilePath!)).evict();
    }

    if (!saveAsCopy && original.source == WatchfaceSource.localImport) {
      _importedWatchfaces.removeWhere((w) => w.id == original.id);
    }
    _hiddenBundledIds.remove(saved.id);
    _bundledWatchfaces = await _catalog.loadBundledWatchfaces();
    _lastStatusMessage = s.isTr
        ? '"$cleanName" kaydedildi (${saved.sizeKiB.toStringAsFixed(1)} KB)'
        : 'Saved "$cleanName" (${saved.sizeKiB.toStringAsFixed(1)} KB)';
    notifyListeners();
    return saved;
  }

  Future<Uint8List> _encodeRgbaToPng(Uint8List rgba, int w, int h) async {
    final completer = Completer<ui.Image>();
    ui.decodeImageFromPixels(rgba, w, h, ui.PixelFormat.rgba8888, completer.complete);
    final img = await completer.future;
    final byteData = await img.toByteData(format: ui.ImageByteFormat.png);
    img.dispose();
    return byteData!.buffer.asUint8List();
  }

  Future<WatchfaceItem?> importLocalBinFile() async {
    _lastError = null;
    final picked = await FilePicker.platform.pickFiles(
      type: FileType.custom,
      allowedExtensions: ['bin'],
      withData: true,
    );
    if (picked == null || picked.files.isEmpty) return null;

    final file = picked.files.single;
    Uint8List? rawBytes = file.bytes;
    if (rawBytes == null && file.path != null) {
      rawBytes = await File(file.path!).readAsBytes();
    }
    if (rawBytes == null || rawBytes.isEmpty) {
      _lastError = s.isTr ? 'Dosya okunamadı.' : 'Failed to read file.';
      notifyListeners();
      return null;
    }

    final initialValidation = WatchfaceBinary.validate(rawBytes);
    if (!initialValidation.isValid) {
      _lastError = initialValidation.errors.join(' · ');
      notifyListeners();
      return null;
    }

    Uint8List finalBytes = rawBytes;
    var header = initialValidation.header!;
    if (!header.isCompressed) {
      final compressed = RleCodec.compressWatchfaceBin(rawBytes, compressionMode: 2);
      final compressedValidation = WatchfaceBinary.validate(compressed);
      if (compressedValidation.isValid && compressed.length < rawBytes.length) {
        finalBytes = compressed;
        header = compressedValidation.header!;
      }
    }

    final preview = WatchfaceBinary.extractPreviewRgba(finalBytes);
    final baseName = file.name.replaceAll(RegExp(r'\.bin$', caseSensitive: false), '');
    final imported = WatchfaceItem(
      id: 'local_${DateTime.now().millisecondsSinceEpoch}',
      snNo: header.snNo,
      snNoHex: header.snNoHex,
      name: baseName,
      sizeBytes: finalBytes.length,
      originalSizeBytes: rawBytes.length,
      compressionMode: header.compressionMode,
      source: WatchfaceSource.localImport,
      localBytes: finalBytes,
      previewRgba: preview?.rgbaBytes,
      previewWidth: preview?.width ?? 240,
      previewHeight: preview?.height ?? 280,
    );

    _importedWatchfaces.insert(0, imported);
    _lastStatusMessage = s.isTr
        ? '${imported.name} doğrulandı (${imported.sizeKiB.toStringAsFixed(1)} KB)'
        : '${imported.name} validated (${imported.sizeKiB.toStringAsFixed(1)} KB)';
    notifyListeners();
    return imported;
  }

  Future<bool> uploadWatchface(WatchfaceItem item) async {
    if (!isConnected) {
      _lastError = s.isTr ? 'Önce saate bağlan.' : 'Connect to watch first.';
      notifyListeners();
      return false;
    }

    _lastError = null;
    _uploadProgress = UploadProgressState(
      phase: 'handshake',
      bytesSent: 0,
      totalBytes: item.sizeBytes,
      percent: 0,
      speedKiBs: 0,
      etaSeconds: 0,
      ackCount: 0,
    );
    notifyListeners();

    try {
      final bytes = await _catalog.loadWatchfaceBytes(item);
      final validation = WatchfaceBinary.validate(bytes);
      if (!validation.isValid) {
        _uploadProgress = UploadProgressState(
          phase: 'error',
          bytesSent: 0,
          totalBytes: bytes.length,
          percent: 0,
          speedKiBs: 0,
          etaSeconds: 0,
          ackCount: 0,
          error: validation.errors.join(' · '),
        );
        notifyListeners();
        return false;
      }

      final res = await _ble.uploadWatchface(bytes);
      final ok = res['ok'] == true;
      final durationSec = (res['totalSeconds'] as num?)?.toDouble() ?? 0.0;
      final speedKiBs = (res['speedKiBs'] as num?)?.toDouble() ?? 0.0;
      final verifiedCfg = GtsProtocolDecoders.decodeDialConfig2601(
        res['verifiedDialConfigHex'] as String?,
      );

      await _db.insertUploadRecord(
        UploadHistoryRecord(
          timestamp: DateTime.now(),
          dialName: item.name,
          snNo: item.snNo,
          sizeBytes: bytes.length,
          durationSeconds: durationSec,
          speedKiBs: speedKiBs,
          verifiedSnNo: verifiedCfg?.activeDialId,
          success: ok,
        ),
      );
      _uploadHistory = await _db.recentUploads();

      if (ok) {
        await probeWatch(deep: false);
      } else {
        _lastError = (res['error'] as String?) ?? 'Upload failed';
      }
      notifyListeners();
      return ok;
    } catch (e) {
      _uploadProgress = UploadProgressState(
        phase: 'error',
        bytesSent: 0,
        totalBytes: item.sizeBytes,
        percent: 0,
        speedKiBs: 0,
        etaSeconds: 0,
        ackCount: 0,
        error: e.toString(),
      );
      _lastError = e.toString();
      notifyListeners();
      return false;
    }
  }

  void resetUploadProgress() {
    if (!_uploadProgress.isActive) {
      _uploadProgress = UploadProgressState.idle;
      notifyListeners();
    }
  }

  Future<void> cancelUpload() async {
    await _ble.cancelUpload();
  }

  void _handleNativeEvent(Map<dynamic, dynamic> event) {
    final type = event['type'] as String?;
    switch (type) {
      case 'state':
        _applyNativeStatus(event);
        notifyListeners();
        break;
      case 'scan_result':
        final dev = ScannedWatchDevice.fromMap(event);
        if (dev.mac.isNotEmpty) {
          _scannedMap[dev.mac] = dev;
          notifyListeners();
        }
        break;
      case 'upload_progress':
        _uploadProgress = UploadProgressState.fromMap(event);
        notifyListeners();
        break;
      case 'scan_error':
        _isScanning = false;
        _lastError = 'BLE Scan error (${event['code']})';
        notifyListeners();
        break;
      case 'media_state':
        _mediaNowPlaying = MediaNowPlaying.fromMap(event);
        notifyListeners();
        break;
      case 'find_phone_state':
        _isFindPhoneRinging = (event['ringing'] as bool?) ?? false;
        notifyListeners();
        break;
      case 'camera_shutter':
        _cameraShutterController.add((event['trigger'] as String?) ?? 'watch');
        break;
      case 'notification_relayed':
        _relayedNotificationCount++;
        notifyListeners();
        break;
      case 'health_sync_progress':
        _healthSyncStage = (event['step'] as String?) ?? '';
        _healthSyncPercent = (event['percent'] as num?)?.toInt() ?? _healthSyncPercent;
        notifyListeners();
        break;
      case 'live_hr':
        final bpm = (event['bpm'] as num?)?.toInt();
        final isFinal = event['isFinal'] == true;
        if (bpm != null && bpm > 0) {
          _liveHrBpm = bpm;
          final now = DateTime.now();
          final rec = HrSampleRecord(
            dateKey: (event['dateKey'] as String?) ?? todayDateKey(),
            minuteOfDay: (event['minuteOfDay'] as num?)?.toInt() ?? (now.hour * 60 + now.minute),
            bpm: bpm,
          );
          _db.upsertSingleHrSample(rec).then((_) => _reloadHealthFromDb());
        }
        if (isFinal) _isMeasuringLiveHr = false;
        notifyListeners();
        break;
      case 'live_spo2':
        final spo2 = (event['spo2'] as num?)?.toInt();
        final isFinal = event['isFinal'] == true;
        if (spo2 != null && spo2 >= 70) {
          _liveSpo2Percent = spo2;
          final now = DateTime.now();
          final rec = Spo2SampleRecord(
            dateKey: todayDateKey(),
            minuteOfDay: now.hour * 60 + now.minute,
            spo2: spo2,
          );
          _db.upsertSingleSpo2Sample(rec).then((_) => _reloadHealthFromDb());
        }
        if (isFinal) _isMeasuringLiveSpo2 = false;
        notifyListeners();
        break;
      case 'live_workout':
        _liveWorkout = LiveWorkoutTelemetry.fromMap(Map<String, dynamic>.from(event));
        notifyListeners();
        break;
      case 'live_stress':
        final stress = (event['stress'] as num?)?.toInt() ?? -1;
        final fatigue = (event['fatigue'] as num?)?.toInt() ?? -1;
        final mood = (event['mood'] as num?)?.toInt() ?? -1;
        final isFinal = event['isFinal'] == true;
        if (stress >= 0 || fatigue >= 0) {
          final now = DateTime.now();
          final rec = StressSampleRecord(
            dateKey: todayDateKey(),
            minuteOfDay: now.hour * 60 + now.minute,
            mood: mood,
            stress: stress,
            fatigue: fatigue,
          );
          _liveStressSample = rec;
          _db.upsertSingleStressSample(rec).then((_) => _reloadHealthFromDb());
        }
        if (isFinal) _isMeasuringLiveStress = false;
        notifyListeners();
        break;
      case 'live_bp':
        final sys = (event['systolic'] as num?)?.toInt();
        final dia = (event['diastolic'] as num?)?.toInt();
        final isFinal = event['isFinal'] == true;
        if (sys != null && dia != null && sys >= 60 && dia >= 35) {
          final now = DateTime.now();
          final rec = BpSampleRecord(
            dateKey: todayDateKey(),
            minuteOfDay: now.hour * 60 + now.minute,
            systolic: sys,
            diastolic: dia,
          );
          _liveBpSample = rec;
          _db.upsertSingleBpSample(rec).then((_) => _reloadHealthFromDb());
        }
        if (isFinal) _isMeasuringLiveBp = false;
        notifyListeners();
        break;
      case 'live_breathe':
        final bpm = (event['breathsPerMin'] as num?)?.toInt();
        final isFinal = event['isFinal'] == true;
        if (bpm != null && bpm >= 5) {
          _liveBreatheRate = bpm;
          final now = DateTime.now();
          final rec = BreatheSampleRecord(
            dateKey: todayDateKey(),
            minuteOfDay: now.hour * 60 + now.minute,
            breathsPerMin: bpm,
          );
          _db.upsertSingleBreatheSample(rec).then((_) => _reloadHealthFromDb());
        }
        if (isFinal) _isMeasuringLiveBreathe = false;
        notifyListeners();
        break;
      case 'quick_sms_sent':
        final ok = event['ok'] == true;
        final phone = (event['phone'] as String?) ?? '';
        _lastStatusMessage = ok
            ? (s.isTr ? 'Hızlı SMS gönderildi ($phone)' : 'Quick SMS sent ($phone)')
            : (s.isTr ? 'Hızlı SMS gönderilemedi (SMS izni kontrol et)' : 'Quick SMS failed (check SMS permission)');
        notifyListeners();
        break;
      case 'auto_reconnected':
        unawaited(probeWatch(deep: false));
        break;
      case 'gps_workout_tick':
        _liveGpsState = Map<String, dynamic>.from(event);
        final lastPt = event['lastPoint'];
        if (lastPt is Map) {
          final pt = GpsTrackPointRecord.fromMap(Map<String, dynamic>.from(lastPt));
          if (_liveGpsPoints.isEmpty || _liveGpsPoints.last.timestampMs != pt.timestampMs) {
            _liveGpsPoints.add(pt);
          }
        }
        final fullPts = event['points'];
        if (fullPts is List && fullPts.isNotEmpty) {
          _liveGpsPoints
            ..clear()
            ..addAll(
              fullPts.whereType<Map>().map((e) => GpsTrackPointRecord.fromMap(Map<String, dynamic>.from(e))),
            );
        }
        notifyListeners();
        break;
      case 'watchface_schedule_applied':
        final slot = (event['slotIndex'] as num?)?.toInt() ?? 1;
        final label = (event['label'] as String?) ?? '';
        _lastStatusMessage = s.isTr
            ? 'Otomatik kadran geçti: Slot #$slot${label.isNotEmpty ? " ($label)" : ""}'
            : 'Scheduled watchface applied: Slot #$slot${label.isNotEmpty ? " ($label)" : ""}';
        notifyListeners();
        break;
    }
  }

  // --- Phase 4: Health Sync, Live Sensors, 100+ Workouts & Health Connect ---

  Future<void> _reloadHealthFromDb() async {
    _stepsHourly = await _db.loadStepsHourly(limitDays: 35);
    _hrSamples = await _db.loadHrSamples(limit: 2500);
    _sleepNights = await _db.loadSleepNights(limit: 35);
    _spo2Samples = await _db.loadSpo2Samples(limit: 600);
    _stressSamples = await _db.loadStressSamples(limit: 600);
    _bpSamples = await _db.loadBpSamples(limit: 400);
    _breatheSamples = await _db.loadBreatheSamples(limit: 400);
    _standingSamples = await _db.loadStandingSamples(limit: 600);
    _weightSamples = await _db.loadWeightSamples(limit: 120);
    _gpsWorkouts = await _db.loadGpsWorkouts(limit: 60);
    _workouts = await _db.loadWorkouts(limit: 80);
    notifyListeners();
  }

  Future<void> _saveHealthPrefs(HealthMonitorPrefs next) async {
    _healthPrefs = next;
    final prefs = await SharedPreferences.getInstance();
    await prefs.setString(_prefHealthJson, jsonEncode(next.toJson()));
    notifyListeners();
  }

  static String _formatSyncTimestamp(DateTime dt) {
    return '${dt.year.toString().padLeft(4, '0')}'
        '${dt.month.toString().padLeft(2, '0')}'
        '${dt.day.toString().padLeft(2, '0')}'
        '${dt.hour.toString().padLeft(2, '0')}'
        '${dt.minute.toString().padLeft(2, '0')}';
  }

  Future<bool> syncAllHealthFromWatch({bool fullResync = false}) async {
    if (_isSyncingHealth) return false;
    _isSyncingHealth = true;
    _healthSyncStage = 'steps';
    _healthSyncPercent = 5;
    _lastError = null;
    notifyListeners();

    try {
      final payload = await _health.syncAllFromWatch(
        heightCm: _healthPrefs.heightCm,
        weightKg: _healthPrefs.weightKg,
        sinceTimestamp: fullResync ? null : _lastHealthSyncTs,
      );
      await _db.upsertHealthBatch(
        stepsHourly: payload.stepsHourly,
        hrSamples: payload.hrSamples,
        sleepNights: payload.sleepNights,
        spo2Samples: payload.spo2Samples,
        stressSamples: payload.stressSamples,
        bpSamples: payload.bpSamples,
        breatheSamples: payload.breatheSamples,
        standingSamples: payload.standingSamples,
        workouts: payload.workouts,
      );
      await _reloadHealthFromDb();
      _lastHealthSyncAt = DateTime.now();
      _lastHealthSyncTs = _formatSyncTimestamp(_lastHealthSyncAt!);
      final prefs = await SharedPreferences.getInstance();
      await prefs.setString(_prefLastHealthSyncTs, _lastHealthSyncTs!);
      _healthSyncPercent = 100;
      final totalRecs = payload.stepsHourly.length +
          payload.hrSamples.length +
          payload.sleepNights.length +
          payload.spo2Samples.length +
          payload.stressSamples.length +
          payload.bpSamples.length +
          payload.breatheSamples.length +
          payload.standingSamples.length +
          payload.workouts.length;
      _lastStatusMessage = s.isTr
          ? 'Sağlık verileri saatten eşitlendi ($totalRecs kayıt)'
          : 'Health telemetry synced from watch ($totalRecs records)';
      if (_healthPrefs.autoHealthConnectPush &&
          _healthConnectStatus.isAvailable &&
          _healthConnectStatus.hasPermissions) {
        unawaited(pushHealthConnectSync());
      }
      return true;
    } catch (e) {
      _lastError = e.toString();
      return false;
    } finally {
      _isSyncingHealth = false;
      notifyListeners();
    }
  }

  Future<void> toggleLiveHeartRate() async {
    final next = !_isMeasuringLiveHr;
    _lastError = null;
    try {
      await _health.setLiveHeartRate(next);
      _isMeasuringLiveHr = next;
      notifyListeners();
    } catch (e) {
      _lastError = e.toString();
      notifyListeners();
    }
  }

  Future<void> set24hHeartRateAuto(bool enabled) async {
    _lastError = null;
    try {
      await _health.set24hHeartRateAuto(enabled);
      await _saveHealthPrefs(_healthPrefs.copyWith(hr24hEnabled: enabled));
      _lastStatusMessage = s.isTr
          ? (enabled ? '24 saat otomatik nabız açıldı (F7 01)' : '24 saat otomatik nabız kapatıldı (F7 02)')
          : (enabled ? '24h auto heart rate enabled' : '24h auto heart rate disabled');
      notifyListeners();
    } catch (e) {
      _lastError = e.toString();
      notifyListeners();
    }
  }

  Future<bool> saveHeartRateAlerts({
    required bool enabled,
    required int minBpm,
    required int maxBpm,
    required int stepGoal,
  }) async {
    _lastError = null;
    try {
      await _health.setHeartRateAlerts(
        enabled: enabled,
        minBpm: minBpm,
        maxBpm: maxBpm,
        stepGoal: stepGoal,
        tempCelsius: _watchSettings.isCelsius,
      );
      await _saveHealthPrefs(
        _healthPrefs.copyWith(
          hrAlertsEnabled: enabled,
          hrMinBpm: minBpm,
          hrMaxBpm: maxBpm,
          stepGoal: stepGoal,
        ),
      );
      _lastStatusMessage = s.isTr
          ? 'Nabız alarmı ($minBpm–$maxBpm BPM) ve adım hedefi ($stepGoal) saate yazıldı'
          : 'HR alerts ($minBpm–$maxBpm BPM) & step goal ($stepGoal) synced to watch';
      notifyListeners();
      return true;
    } catch (e) {
      _lastError = e.toString();
      notifyListeners();
      return false;
    }
  }

  Future<void> toggleLiveSpo2() async {
    final next = !_isMeasuringLiveSpo2;
    _lastError = null;
    try {
      await _health.setLiveSpo2(next);
      _isMeasuringLiveSpo2 = next;
      notifyListeners();
    } catch (e) {
      _lastError = e.toString();
      notifyListeners();
    }
  }

  Future<void> setAutoSpo2(bool enabled, {int? intervalMinutes}) async {
    _lastError = null;
    final iv = intervalMinutes ?? _healthPrefs.spo2IntervalMin;
    try {
      await _health.setAutoSpo2(enabled, intervalMinutes: iv);
      await _saveHealthPrefs(_healthPrefs.copyWith(autoSpo2Enabled: enabled, spo2IntervalMin: iv));
      notifyListeners();
    } catch (e) {
      _lastError = e.toString();
      notifyListeners();
    }
  }

  Future<void> saveSpo2Schedule({
    required bool enabled,
    required int intervalMinutes,
    required bool periodEnabled,
    required int fromHour,
    required int toHour,
  }) async {
    _lastError = null;
    try {
      await _health.setAutoSpo2(enabled, intervalMinutes: intervalMinutes);
      await _health.setSpo2TimePeriod(enabled: periodEnabled, startHour: fromHour, endHour: toHour);
      await _saveHealthPrefs(
        _healthPrefs.copyWith(
          autoSpo2Enabled: enabled,
          spo2IntervalMin: intervalMinutes,
          spo2PeriodEnabled: periodEnabled,
          spo2FromHour: fromHour,
          spo2ToHour: toHour,
        ),
      );
      _lastStatusMessage = s.isTr ? 'SpO2 ölçüm planı saate yazıldı' : 'SpO2 schedule synced';
      notifyListeners();
    } catch (e) {
      _lastError = e.toString();
      notifyListeners();
    }
  }

  Future<void> toggleLiveStress() async {
    final next = !_isMeasuringLiveStress;
    _lastError = null;
    try {
      await _health.setLiveStress(next);
      _isMeasuringLiveStress = next;
      notifyListeners();
    } catch (e) {
      _lastError = e.toString();
      notifyListeners();
    }
  }

  Future<void> setAutoStress(bool enabled, {int? intervalMinutes}) async {
    _lastError = null;
    final iv = intervalMinutes ?? _healthPrefs.stressIntervalMin;
    try {
      await _health.setAutoStress(enabled, intervalMinutes: iv);
      await _saveHealthPrefs(_healthPrefs.copyWith(autoStressEnabled: enabled, stressIntervalMin: iv));
      notifyListeners();
    } catch (e) {
      _lastError = e.toString();
      notifyListeners();
    }
  }

  Future<void> saveStressSchedule({
    required bool enabled,
    required int intervalMinutes,
    required bool periodEnabled,
    required int fromHour,
    required int toHour,
  }) async {
    _lastError = null;
    try {
      await _health.setAutoStress(enabled, intervalMinutes: intervalMinutes);
      await _health.setStressTimePeriod(enabled: periodEnabled, startHour: fromHour, endHour: toHour);
      await _saveHealthPrefs(
        _healthPrefs.copyWith(
          autoStressEnabled: enabled,
          stressIntervalMin: intervalMinutes,
          stressPeriodEnabled: periodEnabled,
          stressFromHour: fromHour,
          stressToHour: toHour,
        ),
      );
      _lastStatusMessage = s.isTr ? 'Stres ölçüm planı saate yazıldı' : 'Stress schedule synced';
      notifyListeners();
    } catch (e) {
      _lastError = e.toString();
      notifyListeners();
    }
  }

  Future<void> toggleLiveBp() async {
    final next = !_isMeasuringLiveBp;
    _lastError = null;
    try {
      await _health.setLiveBp(next);
      _isMeasuringLiveBp = next;
      notifyListeners();
    } catch (e) {
      _lastError = e.toString();
      notifyListeners();
    }
  }

  Future<void> toggleLiveBreathe() async {
    final next = !_isMeasuringLiveBreathe;
    _lastError = null;
    try {
      await _health.setLiveBreathe(next);
      _isMeasuringLiveBreathe = next;
      notifyListeners();
    } catch (e) {
      _lastError = e.toString();
      notifyListeners();
    }
  }

  Future<void> setAutoBreathe(bool enabled) async {
    _lastError = null;
    try {
      await _health.setAutoBreathe(enabled);
      await _saveHealthPrefs(_healthPrefs.copyWith(autoBreatheEnabled: enabled));
      notifyListeners();
    } catch (e) {
      _lastError = e.toString();
      notifyListeners();
    }
  }

  Future<void> setAutoHealthConnectPush(bool enabled) async {
    await _saveHealthPrefs(_healthPrefs.copyWith(autoHealthConnectPush: enabled));
  }

  Future<bool> saveBodyProfileAndGoals({
    required int heightCm,
    required double weightKg,
    required int age,
    required bool isMale,
    required int stepGoal,
    required int calorieGoalKcal,
    required int distanceGoalMeters,
  }) async {
    _lastError = null;
    await _saveHealthPrefs(
      _healthPrefs.copyWith(
        heightCm: heightCm,
        weightKg: weightKg,
        age: age,
        isMale: isMale,
        stepGoal: stepGoal,
        calorieGoalKcal: calorieGoalKcal,
        distanceGoalMeters: distanceGoalMeters,
      ),
    );
    if (!isConnected) return true;
    try {
      await _settings.setDeviceParams(
        screenTimeoutSec: _watchSettings.screenTimeoutSec,
        raiseToWake: _watchSettings.raiseToWake,
        antiLost: _watchSettings.antiLostEnabled,
        tempCelsius: _watchSettings.isCelsius,
        heightCm: heightCm,
        weightKg: weightKg.round(),
        age: age,
        isMale: isMale,
      );
      await _settings.setTodayTargets(
        steps: stepGoal,
        caloriesKcal: calorieGoalKcal,
        distanceMeters: distanceGoalMeters,
      );
      _lastStatusMessage = s.isTr
          ? 'Vücut profili ve günlük hedefler (0xA9 / 0x3F) saate yazıldı'
          : 'Body profile & daily goals synced';
      notifyListeners();
      return true;
    } catch (e) {
      _lastError = e.toString();
      notifyListeners();
      return false;
    }
  }

  Future<void> startWatchWorkout(int sportId) async {
    _lastError = null;
    try {
      await _health.startWatchWorkout(sportId);
      _activeWorkoutSportId = sportId;
      _isWorkoutPaused = false;
      _activeWorkoutStartedAt = DateTime.now();
      _liveWorkout = LiveWorkoutTelemetry(
        sportId: sportId,
        hr: _liveHrBpm ?? 0,
        calories: 0,
        paceSec: 0,
        steps: 0,
        count: 0,
        distanceKm: 0,
      );
      notifyListeners();
    } catch (e) {
      _lastError = e.toString();
      notifyListeners();
    }
  }

  Future<void> togglePauseResumeWorkout() async {
    final sportId = _activeWorkoutSportId;
    if (sportId == null) return;
    final nextPause = !_isWorkoutPaused;
    final durSec = _activeWorkoutStartedAt != null
        ? DateTime.now().difference(_activeWorkoutStartedAt!).inSeconds
        : 0;
    _lastError = null;
    try {
      await _health.pauseResumeWorkout(pause: nextPause, sportId: sportId, durationSec: durSec);
      _isWorkoutPaused = nextPause;
      notifyListeners();
    } catch (e) {
      _lastError = e.toString();
      notifyListeners();
    }
  }

  Future<void> stopWatchWorkout() async {
    final sportId = _activeWorkoutSportId ?? 1;
    _lastError = null;
    try {
      await _health.stopWatchWorkout(sportId);
      _activeWorkoutSportId = null;
      _isWorkoutPaused = false;
      _activeWorkoutStartedAt = null;
      _liveWorkout = null;
      notifyListeners();
    } catch (e) {
      _lastError = e.toString();
      notifyListeners();
    }
  }

  Future<List<int>> fetchWatchSupportedSports() async {
    if (!isConnected) return _supportedSportIds;
    _lastError = null;
    try {
      _supportedSportIds = await _health.querySupportedSports();
      _lastStatusMessage = s.isTr
          ? 'Saat ${_supportedSportIds.length} spor modunu destekliyor (FD 66 AA)'
          : 'Watch reports ${_supportedSportIds.length} supported sports';
      notifyListeners();
      return _supportedSportIds;
    } catch (e) {
      _lastError = e.toString();
      notifyListeners();
      return _supportedSportIds;
    }
  }

  Future<({bool isActive, int sportId})?> queryWatchActiveSport() async {
    if (!isConnected) return null;
    _lastError = null;
    try {
      final res = await _health.queryCurrentSport();
      if (res.isActive && res.sportId > 0) {
        _activeWorkoutSportId = res.sportId;
        _activeWorkoutStartedAt ??= DateTime.now();
      } else {
        _activeWorkoutSportId = null;
      }
      notifyListeners();
      return res;
    } catch (e) {
      _lastError = e.toString();
      notifyListeners();
      return null;
    }
  }

  Future<List<int>> fetchWatchDisplaySports() async {
    if (!isConnected) return _displaySportIds;
    _lastError = null;
    try {
      _displaySportIds = await _health.queryDisplaySports();
      notifyListeners();
      return _displaySportIds;
    } catch (e) {
      _lastError = e.toString();
      notifyListeners();
      return _displaySportIds;
    }
  }

  Future<bool> saveWatchDisplaySports(List<int> sportIds) async {
    if (!isConnected || sportIds.isEmpty) return false;
    _lastError = null;
    try {
      await _health.setDisplaySports(sportIds);
      _displaySportIds = List<int>.from(sportIds);
      _lastStatusMessage = s.isTr
          ? 'Saat spor menüsü güncellendi (${sportIds.length} spor, FD 55)'
          : 'Watch sport menu updated (${sportIds.length} sports)';
      notifyListeners();
      return true;
    } catch (e) {
      _lastError = e.toString();
      notifyListeners();
      return false;
    }
  }

  Future<bool> deleteWatchStressHistory() async {
    if (!isConnected) return false;
    _lastError = null;
    try {
      await _health.deleteWatchStressHistory();
      _lastStatusMessage = s.isTr
          ? 'Saatteki stres/ruh hali geçmişi temizlendi (0x44 0C)'
          : 'Watch stress history cleared (0x44 0C)';
      notifyListeners();
      return true;
    } catch (e) {
      _lastError = e.toString();
      notifyListeners();
      return false;
    }
  }

  Future<bool> switchActiveWatchFaceSlot(int slotIndex) async {
    if (!isConnected) return false;
    _lastError = null;
    try {
      await _settings.setActiveWatchFace(slotIndex);
      _lastStatusMessage = s.isTr
          ? 'Saat kadranı Slot #$slotIndex olarak değiştirildi (0x26 06)'
          : 'Switched active watchface to Slot #$slotIndex (0x26 06)';
      notifyListeners();
      return true;
    } catch (e) {
      _lastError = e.toString();
      notifyListeners();
      return false;
    }
  }

  Future<void> loadWatchfaceSchedule() async {
    try {
      _watchfaceSchedule = await _settings.getWatchfaceSchedule();
      notifyListeners();
    } catch (_) {}
  }

  Future<void> saveWatchfaceSchedule({
    required bool enabled,
    required List<WatchfaceScheduleRuleItem> rules,
  }) async {
    _watchfaceSchedule = WatchfaceScheduleState(enabled: enabled, rules: List<WatchfaceScheduleRuleItem>.from(rules));
    notifyListeners();
    try {
      await _settings.saveWatchfaceSchedule(enabled: enabled, rules: rules);
      _lastStatusMessage = s.isTr
          ? (enabled ? 'Kadran zamanlayıcı aktif (${rules.where((r) => r.enabled).length} kural)' : 'Kadran zamanlayıcı kapatıldı')
          : (enabled ? 'Watchface scheduler enabled (${rules.where((r) => r.enabled).length} rules)' : 'Watchface scheduler disabled');
      notifyListeners();
    } catch (e) {
      _lastError = e.toString();
      notifyListeners();
    }
  }

  Future<void> applyWatchfaceScheduleNow() async {
    if (!isConnected) return;
    _lastError = null;
    try {
      final res = await _settings.applyWatchfaceScheduleNow();
      if (res['ok'] == true && res['applied'] == true) {
        final slot = (res['slotIndex'] as num?)?.toInt() ?? 1;
        _lastStatusMessage = s.isTr ? 'Aktif kural uygulandı: Slot #$slot (0x26 06)' : 'Active rule applied: Slot #$slot';
      } else if (res['reason'] == 'no_rule') {
        _lastStatusMessage = s.isTr ? 'Şu saat için etkin kural bulunamadı' : 'No active rule for current time';
      }
      notifyListeners();
    } catch (e) {
      _lastError = e.toString();
      notifyListeners();
    }
  }

  Future<void> syncMusicVolumeToWatch({int? volumePercent}) async {
    if (!isConnected) return;
    try {
      await _smart.syncMusicVolume(volumePercent: volumePercent);
    } catch (_) {}
  }

  // --- Weight & BMI Tracker ---

  Future<void> addWeightSample(double weightKg, {String note = '', bool syncToWatch = true}) async {
    final clamped = double.parse(weightKg.clamp(25.0, 250.0).toStringAsFixed(1));
    await _db.insertWeightSample(weightKg: clamped, note: note.trim());
    await _saveHealthPrefs(_healthPrefs.copyWith(weightKg: clamped));
    _weightSamples = await _db.loadWeightSamples(limit: 120);
    if (syncToWatch && isConnected) {
      unawaited(
        _settings
            .setDeviceParams(
              heightCm: _healthPrefs.heightCm,
              weightKg: clamped.round(),
              age: _healthPrefs.age,
              isMale: _healthPrefs.isMale,
              tempCelsius: _watchSettings.isCelsius,
            )
            .catchError((_) {}),
      );
    }
    _lastStatusMessage = s.isTr ? 'Kilo kaydedildi: ${clamped.toStringAsFixed(1)} kg' : 'Weight logged: ${clamped.toStringAsFixed(1)} kg';
    notifyListeners();
  }

  Future<void> deleteWeightSample(int id) async {
    await _db.deleteWeightSample(id);
    _weightSamples = await _db.loadWeightSamples(limit: 120);
    notifyListeners();
  }

  // --- Strava-Grade Outdoor GPS Workout Tracker ---

  Future<void> syncLiveGpsStateFromNative() async {
    try {
      final snap = await _health.getGpsWorkoutState();
      if (snap.isNotEmpty) {
        _liveGpsState = snap;
        final pts = snap['points'];
        if (pts is List) {
          _liveGpsPoints
            ..clear()
            ..addAll(pts.whereType<Map>().map((e) => GpsTrackPointRecord.fromMap(Map<String, dynamic>.from(e))));
        }
        notifyListeners();
      }
    } catch (_) {}
  }

  Future<bool> startGpsWorkout({required int sportId, bool syncToWatch = true}) async {
    final locStatus = await Permission.locationWhenInUse.request();
    if (!locStatus.isGranted) {
      _lastError = s.isTr ? 'GPS rota kaydı için konum izni gerekli.' : 'Location permission required for GPS tracking.';
      notifyListeners();
      return false;
    }
    _lastError = null;
    _liveGpsPoints.clear();
    try {
      final state = await _health.startGpsWorkout(
        sportId: sportId,
        weightKg: currentWeightKg,
        syncToWatch: syncToWatch && isConnected,
      );
      _liveGpsState = state;
      final pts = state['points'];
      if (pts is List) {
        _liveGpsPoints.addAll(
          pts.whereType<Map>().map((e) => GpsTrackPointRecord.fromMap(Map<String, dynamic>.from(e))),
        );
      }
      notifyListeners();
      return true;
    } catch (e) {
      _lastError = e.toString();
      notifyListeners();
      return false;
    }
  }

  Future<void> togglePauseGpsWorkout({bool syncToWatch = true}) async {
    if (!isGpsWorkoutActive) return;
    final state = isGpsWorkoutPaused
        ? await _health.resumeGpsWorkout(syncToWatch: syncToWatch && isConnected)
        : await _health.pauseGpsWorkout(syncToWatch: syncToWatch && isConnected);
    _liveGpsState = state;
    notifyListeners();
  }

  Future<GpsWorkoutRecord?> stopAndSaveGpsWorkout({String? customTitle, bool syncToWatch = true}) async {
    if (!isGpsWorkoutActive) return null;
    try {
      final raw = await _health.stopGpsWorkout(syncToWatch: syncToWatch && isConnected);
      final sportId = (raw['sportId'] as num?)?.toInt() ?? 1;
      final startedAtMs = (raw['startedAtMs'] as num?)?.toInt() ?? DateTime.now().millisecondsSinceEpoch;
      final durationSec = (raw['durationSec'] as num?)?.toInt() ?? 0;
      final distanceM = (raw['distanceMeters'] as num?)?.toDouble() ?? 0.0;
      final ptsRaw = raw['points'] as List? ?? const [];
      final splitsRaw = raw['splits'] as List? ?? const [];
      final pts = ptsRaw.whereType<Map>().map((e) => GpsTrackPointRecord.fromMap(Map<String, dynamic>.from(e))).toList();
      final splits = splitsRaw.whereType<Map>().map((e) => GpsKmSplitRecord.fromMap(Map<String, dynamic>.from(e))).toList();
      final dt = DateTime.fromMillisecondsSinceEpoch(startedAtMs);
      final periodLabel = dt.hour < 12
          ? (s.isTr ? 'Sabah' : 'Morning')
          : (dt.hour < 17 ? (s.isTr ? 'Öğle' : 'Afternoon') : (s.isTr ? 'Akşam' : 'Evening'));
      final sportName = switch (sportId) {
        1 => s.isTr ? 'Koşu' : 'Run',
        3 => s.isTr ? 'Yürüyüş' : 'Walk',
        5 => s.isTr ? 'Bisiklet' : 'Ride',
        11 => s.isTr ? 'Doğa Yürüyüşü' : 'Hike',
        _ => s.isTr ? 'Açık Hava' : 'Outdoor',
      };
      final record = GpsWorkoutRecord(
        id: 'gps_$startedAtMs',
        sportId: sportId,
        title: (customTitle != null && customTitle.trim().isNotEmpty) ? customTitle.trim() : '$periodLabel $sportName',
        startedAtMs: startedAtMs,
        durationSec: durationSec,
        distanceMeters: distanceM,
        avgSpeedKmh: (raw['avgSpeedKmh'] as num?)?.toDouble() ?? 0.0,
        maxSpeedKmh: (raw['maxSpeedKmh'] as num?)?.toDouble() ?? 0.0,
        avgPaceSec: (raw['avgPaceSec'] as num?)?.toInt() ?? 0,
        elevationGainM: (raw['elevationGainM'] as num?)?.toDouble() ?? 0.0,
        calories: (raw['calories'] as num?)?.toInt() ?? 0,
        avgHr: (raw['avgHr'] as num?)?.toInt() ?? 0,
        maxHr: (raw['maxHr'] as num?)?.toInt() ?? 0,
        points: pts.isNotEmpty ? pts : List<GpsTrackPointRecord>.from(_liveGpsPoints),
        splits: splits,
      );
      if (durationSec >= 5 || record.points.length >= 2) {
        await _db.upsertGpsWorkout(record);
        _gpsWorkouts = await _db.loadGpsWorkouts(limit: 60);
      }
      _liveGpsState = const {};
      _liveGpsPoints.clear();
      _lastStatusMessage = s.isTr
          ? 'GPS antrenmanı kaydedildi (${record.distanceKm.toStringAsFixed(2)} km)'
          : 'GPS workout saved (${record.distanceKm.toStringAsFixed(2)} km)';
      notifyListeners();
      return record;
    } catch (e) {
      _lastError = e.toString();
      notifyListeners();
      return null;
    }
  }

  Future<void> deleteGpsWorkout(String id) async {
    await _db.deleteGpsWorkout(id);
    _gpsWorkouts = await _db.loadGpsWorkouts(limit: 60);
    notifyListeners();
  }

  // --- Home Dashboard Card Customization ---

  Future<void> updateHomeCardLayout({
    required List<String> order,
    required Set<String> hidden,
  }) async {
    _homeCardOrder = List<String>.from(order);
    _hiddenHomeCards
      ..clear()
      ..addAll(hidden);
    final prefs = await SharedPreferences.getInstance();
    await prefs.setStringList(_prefHomeCardOrder, _homeCardOrder);
    await prefs.setStringList(_prefHomeCardHidden, _hiddenHomeCards.toList());
    notifyListeners();
  }

  Future<void> refreshBt3State() async {
    if (!isConnected) return;
    _lastError = null;
    try {
      _bt3State = await _settings.queryBt3State();
      final en = _bt3State?['bt3Enabled'] == true;
      await _saveWatchSettings(_watchSettings.copyWith(bt3Enabled: en));
      notifyListeners();
    } catch (e) {
      _lastError = e.toString();
      notifyListeners();
    }
  }

  Future<void> setBt3CallingEnabled(bool enabled) async {
    await _saveWatchSettings(_watchSettings.copyWith(bt3Enabled: enabled));
    if (!isConnected) return;
    _lastError = null;
    try {
      await _settings.setBt3Enabled(enabled);
      _lastStatusMessage = s.isTr
          ? (enabled ? 'BT 3.0 arama açıldı (0x38)' : 'BT 3.0 arama kapatıldı (0x38)')
          : (enabled ? 'BT 3.0 calling enabled' : 'BT 3.0 calling disabled');
      notifyListeners();
    } catch (e) {
      _lastError = e.toString();
      notifyListeners();
    }
  }

  Future<void> updateMenstrualCycle({
    required bool enabled,
    required String startDate,
    required int periodDays,
    required int cycleDays,
  }) async {
    await _saveWatchSettings(
      _watchSettings.copyWith(
        menstrualEnabled: enabled,
        menstrualStartDate: startDate,
        menstrualPeriodDays: periodDays,
        menstrualCycleDays: cycleDays,
      ),
    );
    if (!isConnected) return;
    _lastError = null;
    try {
      await _settings.setMenstrualCycle(
        enabled: enabled,
        startDate: startDate,
        periodDays: periodDays,
        cycleDays: cycleDays,
      );
      _lastStatusMessage = s.isTr ? 'Kadın sağlığı döngüsü saate yazıldı (0x29)' : 'Cycle settings synced (0x29)';
      notifyListeners();
    } catch (e) {
      _lastError = e.toString();
      notifyListeners();
    }
  }

  Future<void> setAutoReconnect(bool enabled) async {
    await _saveWatchSettings(_watchSettings.copyWith(autoReconnect: enabled));
    await _settings.setAutoReconnect(enabled);
  }

  Future<void> setAutoWeatherSync(bool enabled) async {
    await _saveWatchSettings(_watchSettings.copyWith(autoWeatherSync: enabled));
  }

  Future<bool> requestCallAndSmsPermissions() async {
    final statuses = await [
      Permission.phone,
      Permission.sms,
      Permission.contacts,
    ].request();
    final phoneOk = statuses[Permission.phone]?.isGranted ?? false;
    final smsOk = statuses[Permission.sms]?.isGranted ?? false;
    if (isConnected) {
      await _smart.setEndCallReplySmsStatus(smsOk && _smartPrefs.quickSmsReplyEnabled);
    }
    return phoneOk;
  }

  Future<List<InstalledAppEntry>> loadInstalledApps() => _smart.getInstalledApps();

  Future<void> saveCameraPhotoToGallery(String path) async {
    await _smart.savePhotoToGallery(path);
  }

  Future<Map<String, dynamic>?> runLabDiagnostic(String kind) async {
    if (!isConnected || _isRunningLab) return null;
    _isRunningLab = true;
    _lastError = null;
    notifyListeners();
    try {
      final res = await _ble.runLabDiagnostic(kind);
      final map = Map<String, dynamic>.from(res);
      _lastLabDiagnostic = map;
      if (map['ok'] != true) {
        _lastError = (map['error'] as String?) ?? 'Diagnostic failed';
      }
      return map;
    } catch (e) {
      _lastError = e.toString();
      return null;
    } finally {
      _isRunningLab = false;
      notifyListeners();
    }
  }

  Future<Map<String, dynamic>?> checkQcyFirmwareVersion() async {
    if (_isCheckingOta) return null;
    _isCheckingOta = true;
    _lastError = null;
    notifyListeners();
    try {
      final cur = _probe?.firmwareVersion ?? 'RH303LDV002985';
      _lastOtaCheck = await _store.checkLatestFirmwareVersion(cur);
      return _lastOtaCheck;
    } catch (e) {
      _lastError = e.toString();
      return null;
    } finally {
      _isCheckingOta = false;
      notifyListeners();
    }
  }

  Future<void> refreshHealthConnectStatus() async {
    try {
      _healthConnectStatus = await _health.getHealthConnectStatus();
      notifyListeners();
    } catch (e) {
      debugPrint('Health Connect status check error: $e');
    }
  }

  Future<bool> requestHealthConnectPermissions() async {
    _lastError = null;
    try {
      _healthConnectStatus = await _health.requestHealthConnectPermissions();
      notifyListeners();
      return _healthConnectStatus.hasPermissions;
    } catch (e) {
      _lastError = e.toString();
      notifyListeners();
      return false;
    }
  }

  Future<int?> pushHealthConnectSync() async {
    if (_isPushingHealthConnect) return null;
    _isPushingHealthConnect = true;
    _lastError = null;
    notifyListeners();
    try {
      if (!_healthConnectStatus.hasPermissions) {
        final granted = await requestHealthConnectPermissions();
        if (!granted) return null;
      }
      final count = await _health.pushToHealthConnect(
        stepsHourly: _stepsHourly,
        hrSamples: _hrSamples,
        sleepNights: _sleepNights,
        spo2Samples: _spo2Samples,
        workouts: _workouts,
        isTr: s.isTr,
      );
      _lastStatusMessage = s.isTr
          ? 'Google Health Connect eşitlendi ($count kayıt yazıldı)'
          : 'Synced $count records to Google Health Connect';
      return count;
    } catch (e) {
      _lastError = e.toString();
      return null;
    } finally {
      _isPushingHealthConnect = false;
      notifyListeners();
    }
  }

  // --- Phase 5: Full Watch Settings Sync (Alarms 0x51, DND 0xD7, Reminders 0xD5/0xD4, A9, A0, AF, DE) ---

  Future<void> _saveWatchSettings(WatchSettingsPrefs next) async {
    _watchSettings = next;
    final prefs = await SharedPreferences.getInstance();
    await prefs.setString(_prefWatchSettingsJson, jsonEncode(next.toJson()));
    notifyListeners();
  }

  Future<bool> saveAndSyncAlarms(List<WatchAlarmItem> alarms) async {
    final normalized = [
      for (var i = 0; i < alarms.take(5).length; i++) alarms[i].copyWith(id: i + 1),
    ];
    await _saveWatchSettings(_watchSettings.copyWith(alarms: normalized));
    if (!isConnected) return true;
    _isSyncingWatchSettings = true;
    _lastError = null;
    notifyListeners();
    try {
      await _settings.syncLabelAlarms(normalized);
      _lastStatusMessage = s.isTr
          ? '${normalized.length} alarm saate eşitlendi'
          : 'Synced ${normalized.length} alarms to watch';
      return true;
    } catch (e) {
      _lastError = e.toString();
      return false;
    } finally {
      _isSyncingWatchSettings = false;
      notifyListeners();
    }
  }

  Future<bool> updateDndSettings({
    required bool enabled,
    required bool muteMessages,
    required bool muteVibration,
    required int fromHour,
    required int fromMinute,
    required int toHour,
    required int toMinute,
  }) async {
    final next = _watchSettings.copyWith(
      dndEnabled: enabled,
      dndMuteMessages: muteMessages,
      dndMuteVibration: muteVibration,
      dndFromHour: fromHour,
      dndFromMinute: fromMinute,
      dndToHour: toHour,
      dndToMinute: toMinute,
    );
    await _saveWatchSettings(next);
    if (!isConnected) return true;
    _lastError = null;
    try {
      await _settings.setDnd(
        enabled: enabled,
        muteMessages: muteMessages,
        muteVibration: muteVibration,
        fromHour: fromHour,
        fromMinute: fromMinute,
        toHour: toHour,
        toMinute: toMinute,
      );
      _lastStatusMessage = s.isTr ? 'Rahatsız Etme saate yazıldı' : 'DND synced to watch';
      notifyListeners();
      return true;
    } catch (e) {
      _lastError = e.toString();
      notifyListeners();
      return false;
    }
  }

  Future<bool> updateSedentaryReminder({
    required bool enabled,
    required int intervalMin,
    required int fromHour,
    required int toHour,
    required bool noonDnd,
  }) async {
    await _saveWatchSettings(
      _watchSettings.copyWith(
        sedentaryEnabled: enabled,
        sedentaryIntervalMin: intervalMin,
        sedentaryFromHour: fromHour,
        sedentaryToHour: toHour,
        sedentaryNoonDnd: noonDnd,
      ),
    );
    if (!isConnected) return true;
    _lastError = null;
    try {
      await _settings.setSedentary(
        enabled: enabled,
        intervalMinutes: intervalMin,
        fromHour: fromHour,
        toHour: toHour,
        noDisturbNoon: noonDnd,
      );
      _lastStatusMessage = s.isTr ? 'Hareketsizlik uyarısı güncellendi' : 'Sedentary reminder updated';
      notifyListeners();
      return true;
    } catch (e) {
      _lastError = e.toString();
      notifyListeners();
      return false;
    }
  }

  Future<bool> updateDrinkWaterReminder({
    required bool enabled,
    required int intervalMin,
    required int fromHour,
    required int toHour,
    required bool noonDnd,
  }) async {
    await _saveWatchSettings(
      _watchSettings.copyWith(
        waterEnabled: enabled,
        waterIntervalMin: intervalMin,
        waterFromHour: fromHour,
        waterToHour: toHour,
        waterNoonDnd: noonDnd,
      ),
    );
    if (!isConnected) return true;
    _lastError = null;
    try {
      await _settings.setDrinkWater(
        enabled: enabled,
        intervalMinutes: intervalMin,
        fromHour: fromHour,
        toHour: toHour,
        noDisturbNoon: noonDnd,
      );
      _lastStatusMessage = s.isTr ? 'Su içme hatırlatıcısı güncellendi' : 'Drink water reminder updated';
      notifyListeners();
      return true;
    } catch (e) {
      _lastError = e.toString();
      notifyListeners();
      return false;
    }
  }

  Future<bool> updateDisplayAndWrist({
    bool? raiseToWake,
    int? screenTimeoutSec,
    bool? antiLost,
    bool? isLeftHand,
  }) async {
    final next = _watchSettings.copyWith(
      raiseToWake: raiseToWake,
      screenTimeoutSec: screenTimeoutSec,
      antiLostEnabled: antiLost,
      isLeftHand: isLeftHand,
    );
    await _saveWatchSettings(next);
    if (!isConnected) return true;
    _lastError = null;
    try {
      if (raiseToWake != null || screenTimeoutSec != null || antiLost != null) {
        await _settings.setDeviceParams(
          screenTimeoutSec: next.screenTimeoutSec,
          raiseToWake: next.raiseToWake,
          antiLost: next.antiLostEnabled,
          tempCelsius: next.isCelsius,
        );
      }
      if (isLeftHand != null) {
        await _settings.setWristHand(isLeftHand);
      }
      _lastStatusMessage = s.isTr ? 'Ekran & bilek ayarı saate yazıldı' : 'Display & wrist settings synced';
      notifyListeners();
      return true;
    } catch (e) {
      _lastError = e.toString();
      notifyListeners();
      return false;
    }
  }

  Future<bool> updateUnitsAndLanguage({
    int? watchLanguageId,
    bool? is24Hour,
    bool? isMetric,
    bool? isCelsius,
  }) async {
    final next = _watchSettings.copyWith(
      watchLanguageId: watchLanguageId,
      is24Hour: is24Hour,
      isMetric: isMetric,
      isCelsius: isCelsius,
    );
    await _saveWatchSettings(next);
    if (!isConnected) return true;
    _lastError = null;
    try {
      if (watchLanguageId != null) {
        await _settings.setWatchLanguage(watchLanguageId);
      }
      if (is24Hour != null || isMetric != null) {
        await _settings.setUnitAndClock(metric: next.isMetric, is24Hour: next.is24Hour);
      }
      if (isCelsius != null) {
        await _settings.setDeviceParams(
          screenTimeoutSec: next.screenTimeoutSec,
          raiseToWake: next.raiseToWake,
          antiLost: next.antiLostEnabled,
          tempCelsius: next.isCelsius,
        );
      }
      _lastStatusMessage = s.isTr ? 'Dil & birim ayarları saate yazıldı' : 'Language & unit settings synced';
      notifyListeners();
      return true;
    } catch (e) {
      _lastError = e.toString();
      notifyListeners();
      return false;
    }
  }

  void _applyNativeStatus(Map<dynamic, dynamic> map) {
    _linkState = parseWatchLinkState(map['state'] as String?);
    _connectedMac = (map['mac'] as String?) ?? _connectedMac;
    _connectedName = (map['name'] as String?) ?? _connectedName;
    _mtu = (map['mtu'] as num?)?.toInt() ?? _mtu;
    _maxCommLen = (map['maxCommLen'] as num?)?.toInt() ?? _maxCommLen;
    _rssi = (map['rssi'] as num?)?.toInt() ?? _rssi;
    _isScanning = (map['isScanning'] as bool?) ?? false;
    if (map['firewall'] is Map) {
      _firewall = FirewallStatus.fromMap(map['firewall'] as Map<dynamic, dynamic>);
    }
  }
}
