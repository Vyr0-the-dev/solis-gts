package com.solis.solis_gts

import android.content.ComponentName
import android.content.Context
import android.content.Intent
import android.content.ServiceConnection
import android.media.AudioManager
import android.net.Uri
import android.os.Build
import android.os.Handler
import android.os.IBinder
import android.os.Looper
import android.os.PowerManager
import android.provider.Settings
import androidx.activity.result.ActivityResultLauncher
import androidx.health.connect.client.PermissionController
import com.solis.solis_gts.ble.GtsContactEntry
import com.solis.solis_gts.ble.GtsForegroundService
import com.solis.solis_gts.ble.GtsHealthPackets
import com.solis.solis_gts.ble.GtsSafetyFirewall
import com.solis.solis_gts.ble.GtsSettingsPackets
import com.solis.solis_gts.ble.GtsSmartPackets
import com.solis.solis_gts.ble.GtsTextCleaner
import com.solis.solis_gts.ble.GtsWatchAlarm
import com.solis.solis_gts.ble.GtsWeatherDay
import com.solis.solis_gts.health.HealthConnectBridge
import com.solis.solis_gts.smart.GtsWatchfaceScheduler
import com.solis.solis_gts.smart.NativeContactsHelper
import com.solis.solis_gts.smart.NativeLocationHelper
import com.solis.solis_gts.smart.SolisNotificationListener
import com.solis.solis_gts.smart.WatchfaceScheduleRule
import com.solis.solis_gts.studio.SubjectSegmenterBridge
import io.flutter.embedding.android.FlutterFragmentActivity
import io.flutter.embedding.engine.FlutterEngine
import io.flutter.plugin.common.EventChannel
import io.flutter.plugin.common.MethodCall
import io.flutter.plugin.common.MethodChannel
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.cancel
import kotlinx.coroutines.launch
import kotlinx.coroutines.withTimeout

class MainActivity : FlutterFragmentActivity() {
    companion object {
        private const val METHOD_CHANNEL = "com.solis.solis_gts/ble"
        private const val EVENT_CHANNEL = "com.solis.solis_gts/ble_events"
        private const val STUDIO_CHANNEL = "com.solis.solis_gts/studio"
        private const val SMART_CHANNEL = "com.solis.solis_gts/smart"
        private const val HEALTH_CHANNEL = "com.solis.solis_gts/health"
        private const val SETTINGS_CHANNEL = "com.solis.solis_gts/settings"
    }

    private val mainHandler = Handler(Looper.getMainLooper())
    private val activityScope = CoroutineScope(SupervisorJob() + Dispatchers.IO)
    private lateinit var segmenterBridge: SubjectSegmenterBridge
    private lateinit var healthConnectBridge: HealthConnectBridge
    private var pendingHcPermissionResult: MethodChannel.Result? = null

    private val healthPermissionLauncher: ActivityResultLauncher<Set<String>> =
        registerForActivityResult(PermissionController.createRequestPermissionResultContract()) { granted ->
            val callback = pendingHcPermissionResult
            pendingHcPermissionResult = null
            if (callback != null) {
                val hasAll = granted.containsAll(HealthConnectBridge.REQUIRED_PERMISSIONS)
                callback.success(
                    mapOf(
                        "ok" to true,
                        "hasPermissions" to hasAll,
                        "grantedCount" to HealthConnectBridge.REQUIRED_PERMISSIONS.count { it in granted },
                        "requiredCount" to HealthConnectBridge.REQUIRED_PERMISSIONS.size,
                    )
                )
            }
        }

    @Volatile private var bleService: GtsForegroundService? = null
    private var serviceReady = CompletableDeferred<GtsForegroundService>()
    private var isBound = false

    @Volatile private var eventSink: EventChannel.EventSink? = null

    private val serviceEventListener: (Map<String, Any?>) -> Unit = { event ->
        mainHandler.post {
            eventSink?.success(event)
        }
    }

    private val serviceConnection = object : ServiceConnection {
        override fun onServiceConnected(name: ComponentName?, service: IBinder?) {
            val local = (service as? GtsForegroundService.LocalBinder)?.service() ?: return
            bleService = local
            local.addEventListener(serviceEventListener)
            if (!serviceReady.isCompleted) {
                serviceReady.complete(local)
            }
            mainHandler.post {
                val snapshot = LinkedHashMap<String, Any?>()
                snapshot["type"] = "state"
                snapshot.putAll(local.bleManager.currentStatus())
                eventSink?.success(snapshot)
            }
        }

        override fun onServiceDisconnected(name: ComponentName?) {
            bleService?.removeEventListener(serviceEventListener)
            bleService = null
            serviceReady = CompletableDeferred()
        }
    }

    override fun configureFlutterEngine(flutterEngine: FlutterEngine) {
        super.configureFlutterEngine(flutterEngine)
        segmenterBridge = SubjectSegmenterBridge(applicationContext)
        segmenterBridge.requestSubjectModuleInstallAsync()
        healthConnectBridge = HealthConnectBridge(applicationContext)

        MethodChannel(flutterEngine.dartExecutor.binaryMessenger, METHOD_CHANNEL)
            .setMethodCallHandler { call, result -> handleBleMethodCall(call, result) }

        MethodChannel(flutterEngine.dartExecutor.binaryMessenger, STUDIO_CHANNEL)
            .setMethodCallHandler { call, result -> handleStudioMethodCall(call, result) }

        MethodChannel(flutterEngine.dartExecutor.binaryMessenger, SMART_CHANNEL)
            .setMethodCallHandler { call, result -> handleSmartMethodCall(call, result) }

        MethodChannel(flutterEngine.dartExecutor.binaryMessenger, HEALTH_CHANNEL)
            .setMethodCallHandler { call, result -> handleHealthMethodCall(call, result) }

        MethodChannel(flutterEngine.dartExecutor.binaryMessenger, SETTINGS_CHANNEL)
            .setMethodCallHandler { call, result -> handleSettingsMethodCall(call, result) }

        EventChannel(flutterEngine.dartExecutor.binaryMessenger, EVENT_CHANNEL)
            .setStreamHandler(object : EventChannel.StreamHandler {
                override fun onListen(arguments: Any?, events: EventChannel.EventSink?) {
                    eventSink = events
                    bleService?.let { svc ->
                        val snapshot = LinkedHashMap<String, Any?>()
                        snapshot["type"] = "state"
                        snapshot.putAll(svc.bleManager.currentStatus())
                        events?.success(snapshot)
                    }
                }

                override fun onCancel(arguments: Any?) {
                    eventSink = null
                }
            })
    }

    override fun onDestroy() {
        if (isBound) {
            bleService?.removeEventListener(serviceEventListener)
            try {
                unbindService(serviceConnection)
            } catch (_: Exception) {
            }
            isBound = false
        }
        activityScope.cancel()
        super.onDestroy()
    }

    private suspend fun ensureService(): GtsForegroundService {
        bleService?.let { return it }
        mainHandler.post {
            if (!isBound) {
                val intent = Intent(this, GtsForegroundService::class.java)
                isBound = bindService(intent, serviceConnection, Context.BIND_AUTO_CREATE)
            }
        }
        return withTimeout(6_000L) { serviceReady.await() }
    }

    private fun handleStudioMethodCall(call: MethodCall, result: MethodChannel.Result) {
        when (call.method) {
            "segmentPhoto" -> {
                val path = call.argument<String>("path")
                if (path.isNullOrBlank()) {
                    result.success(mapOf("ok" to false, "error" to "Image path required"))
                    return
                }
                activityScope.launch {
                    try {
                        val res = segmenterBridge.segmentPhoto(path)
                        replyOnMain(result, res)
                    } catch (e: Exception) {
                        replyOnMain(
                            result,
                            mapOf("ok" to false, "error" to (e.message ?: "Segmentation error")),
                        )
                    }
                }
            }
            else -> result.notImplemented()
        }
    }

    private fun handleSmartMethodCall(call: MethodCall, result: MethodChannel.Result) {
        when (call.method) {
            "isNotificationListenerEnabled" -> {
                result.success(SolisNotificationListener.isEnabled(applicationContext))
            }
            "openNotificationListenerSettings" -> {
                val intent = Intent(Settings.ACTION_NOTIFICATION_LISTENER_SETTINGS).apply {
                    addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
                }
                startActivity(intent)
                result.success(true)
            }
            "getSmartPrefs" -> {
                result.success(SolisNotificationListener.loadSmartPrefs(applicationContext))
            }
            "saveSmartPrefs" -> {
                @Suppress("UNCHECKED_CAST")
                val map = call.arguments as? Map<String, Any?> ?: emptyMap()
                SolisNotificationListener.saveSmartPrefs(applicationContext, map)
                result.success(true)
            }
            "sendTestNotification" -> {
                val rawText = call.argument<String>("text") ?: "SOLIS: Test bildirimi ❤️🔥 Şeker gibi çalışıyor!"
                val messageType = call.argument<Int>("messageType") ?: GtsSmartPackets.MSG_TYPE_WHATSAPP
                val prefs = SolisNotificationListener.loadSmartPrefs(applicationContext)
                val enableCleaner = (prefs["trEmojiCleaner"] as? Boolean) ?: true
                val asciiFold = (prefs["asciiFoldTurkish"] as? Boolean) ?: true
                val cleaned = GtsTextCleaner.cleanForWatch(rawText, enableCleaner, asciiFold, 116)
                activityScope.launch {
                    try {
                        val svc = ensureService()
                        val res = svc.bleManager.sendNotificationText(cleaned, messageType)
                        val out = LinkedHashMap<String, Any?>(res)
                        out["cleanedText"] = cleaned
                        replyOnMain(result, out)
                    } catch (e: Exception) {
                        replyOnMain(result, mapOf("ok" to false, "error" to (e.message ?: "Test notif error")))
                    }
                }
            }
            "syncSevenDayWeather" -> {
                val city = call.argument<String>("city") ?: "Istanbul"
                val currentTemp = call.argument<Int>("currentTemp") ?: 20
                val humidity = call.argument<Int>("humidity") ?: 50
                val uvIndex = call.argument<Int>("uvIndex") ?: 3
                @Suppress("UNCHECKED_CAST")
                val rawDays = call.argument<List<Map<String, Any>>>("days").orEmpty()
                val days = rawDays.map { d ->
                    GtsWeatherDay(
                        uteCode = (d["uteCode"] as? Number)?.toInt() ?: 1,
                        maxTemp = (d["maxTemp"] as? Number)?.toInt() ?: currentTemp,
                        minTemp = (d["minTemp"] as? Number)?.toInt() ?: currentTemp,
                    )
                }
                activityScope.launch {
                    try {
                        val svc = ensureService()
                        val res = svc.bleManager.syncSevenDayWeather(city, currentTemp, humidity, uvIndex, days)
                        replyOnMain(result, res)
                    } catch (e: Exception) {
                        replyOnMain(result, mapOf("ok" to false, "error" to (e.message ?: "Weather sync error")))
                    }
                }
            }
            "getCurrentMedia" -> {
                result.success(SolisNotificationListener.currentMediaSnapshot())
            }
            "dispatchMediaAction" -> {
                val action = call.argument<String>("action") ?: "play_pause"
                activityScope.launch {
                    val svc = ensureService()
                    svc.dispatchMediaKey(action)
                    replyOnMain(result, mapOf("ok" to true))
                }
            }
            "pushCurrentMediaToWatch" -> {
                val title = call.argument<String>("title") ?: SolisNotificationListener.currentTrackTitle
                val artist = call.argument<String>("artist") ?: SolisNotificationListener.currentTrackArtist
                val isPlaying = call.argument<Boolean>("isPlaying") ?: SolisNotificationListener.currentIsPlaying
                val combined = listOf(title, artist).filter { it.isNotBlank() }.joinToString(" - ")
                val audio = getSystemService(Context.AUDIO_SERVICE) as AudioManager
                val maxVol = audio.getStreamMaxVolume(AudioManager.STREAM_MUSIC).coerceAtLeast(1)
                val volPct = (audio.getStreamVolume(AudioManager.STREAM_MUSIC) * 100) / maxVol
                activityScope.launch {
                    try {
                        val svc = ensureService()
                        val res = svc.bleManager.pushMusicMetadata(combined, isPlaying, volPct)
                        replyOnMain(result, res)
                    } catch (e: Exception) {
                        replyOnMain(result, mapOf("ok" to false, "error" to (e.message ?: "Media push error")))
                    }
                }
            }
            "setCameraMode" -> {
                val open = call.argument<Boolean>("open") ?: false
                activityScope.launch {
                    try {
                        val svc = ensureService()
                        replyOnMain(result, svc.bleManager.setCameraMode(open))
                    } catch (e: Exception) {
                        replyOnMain(result, mapOf("ok" to false, "error" to (e.message ?: "Camera mode error")))
                    }
                }
            }
            "findWatch" -> {
                val vibrate = call.argument<Boolean>("vibrate") ?: true
                activityScope.launch {
                    try {
                        val svc = ensureService()
                        replyOnMain(result, svc.bleManager.findWatch(vibrate))
                    } catch (e: Exception) {
                        replyOnMain(result, mapOf("ok" to false, "error" to (e.message ?: "Find watch error")))
                    }
                }
            }
            "getCurrentCityLocation" -> {
                activityScope.launch {
                    try {
                        replyOnMain(result, NativeLocationHelper.resolveCurrentCity(applicationContext))
                    } catch (e: Exception) {
                        replyOnMain(result, mapOf("ok" to false, "error" to (e.message ?: "Location error")))
                    }
                }
            }
            "stopFindPhoneAlarm" -> {
                bleService?.stopFindPhoneAlarm()
                result.success(true)
            }
            "isFindPhoneRinging" -> {
                result.success(bleService?.findPhoneController?.isRinging ?: false)
            }
            "loadDeviceContacts" -> {
                activityScope.launch {
                    try {
                        val contacts = NativeContactsHelper.loadDeviceContacts(applicationContext)
                        replyOnMain(result, mapOf("ok" to true, "contacts" to contacts))
                    } catch (e: Exception) {
                        replyOnMain(result, mapOf("ok" to false, "error" to (e.message ?: "Contacts read error")))
                    }
                }
            }
            "syncContacts" -> {
                @Suppress("UNCHECKED_CAST")
                val raw = call.argument<List<Map<String, Any>>>("contacts").orEmpty()
                val entries = raw.map {
                    GtsContactEntry(
                        name = it["name"]?.toString().orEmpty(),
                        phone = it["phone"]?.toString().orEmpty(),
                    )
                }
                activityScope.launch {
                    try {
                        val svc = ensureService()
                        replyOnMain(result, svc.bleManager.syncContacts(entries))
                    } catch (e: Exception) {
                        replyOnMain(result, mapOf("ok" to false, "error" to (e.message ?: "Sync contacts error")))
                    }
                }
            }
            "syncSosContacts" -> {
                @Suppress("UNCHECKED_CAST")
                val raw = call.argument<List<Map<String, Any>>>("contacts").orEmpty()
                val entries = raw.map {
                    GtsContactEntry(
                        name = it["name"]?.toString().orEmpty(),
                        phone = it["phone"]?.toString().orEmpty(),
                    )
                }
                activityScope.launch {
                    try {
                        val svc = ensureService()
                        replyOnMain(result, svc.bleManager.syncSosContacts(entries))
                    } catch (e: Exception) {
                        replyOnMain(result, mapOf("ok" to false, "error" to (e.message ?: "Sync SOS error")))
                    }
                }
            }
            "syncQuickSmsReplies" -> {
                val templates = call.argument<List<String>>("templates").orEmpty()
                activityScope.launch {
                    try {
                        val svc = ensureService()
                        val res = svc.bleManager.syncQuickSmsReplies(templates)
                        if (res["ok"] == true) {
                            svc.bleManager.sendHealthControlPacket(
                                GtsSmartPackets.buildEndCallReplySmsStatus52(templates.isNotEmpty()),
                                "Quick SMS Enable (0x52)",
                            )
                        }
                        replyOnMain(result, res)
                    } catch (e: Exception) {
                        replyOnMain(result, mapOf("ok" to false, "error" to (e.message ?: "Sync quick SMS error")))
                    }
                }
            }
            "setEndCallReplySmsStatus" -> {
                val enabled = call.argument<Boolean>("enabled") ?: true
                sendHealthPacket(
                    GtsSmartPackets.buildEndCallReplySmsStatus52(enabled),
                    "End-Call Quick SMS (0x52)",
                    result,
                )
            }
            "getInstalledApps" -> {
                activityScope.launch {
                    try {
                        val apps = SolisNotificationListener.listInstalledLauncherApps(applicationContext)
                        replyOnMain(result, mapOf("ok" to true, "apps" to apps))
                    } catch (e: Exception) {
                        replyOnMain(result, mapOf("ok" to false, "error" to (e.message ?: "Apps query failed")))
                    }
                }
            }
            "syncMusicVolume" -> {
                val vol = (call.argument<Number>("volumePercent"))?.toInt()
                val audio = getSystemService(Context.AUDIO_SERVICE) as? AudioManager
                val computedPct = vol ?: if (audio != null) {
                    val maxV = audio.getStreamMaxVolume(AudioManager.STREAM_MUSIC).coerceAtLeast(1)
                    val curV = audio.getStreamVolume(AudioManager.STREAM_MUSIC).coerceIn(0, maxV)
                    ((curV * 100.0) / maxV).toInt().coerceIn(0, 100)
                } else 50
                activityScope.launch {
                    try {
                        val svc = ensureService()
                        replyOnMain(result, svc.bleManager.pushMusicVolume(computedPct, 100))
                    } catch (e: Exception) {
                        replyOnMain(result, mapOf("ok" to false, "error" to (e.message ?: "Volume sync failed")))
                    }
                }
            }
            "savePhotoToGallery" -> {
                val path = call.argument<String>("path").orEmpty()
                activityScope.launch {
                    replyOnMain(result, SolisNotificationListener.savePhotoToGallery(applicationContext, path))
                }
            }
            else -> result.notImplemented()
        }
    }

    private fun handleBleMethodCall(call: MethodCall, result: MethodChannel.Result) {
        when (call.method) {
            "getDeviceSystemInfo" -> {
                val pm = getSystemService(Context.POWER_SERVICE) as PowerManager
                val ignoring = pm.isIgnoringBatteryOptimizations(packageName)
                result.success(
                    mapOf(
                        "manufacturer" to Build.MANUFACTURER,
                        "model" to Build.MODEL,
                        "sdkInt" to Build.VERSION.SDK_INT,
                        "ignoringBatteryOptimizations" to ignoring,
                        "firewall" to GtsSafetyFirewall.statusSnapshot(),
                    )
                )
            }
            "requestBatteryOptimizationExemption" -> {
                try {
                    val intent = Intent(Settings.ACTION_REQUEST_IGNORE_BATTERY_OPTIMIZATIONS).apply {
                        data = Uri.parse("package:$packageName")
                    }
                    startActivity(intent)
                    result.success(true)
                } catch (_: Exception) {
                    val fallback = Intent(Settings.ACTION_IGNORE_BATTERY_OPTIMIZATION_SETTINGS)
                    startActivity(fallback)
                    result.success(true)
                }
            }
            "getStatus" -> {
                val svc = bleService
                if (svc != null) {
                    result.success(svc.bleManager.currentStatus())
                } else {
                    result.success(
                        mapOf(
                            "state" to "disconnected",
                            "mtu" to 23,
                            "maxCommLen" to 244,
                            "isUploading" to false,
                            "isScanning" to false,
                            "firewall" to GtsSafetyFirewall.statusSnapshot(),
                        )
                    )
                }
            }
            "startScan" -> {
                val timeoutMs = (call.argument<Int>("timeoutMs") ?: 12_000).toLong()
                activityScope.launch {
                    try {
                        val svc = ensureService()
                        val res = svc.bleManager.startScan(timeoutMs)
                        replyOnMain(result, res)
                    } catch (e: Exception) {
                        replyOnMain(result, mapOf("ok" to false, "error" to (e.message ?: "Scan error")))
                    }
                }
            }
            "stopScan" -> {
                bleService?.bleManager?.stopScan()
                result.success(mapOf("ok" to true))
            }
            "connect" -> {
                val mac = call.argument<String>("mac")
                if (mac.isNullOrBlank()) {
                    result.success(mapOf("ok" to false, "error" to "MAC address required"))
                    return
                }
                activityScope.launch {
                    try {
                        val svc = ensureService()
                        svc.markConnectingTarget(mac)
                        val res = svc.bleManager.connect(mac)
                        replyOnMain(result, res)
                    } catch (e: Exception) {
                        replyOnMain(result, mapOf("ok" to false, "error" to (e.message ?: "Connect error")))
                    }
                }
            }
            "disconnect" -> {
                activityScope.launch {
                    try {
                        val svc = bleService
                        svc?.markManualDisconnect()
                        val res = svc?.bleManager?.disconnect() ?: mapOf("ok" to true)
                        replyOnMain(result, res)
                    } catch (e: Exception) {
                        replyOnMain(result, mapOf("ok" to false, "error" to (e.message ?: "Disconnect error")))
                    }
                }
            }
            "probeWatch" -> {
                val deep = call.argument<Boolean>("deep") ?: false
                activityScope.launch {
                    try {
                        val svc = ensureService()
                        val res = svc.bleManager.probeWatch(deep)
                        replyOnMain(result, res)
                    } catch (e: Exception) {
                        replyOnMain(result, mapOf("ok" to false, "error" to (e.message ?: "Probe error")))
                    }
                }
            }
            "syncTime" -> {
                activityScope.launch {
                    try {
                        val svc = ensureService()
                        val res = svc.bleManager.syncTime()
                        replyOnMain(result, res)
                    } catch (e: Exception) {
                        replyOnMain(result, mapOf("ok" to false, "error" to (e.message ?: "Time sync error")))
                    }
                }
            }
            "uploadWatchface" -> {
                val bytes = call.argument<ByteArray>("bytes")
                if (bytes == null || bytes.isEmpty()) {
                    result.success(mapOf("ok" to false, "error" to "Watchface bytes required"))
                    return
                }
                activityScope.launch {
                    try {
                        val svc = ensureService()
                        val res = svc.bleManager.uploadWatchface(bytes)
                        replyOnMain(result, res)
                    } catch (e: Exception) {
                        replyOnMain(result, mapOf("ok" to false, "error" to (e.message ?: "Upload error")))
                    }
                }
            }
            "cancelUpload" -> {
                bleService?.bleManager?.cancelUpload()
                result.success(mapOf("ok" to true))
            }
            "runLabDiagnostic" -> {
                val kind = call.argument<String>("kind").orEmpty()
                activityScope.launch {
                    try {
                        val svc = ensureService()
                        replyOnMain(result, svc.bleManager.runLabDiagnostic(kind))
                    } catch (e: Exception) {
                        replyOnMain(result, mapOf("ok" to false, "error" to (e.message ?: "Diagnostic failed")))
                    }
                }
            }
            else -> result.notImplemented()
        }
    }

    private fun handleHealthMethodCall(call: MethodCall, result: MethodChannel.Result) {
        when (call.method) {
            "syncAllHealth" -> {
                val heightCm = (call.argument<Number>("heightCm"))?.toInt() ?: 172
                val weightKg = (call.argument<Number>("weightKg"))?.toDouble() ?: 70.0
                val sinceTimestamp = call.argument<String>("sinceTimestamp")
                activityScope.launch {
                    try {
                        val svc = ensureService()
                        val res = svc.bleManager.syncAllHealthData(heightCm, weightKg, sinceTimestamp)
                        replyOnMain(result, res)
                    } catch (e: Exception) {
                        replyOnMain(result, mapOf("ok" to false, "error" to (e.message ?: "Health sync error")))
                    }
                }
            }
            "startLiveHr" -> sendHealthPacket(GtsHealthPackets.buildLiveHeartRateCommand(true), "Live HR Start", result)
            "stopLiveHr" -> sendHealthPacket(GtsHealthPackets.buildLiveHeartRateCommand(false), "Live HR Stop", result)
            "set24hHrAuto" -> {
                val enabled = call.argument<Boolean>("enabled") ?: true
                sendHealthPacket(GtsHealthPackets.buildSet24hHeartRateEnabled(enabled), "24h HR Toggle", result)
            }
            "setHrAlerts" -> {
                val enabled = call.argument<Boolean>("enabled") ?: true
                val minBpm = (call.argument<Number>("minBpm"))?.toInt() ?: 50
                val maxBpm = (call.argument<Number>("maxBpm"))?.toInt() ?: 160
                val stepGoal = (call.argument<Number>("stepGoal"))?.toInt()
                val tempCelsius = call.argument<Boolean>("tempCelsius") ?: true
                sendHealthPacket(
                    GtsHealthPackets.buildHeartRateAlertsA9(enabled, minBpm, maxBpm, stepGoal, tempCelsius),
                    "HR Alerts A9",
                    result,
                )
            }
            "startLiveSpo2" -> sendHealthPacket(GtsHealthPackets.buildLiveSpo2Command(true), "Live SpO2 Start", result)
            "stopLiveSpo2" -> sendHealthPacket(GtsHealthPackets.buildLiveSpo2Command(false), "Live SpO2 Stop", result)
            "setAutoSpo2" -> {
                val enabled = call.argument<Boolean>("enabled") ?: true
                val intervalMin = (call.argument<Number>("intervalMinutes"))?.toInt() ?: 30
                sendHealthPacket(GtsHealthPackets.buildAutoSpo2Command(enabled, intervalMin), "Auto SpO2", result)
            }
            "setSpo2TimePeriod" -> {
                sendHealthPacket(
                    GtsHealthPackets.buildSpo2TimePeriod(
                        enabled = call.argument<Boolean>("enabled") ?: true,
                        startHour = (call.argument<Number>("startHour"))?.toInt() ?: 0,
                        startMinute = (call.argument<Number>("startMinute"))?.toInt() ?: 0,
                        endHour = (call.argument<Number>("endHour"))?.toInt() ?: 23,
                        endMinute = (call.argument<Number>("endMinute"))?.toInt() ?: 59,
                    ),
                    "SpO2 Period (34 04)",
                    result,
                )
            }
            "startLiveStress" -> sendHealthPacket(GtsHealthPackets.buildLiveStressCommand(true), "Live Stress Start", result)
            "stopLiveStress" -> sendHealthPacket(GtsHealthPackets.buildLiveStressCommand(false), "Live Stress Stop", result)
            "setAutoStress" -> {
                val enabled = call.argument<Boolean>("enabled") ?: true
                val intervalMin = (call.argument<Number>("intervalMinutes"))?.toInt() ?: 30
                sendHealthPacket(GtsHealthPackets.buildAutoStressCommand(enabled, intervalMin), "Auto Stress", result)
            }
            "setStressTimePeriod" -> {
                sendHealthPacket(
                    GtsHealthPackets.buildStressTimePeriod(
                        enabled = call.argument<Boolean>("enabled") ?: true,
                        startHour = (call.argument<Number>("startHour"))?.toInt() ?: 8,
                        startMinute = (call.argument<Number>("startMinute"))?.toInt() ?: 0,
                        endHour = (call.argument<Number>("endHour"))?.toInt() ?: 22,
                        endMinute = (call.argument<Number>("endMinute"))?.toInt() ?: 0,
                    ),
                    "Stress Period (44 04)",
                    result,
                )
            }
            "startLiveBp" -> sendHealthPacket(GtsHealthPackets.buildLiveBpCommand(true), "Live BP Start (C7 11)", result)
            "stopLiveBp" -> sendHealthPacket(GtsHealthPackets.buildLiveBpCommand(false), "Live BP Stop (C7 00)", result)
            "startLiveBreathe" -> sendHealthPacket(GtsHealthPackets.buildLiveBreatheCommand(true), "Live Breathe Start (3B 11)", result)
            "stopLiveBreathe" -> sendHealthPacket(GtsHealthPackets.buildLiveBreatheCommand(false), "Live Breathe Stop (3B 00)", result)
            "setAutoBreathe" -> {
                val enabled = call.argument<Boolean>("enabled") ?: false
                val intervalMin = (call.argument<Number>("intervalMinutes"))?.toInt() ?: 30
                sendHealthPacket(GtsHealthPackets.buildAutoBreatheCommand(enabled, intervalMin), "Auto Breathe (3B 03)", result)
            }
            "startWatchWorkout" -> {
                val sportId = (call.argument<Number>("sportId"))?.toInt() ?: 1
                sendHealthPacket(GtsHealthPackets.buildWorkoutControl(true, sportId), "Start Workout #$sportId", result)
            }
            "stopWatchWorkout" -> {
                val sportId = (call.argument<Number>("sportId"))?.toInt() ?: 1
                sendHealthPacket(GtsHealthPackets.buildWorkoutControl(false, sportId), "Stop Workout #$sportId", result)
            }
            "pauseResumeWorkout" -> {
                val pause = call.argument<Boolean>("pause") ?: true
                val sportId = (call.argument<Number>("sportId"))?.toInt() ?: 1
                val durationSec = (call.argument<Number>("durationSec"))?.toInt() ?: 0
                sendHealthPacket(
                    GtsHealthPackets.buildWorkoutPauseResume(pause, sportId, durationSec),
                    if (pause) "Pause Workout (FD 22)" else "Resume Workout (FD 33)",
                    result,
                )
            }
            "pushWorkoutGps" -> {
                val sportId = (call.argument<Number>("sportId"))?.toInt() ?: 1
                val durationSec = (call.argument<Number>("durationSec"))?.toInt() ?: 0
                val distanceMeters = (call.argument<Number>("distanceMeters"))?.toDouble() ?: 0.0
                val calories = (call.argument<Number>("calories"))?.toInt() ?: 0
                val paceSec = (call.argument<Number>("paceSec"))?.toInt() ?: 0
                sendHealthPacket(
                    GtsHealthPackets.buildWorkoutGpsLiveData(sportId, durationSec, distanceMeters, calories, paceSec),
                    "Workout GPS (FD 44)",
                    result,
                )
            }
            "querySupportedSports" -> {
                activityScope.launch {
                    try {
                        val svc = ensureService()
                        replyOnMain(result, svc.bleManager.querySupportedSports())
                    } catch (e: Exception) {
                        replyOnMain(result, mapOf("ok" to false, "error" to (e.message ?: "Supported sports query failed")))
                    }
                }
            }
            "queryCurrentSport" -> {
                activityScope.launch {
                    try {
                        val svc = ensureService()
                        replyOnMain(result, svc.bleManager.queryCurrentSport())
                    } catch (e: Exception) {
                        replyOnMain(result, mapOf("ok" to false, "error" to (e.message ?: "Current sport query failed")))
                    }
                }
            }
            "queryDisplaySports" -> {
                activityScope.launch {
                    try {
                        val svc = ensureService()
                        replyOnMain(result, svc.bleManager.queryDisplaySports())
                    } catch (e: Exception) {
                        replyOnMain(result, mapOf("ok" to false, "error" to (e.message ?: "Display sports query failed")))
                    }
                }
            }
            "setDisplaySports" -> {
                val ids = (call.argument<List<*>>("sportIds") ?: emptyList<Any>())
                    .mapNotNull { (it as? Number)?.toInt() }
                activityScope.launch {
                    try {
                        val svc = ensureService()
                        replyOnMain(result, svc.bleManager.setDisplaySports(ids))
                    } catch (e: Exception) {
                        replyOnMain(result, mapOf("ok" to false, "error" to (e.message ?: "Display sports update failed")))
                    }
                }
            }
            "deleteWatchStressHistory" -> {
                activityScope.launch {
                    try {
                        val svc = ensureService()
                        replyOnMain(result, svc.bleManager.deleteWatchStressHistory())
                    } catch (e: Exception) {
                        replyOnMain(result, mapOf("ok" to false, "error" to (e.message ?: "Stress history delete failed")))
                    }
                }
            }
            "startGpsWorkout" -> {
                val sportId = (call.argument<Number>("sportId"))?.toInt() ?: 1
                val weightKg = (call.argument<Number>("weightKg"))?.toDouble() ?: 70.0
                val syncToWatch = call.argument<Boolean>("syncToWatch") ?: true
                activityScope.launch {
                    try {
                        val svc = ensureService()
                        replyOnMain(result, svc.startGpsWorkout(sportId, weightKg, syncToWatch))
                    } catch (e: Exception) {
                        replyOnMain(result, mapOf("ok" to false, "error" to (e.message ?: "GPS workout start failed")))
                    }
                }
            }
            "pauseGpsWorkout" -> {
                val syncToWatch = call.argument<Boolean>("syncToWatch") ?: true
                activityScope.launch {
                    try {
                        val svc = ensureService()
                        replyOnMain(result, svc.pauseGpsWorkout(syncToWatch))
                    } catch (e: Exception) {
                        replyOnMain(result, mapOf("ok" to false, "error" to (e.message ?: "GPS workout pause failed")))
                    }
                }
            }
            "resumeGpsWorkout" -> {
                val syncToWatch = call.argument<Boolean>("syncToWatch") ?: true
                activityScope.launch {
                    try {
                        val svc = ensureService()
                        replyOnMain(result, svc.resumeGpsWorkout(syncToWatch))
                    } catch (e: Exception) {
                        replyOnMain(result, mapOf("ok" to false, "error" to (e.message ?: "GPS workout resume failed")))
                    }
                }
            }
            "stopGpsWorkout" -> {
                val syncToWatch = call.argument<Boolean>("syncToWatch") ?: true
                activityScope.launch {
                    try {
                        val svc = ensureService()
                        replyOnMain(result, svc.stopGpsWorkout(syncToWatch))
                    } catch (e: Exception) {
                        replyOnMain(result, mapOf("ok" to false, "error" to (e.message ?: "GPS workout stop failed")))
                    }
                }
            }
            "getGpsWorkoutState" -> {
                val svc = bleService
                if (svc != null) {
                    result.success(svc.gpsTracker.snapshot(includePoints = true))
                } else {
                    result.success(mapOf("isActive" to false, "isPaused" to false, "points" to emptyList<Any>()))
                }
            }
            "healthConnectStatus" -> {
                activityScope.launch {
                    try {
                        replyOnMain(result, healthConnectBridge.getStatus())
                    } catch (e: Exception) {
                        replyOnMain(result, mapOf("availability" to "unavailable", "hasPermissions" to false, "error" to e.message))
                    }
                }
            }
            "requestHealthConnectPermissions" -> {
                if (pendingHcPermissionResult != null) {
                    result.success(mapOf("ok" to false, "error" to "Permission request already active"))
                    return
                }
                pendingHcPermissionResult = result
                mainHandler.post {
                    try {
                        healthPermissionLauncher.launch(HealthConnectBridge.REQUIRED_PERMISSIONS)
                    } catch (e: Exception) {
                        val cb = pendingHcPermissionResult
                        pendingHcPermissionResult = null
                        cb?.success(mapOf("ok" to false, "error" to (e.message ?: "Cannot open Health Connect")))
                    }
                }
            }
            "pushHealthConnect" -> {
                @Suppress("UNCHECKED_CAST")
                val steps = call.argument<List<Map<String, Any?>>>("stepsHourly") ?: emptyList()
                @Suppress("UNCHECKED_CAST")
                val hr = call.argument<List<Map<String, Any?>>>("hrSamples") ?: emptyList()
                @Suppress("UNCHECKED_CAST")
                val sleep = call.argument<List<Map<String, Any?>>>("sleepNights") ?: emptyList()
                @Suppress("UNCHECKED_CAST")
                val spo2 = call.argument<List<Map<String, Any?>>>("spo2Samples") ?: emptyList()
                @Suppress("UNCHECKED_CAST")
                val workouts = call.argument<List<Map<String, Any?>>>("workouts") ?: emptyList()
                activityScope.launch {
                    try {
                        val res = healthConnectBridge.pushSyncedHealthData(steps, hr, sleep, spo2, workouts)
                        replyOnMain(result, res)
                    } catch (e: Exception) {
                        replyOnMain(result, mapOf("ok" to false, "error" to (e.message ?: "Health Connect push failed")))
                    }
                }
            }
            else -> result.notImplemented()
        }
    }

    private fun sendHealthPacket(payload: ByteArray, label: String, result: MethodChannel.Result) {
        activityScope.launch {
            try {
                val svc = ensureService()
                val res = svc.bleManager.sendHealthControlPacket(payload, label)
                replyOnMain(result, res)
            } catch (e: Exception) {
                replyOnMain(result, mapOf("ok" to false, "error" to (e.message ?: "$label failed")))
            }
        }
    }

    private fun handleSettingsMethodCall(call: MethodCall, result: MethodChannel.Result) {
        when (call.method) {
            "syncLabelAlarms" -> {
                @Suppress("UNCHECKED_CAST")
                val rawList = call.argument<List<Map<String, Any?>>>("alarms") ?: emptyList()
                val alarms = rawList.mapIndexed { idx, m ->
                    GtsWatchAlarm(
                        id = (m["id"] as? Number)?.toInt() ?: (idx + 1),
                        enabled = m["enabled"] == true,
                        hour = (m["hour"] as? Number)?.toInt() ?: 7,
                        minute = (m["minute"] as? Number)?.toInt() ?: 0,
                        daysMask = (m["daysMask"] as? Number)?.toInt() ?: 0x7F,
                        label = (m["label"] as? String) ?: "",
                    )
                }
                activityScope.launch {
                    try {
                        val svc = ensureService()
                        replyOnMain(result, svc.bleManager.syncLabelAlarms(alarms))
                    } catch (e: Exception) {
                        replyOnMain(result, mapOf("ok" to false, "error" to (e.message ?: "Alarm sync failed")))
                    }
                }
            }
            "setDnd" -> {
                val pkt = GtsSettingsPackets.buildDndPacket(
                    enabled = call.argument<Boolean>("enabled") ?: false,
                    muteMessages = call.argument<Boolean>("muteMessages") ?: true,
                    muteVibration = call.argument<Boolean>("muteVibration") ?: true,
                    fromHour = (call.argument<Number>("fromHour"))?.toInt() ?: 22,
                    fromMinute = (call.argument<Number>("fromMinute"))?.toInt() ?: 0,
                    toHour = (call.argument<Number>("toHour"))?.toInt() ?: 7,
                    toMinute = (call.argument<Number>("toMinute"))?.toInt() ?: 0,
                )
                sendHealthPacket(pkt, "DND (0xD7)", result)
            }
            "setSedentary" -> {
                val pkt = GtsSettingsPackets.buildSedentaryPacket(
                    enabled = call.argument<Boolean>("enabled") ?: false,
                    intervalMinutes = (call.argument<Number>("intervalMinutes"))?.toInt() ?: 60,
                    fromHour = (call.argument<Number>("fromHour"))?.toInt() ?: 9,
                    fromMinute = (call.argument<Number>("fromMinute"))?.toInt() ?: 0,
                    toHour = (call.argument<Number>("toHour"))?.toInt() ?: 18,
                    toMinute = (call.argument<Number>("toMinute"))?.toInt() ?: 0,
                    noDisturbNoon = call.argument<Boolean>("noDisturbNoon") ?: true,
                )
                sendHealthPacket(pkt, "Sedentary (0xD3)", result)
            }
            "setDrinkWater" -> {
                val pkt = GtsSettingsPackets.buildDrinkWaterPacket(
                    enabled = call.argument<Boolean>("enabled") ?: false,
                    intervalMinutes = (call.argument<Number>("intervalMinutes"))?.toInt() ?: 90,
                    fromHour = (call.argument<Number>("fromHour"))?.toInt() ?: 8,
                    fromMinute = (call.argument<Number>("fromMinute"))?.toInt() ?: 0,
                    toHour = (call.argument<Number>("toHour"))?.toInt() ?: 21,
                    toMinute = (call.argument<Number>("toMinute"))?.toInt() ?: 0,
                    noDisturbNoon = call.argument<Boolean>("noDisturbNoon") ?: false,
                )
                sendHealthPacket(pkt, "Drink Water (0xD4)", result)
            }
            "setDeviceParams" -> {
                val pkt = GtsSettingsPackets.buildDeviceParamsA9(
                    screenTimeoutSec = (call.argument<Number>("screenTimeoutSec"))?.toInt(),
                    raiseToWake = call.argument<Boolean>("raiseToWake"),
                    antiLost = call.argument<Boolean>("antiLost"),
                    tempCelsius = call.argument<Boolean>("tempCelsius"),
                    heightCm = (call.argument<Number>("heightCm"))?.toInt(),
                    weightKg = (call.argument<Number>("weightKg"))?.toInt(),
                    age = (call.argument<Number>("age"))?.toInt(),
                    isMale = call.argument<Boolean>("isMale"),
                )
                sendHealthPacket(pkt, "Device Params (0xA9)", result)
            }
            "setTodayTargets" -> {
                val steps = (call.argument<Number>("steps"))?.toInt() ?: 8000
                val kcal = (call.argument<Number>("caloriesKcal"))?.toInt() ?: 350
                val distMeters = (call.argument<Number>("distanceMeters"))?.toInt() ?: 5000
                activityScope.launch {
                    try {
                        val svc = ensureService()
                        val r1 = svc.bleManager.sendHealthControlPacket(GtsSettingsPackets.buildTodayTarget3F(4, steps, true), "Step Goal 3F 04")
                        val r2 = svc.bleManager.sendHealthControlPacket(GtsSettingsPackets.buildTodayTarget3F(3, kcal, true), "Calorie Goal 3F 03")
                        val r3 = svc.bleManager.sendHealthControlPacket(GtsSettingsPackets.buildTodayTarget3F(5, distMeters, true), "Distance Goal 3F 05")
                        val ok = (r1["ok"] == true) && (r2["ok"] == true) && (r3["ok"] == true)
                        replyOnMain(result, mapOf("ok" to ok, "error" to if (!ok) "Target sync failed" else null))
                    } catch (e: Exception) {
                        replyOnMain(result, mapOf("ok" to false, "error" to (e.message ?: "Targets failed")))
                    }
                }
            }
            "setMenstrualCycle" -> {
                val pkt = GtsSettingsPackets.buildMenstrualCycle29(
                    enabled = call.argument<Boolean>("enabled") ?: false,
                    startDateYYYYMMDD = call.argument<String>("startDate") ?: "20261201",
                    periodDays = (call.argument<Number>("periodDays"))?.toInt() ?: 5,
                    cycleDays = (call.argument<Number>("cycleDays"))?.toInt() ?: 28,
                )
                sendHealthPacket(pkt, "Menstrual Cycle (0x29)", result)
            }
            "queryBt3State" -> {
                activityScope.launch {
                    try {
                        val svc = ensureService()
                        replyOnMain(result, svc.bleManager.queryBt3State())
                    } catch (e: Exception) {
                        replyOnMain(result, mapOf("ok" to false, "error" to (e.message ?: "BT 3.0 query failed")))
                    }
                }
            }
            "setBt3Enabled" -> {
                val enabled = call.argument<Boolean>("enabled") ?: true
                activityScope.launch {
                    try {
                        val svc = ensureService()
                        replyOnMain(result, svc.bleManager.setBt3Enabled(enabled))
                    } catch (e: Exception) {
                        replyOnMain(result, mapOf("ok" to false, "error" to (e.message ?: "BT 3.0 toggle failed")))
                    }
                }
            }
            "setAutoReconnect" -> {
                val enabled = call.argument<Boolean>("enabled") ?: true
                activityScope.launch {
                    try {
                        val svc = ensureService()
                        svc.setAutoReconnect(enabled)
                        replyOnMain(result, mapOf("ok" to true, "enabled" to enabled))
                    } catch (e: Exception) {
                        replyOnMain(result, mapOf("ok" to false, "error" to (e.message ?: "Auto reconnect toggle failed")))
                    }
                }
            }
            "setUnitAndClock" -> {
                val pkt = GtsSettingsPackets.buildUnitAndClockFormatA0(
                    metric = call.argument<Boolean>("metric") ?: true,
                    is24Hour = call.argument<Boolean>("is24Hour") ?: true,
                )
                sendHealthPacket(pkt, "Unit & Clock (0xA0)", result)
            }
            "setWatchLanguage" -> {
                val langId = (call.argument<Number>("langId"))?.toInt() ?: 16
                sendHealthPacket(GtsSettingsPackets.buildWatchLanguageAF(langId), "Watch Language (0xAF)", result)
            }
            "setWristHand" -> {
                val isLeft = call.argument<Boolean>("isLeftHand") ?: true
                sendHealthPacket(GtsSettingsPackets.buildWristHandDE(isLeft), "Wrist Hand (0xDE)", result)
            }
            "setActiveWatchFace" -> {
                val slotIndex = (call.argument<Number>("slotIndex"))?.toInt() ?: 1
                activityScope.launch {
                    try {
                        val svc = ensureService()
                        replyOnMain(result, svc.bleManager.setActiveWatchFace(slotIndex))
                    } catch (e: Exception) {
                        replyOnMain(result, mapOf("ok" to false, "error" to (e.message ?: "Switch watchface failed")))
                    }
                }
            }
            "getWatchfaceSchedule" -> {
                val cfg = GtsWatchfaceScheduler.load(applicationContext)
                result.success(
                    mapOf(
                        "ok" to true,
                        "enabled" to cfg.enabled,
                        "rules" to cfg.rules.map { it.toMap() },
                    )
                )
            }
            "saveWatchfaceSchedule" -> {
                val enabled = call.argument<Boolean>("enabled") ?: false
                @Suppress("UNCHECKED_CAST")
                val rawRules = call.argument<List<Map<String, Any?>>>("rules") ?: emptyList()
                val rules = rawRules.map { WatchfaceScheduleRule.fromMap(it) }
                GtsWatchfaceScheduler.save(applicationContext, enabled, rules)
                bleService?.resetWatchfaceScheduleDedupe()
                activityScope.launch {
                    try {
                        if (enabled) {
                            val svc = ensureService()
                            svc.evaluateWatchfaceScheduleNow(forceApply = false)
                        }
                        replyOnMain(result, mapOf("ok" to true, "enabled" to enabled, "count" to rules.size))
                    } catch (e: Exception) {
                        replyOnMain(result, mapOf("ok" to true, "enabled" to enabled, "count" to rules.size))
                    }
                }
            }
            "applyWatchfaceScheduleNow" -> {
                activityScope.launch {
                    try {
                        val svc = ensureService()
                        replyOnMain(result, svc.evaluateWatchfaceScheduleNow(forceApply = true))
                    } catch (e: Exception) {
                        replyOnMain(result, mapOf("ok" to false, "error" to (e.message ?: "Schedule apply failed")))
                    }
                }
            }
            else -> result.notImplemented()
        }
    }

    private fun replyOnMain(result: MethodChannel.Result, payload: Any?) {
        mainHandler.post { result.success(payload) }
    }
}
