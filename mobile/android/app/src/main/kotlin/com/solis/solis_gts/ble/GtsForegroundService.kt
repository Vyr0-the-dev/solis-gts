package com.solis.solis_gts.ble

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.Service
import android.content.Context
import android.content.Intent
import android.content.pm.ServiceInfo
import android.media.AudioManager
import android.os.Binder
import android.os.Build
import android.os.IBinder
import android.os.SystemClock
import android.util.Log
import android.view.KeyEvent
import androidx.core.app.NotificationCompat
import com.solis.solis_gts.MainActivity
import com.solis.solis_gts.R
import com.solis.solis_gts.smart.FindPhoneAlarmController
import com.solis.solis_gts.smart.GtsWatchfaceScheduler
import com.solis.solis_gts.smart.SolisCallBridge
import com.solis.solis_gts.smart.SolisGpsTracker
import java.util.Calendar
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.cancel
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import java.util.concurrent.CopyOnWriteArrayList

/**
 * Bound background BLE service hosting [GtsBleManager], notification/media relays,
 * and Find Phone alarm.
 *
 * By design, stays completely silent with ZERO persistent top status-bar notification
 * during normal use. Promotes temporarily to a minimal foreground notification ONLY while
 * actively uploading a watchface binary or ringing Find Phone, then immediately removes it.
 */
class GtsForegroundService : Service() {
    companion object {
        private const val TAG = "SolisBleService"
        private const val LEGACY_CHANNEL_ID = "solis_watch_link"
        private const val CHANNEL_ID = "solis_watch_link_quiet"
        private const val NOTIFICATION_ID = 4201
        private const val ACTION_STOP = "com.solis.solis_gts.ACTION_STOP_SERVICE"
        private const val ACTION_SILENCE_FIND_PHONE = "com.solis.solis_gts.ACTION_SILENCE_FIND_PHONE"

        @Volatile
        var activeInstance: GtsForegroundService? = null
            private set
    }

    inner class LocalBinder : Binder() {
        fun service(): GtsForegroundService = this@GtsForegroundService
    }

    private val binder = LocalBinder()
    private val serviceScope = CoroutineScope(SupervisorJob() + Dispatchers.IO)
    private val listeners = CopyOnWriteArrayList<(Map<String, Any?>) -> Unit>()
    @Volatile private var isForegroundActive: Boolean = false
    @Volatile var autoReconnectEnabled: Boolean = true
    @Volatile var userRequestedDisconnect: Boolean = false
    @Volatile var lastConnectedMac: String? = null
    private var reconnectJob: Job? = null
    private var gpsTickJob: Job? = null
    private var watchfaceScheduleJob: Job? = null
    @Volatile private var lastAppliedScheduleKey: String? = null

    lateinit var bleManager: GtsBleManager
        private set

    lateinit var findPhoneController: FindPhoneAlarmController
        private set

    lateinit var callBridge: SolisCallBridge
        private set

    lateinit var gpsTracker: SolisGpsTracker
        private set

    override fun onCreate() {
        super.onCreate()
        activeInstance = this
        setupQuietNotificationChannel()
        val smartPrefs = getSharedPreferences("solis_smart_prefs", Context.MODE_PRIVATE)
        autoReconnectEnabled = smartPrefs.getBoolean("auto_reconnect_enabled", true)
        findPhoneController = FindPhoneAlarmController(applicationContext)
        bleManager = GtsBleManager(
            context = applicationContext,
            onEvent = { event ->
                handleForegroundLifecycleForEvent(event)
                handleAutoReconnectForEvent(event)
                if (event["type"] == "live_hr" && ::gpsTracker.isInitialized && gpsTracker.isActive) {
                    val bpm = (event["bpm"] as? Number)?.toInt() ?: 0
                    if (bpm > 0) gpsTracker.recordLiveHeartRate(bpm)
                }
                broadcastEvent(event)
            },
            onNotificationTextChanged = { text ->
                if (isForegroundActive) {
                    updateNotification(text)
                }
            },
            onWatchAction = { action, payload -> handleWatchAction(action, payload) },
        )
        gpsTracker = SolisGpsTracker(
            context = applicationContext,
            onTick = { tick -> broadcastEvent(tick) },
        )
        callBridge = SolisCallBridge(
            context = applicationContext,
            onIncomingCall = { phone, displayName ->
                serviceScope.launch {
                    bleManager.pushIncomingCall(phone, displayName)
                    broadcastEvent(mapOf("type" to "incoming_call", "phone" to phone, "name" to displayName))
                }
            },
            onCallEnded = {
                serviceScope.launch {
                    bleManager.pushCallEnded()
                    broadcastEvent(mapOf("type" to "call_ended"))
                }
            },
        )
        callBridge.start()
        startWatchfaceScheduleLoop()
    }

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        when (intent?.action) {
            ACTION_STOP -> {
                demoteFromForeground()
                stopSelf()
                return START_NOT_STICKY
            }
            ACTION_SILENCE_FIND_PHONE -> {
                stopFindPhoneAlarm()
            }
        }
        return START_NOT_STICKY
    }

    override fun onDestroy() {
        reconnectJob?.cancel()
        gpsTickJob?.cancel()
        watchfaceScheduleJob?.cancel()
        if (::gpsTracker.isInitialized && gpsTracker.isActive) gpsTracker.stop()
        if (::callBridge.isInitialized) callBridge.stop()
        findPhoneController.stopRinging {}
        demoteFromForeground()
        activeInstance = null
        serviceScope.cancel()
        super.onDestroy()
    }

    fun setAutoReconnect(enabled: Boolean) {
        autoReconnectEnabled = enabled
        getSharedPreferences("solis_smart_prefs", Context.MODE_PRIVATE)
            .edit()
            .putBoolean("auto_reconnect_enabled", enabled)
            .apply()
        if (!enabled) {
            reconnectJob?.cancel()
            reconnectJob = null
        }
    }

    fun markConnectingTarget(mac: String) {
        userRequestedDisconnect = false
        lastConnectedMac = mac
        reconnectJob?.cancel()
        reconnectJob = null
    }

    fun markManualDisconnect() {
        userRequestedDisconnect = true
        reconnectJob?.cancel()
        reconnectJob = null
    }

    private fun handleAutoReconnectForEvent(event: Map<String, Any?>) {
        if (event["type"] != "state") return
        val state = event["state"] as? String ?: return
        val mac = (event["mac"] as? String) ?: lastConnectedMac
        if (state == "ready" && !mac.isNullOrBlank()) {
            lastConnectedMac = mac
            reconnectJob?.cancel()
            reconnectJob = null
            serviceScope.launch {
                delay(2_200L)
                evaluateWatchfaceScheduleNow(forceApply = false)
            }
            return
        }
        if (state == "disconnected" && autoReconnectEnabled && !userRequestedDisconnect && !mac.isNullOrBlank()) {
            if (reconnectJob?.isActive == true) return
            reconnectJob = serviceScope.launch {
                val delays = longArrayOf(5_000L, 12_000L, 25_000L, 45_000L, 60_000L)
                for (waitMs in delays) {
                    delay(waitMs)
                    if (!autoReconnectEnabled || userRequestedDisconnect) break
                    val status = bleManager.currentStatus()["state"] as? String
                    if (status == "ready" || status == "connecting" || status == "uploading") break
                    Log.i(TAG, "Auto-reconnect attempt -> $mac")
                    val res = bleManager.connect(mac)
                    if (res["ok"] == true) {
                        broadcastEvent(mapOf("type" to "auto_reconnected", "mac" to mac))
                        break
                    }
                }
            }
        }
    }

    override fun onBind(intent: Intent?): IBinder = binder

    fun addEventListener(listener: (Map<String, Any?>) -> Unit) {
        listeners.add(listener)
    }

    fun removeEventListener(listener: (Map<String, Any?>) -> Unit) {
        listeners.remove(listener)
    }

    fun pushIncomingNotificationAsync(
        cleanedText: String,
        messageType: Int,
        packageName: String,
    ) {
        serviceScope.launch {
            bleManager.sendNotificationText(cleanedText, messageType)
            broadcastEvent(
                mapOf(
                    "type" to "notification_relayed",
                    "packageName" to packageName,
                    "text" to cleanedText,
                    "messageType" to messageType,
                    "timestampMs" to System.currentTimeMillis(),
                )
            )
        }
    }

    fun onMediaSnapshotUpdated(
        title: String,
        artist: String,
        app: String,
        isPlaying: Boolean,
        volumePercent: Int,
        pushToWatch: Boolean,
        combinedWatchLabel: String,
    ) {
        broadcastEvent(
            mapOf(
                "type" to "media_state",
                "title" to title,
                "artist" to artist,
                "app" to app,
                "isPlaying" to isPlaying,
            )
        )
        if (pushToWatch) {
            serviceScope.launch {
                bleManager.pushMusicMetadata(combinedWatchLabel, isPlaying, volumePercent)
            }
        }
    }

    fun dispatchMediaKey(action: String) {
        val audio = getSystemService(Context.AUDIO_SERVICE) as? AudioManager ?: return
        when (action) {
            "play_pause", "media_play_pause" -> sendMediaKeyEvent(audio, KeyEvent.KEYCODE_MEDIA_PLAY_PAUSE)
            "next", "media_next" -> sendMediaKeyEvent(audio, KeyEvent.KEYCODE_MEDIA_NEXT)
            "previous", "media_previous" -> sendMediaKeyEvent(audio, KeyEvent.KEYCODE_MEDIA_PREVIOUS)
            "volume_up", "media_volume_up" -> {
                audio.adjustStreamVolume(AudioManager.STREAM_MUSIC, AudioManager.ADJUST_RAISE, AudioManager.FLAG_SHOW_UI)
                syncCurrentVolumeToWatchAsync(audio)
            }
            "volume_down", "media_volume_down" -> {
                audio.adjustStreamVolume(AudioManager.STREAM_MUSIC, AudioManager.ADJUST_LOWER, AudioManager.FLAG_SHOW_UI)
                syncCurrentVolumeToWatchAsync(audio)
            }
        }
    }

    private fun startWatchfaceScheduleLoop() {
        watchfaceScheduleJob?.cancel()
        watchfaceScheduleJob = serviceScope.launch {
            while (true) {
                delay(60_000L)
                evaluateWatchfaceScheduleNow(forceApply = false)
            }
        }
    }

    suspend fun evaluateWatchfaceScheduleNow(forceApply: Boolean = false): Map<String, Any?> {
        val cfg = GtsWatchfaceScheduler.load(applicationContext)
        if (!cfg.enabled && !forceApply) {
            return mapOf("ok" to true, "applied" to false, "reason" to "disabled")
        }
        val status = bleManager.currentStatus()["state"] as? String
        if (status != "ready") {
            return mapOf("ok" to false, "applied" to false, "error" to "Watch is not connected")
        }
        val cal = Calendar.getInstance()
        val dow = GtsWatchfaceScheduler.calendarToMon1Sun7(cal)
        val rule = GtsWatchfaceScheduler.resolveActiveRule(
            rules = cfg.rules,
            dayOfWeekMon1ToSun7 = dow,
            hour = cal.get(Calendar.HOUR_OF_DAY),
            minute = cal.get(Calendar.MINUTE),
        ) ?: return mapOf("ok" to true, "applied" to false, "reason" to "no_rule")

        val dayStamp = "%04d%02d%02d".format(
            cal.get(Calendar.YEAR),
            cal.get(Calendar.MONTH) + 1,
            cal.get(Calendar.DAY_OF_MONTH),
        )
        val key = "${dayStamp}_${rule.id}_${rule.slotIndex}"
        if (!forceApply && key == lastAppliedScheduleKey) {
            return mapOf("ok" to true, "applied" to false, "reason" to "already_applied", "slotIndex" to rule.slotIndex)
        }
        val res = bleManager.setActiveWatchFace(rule.slotIndex)
        if (res["ok"] == true) {
            lastAppliedScheduleKey = key
            broadcastEvent(
                mapOf(
                    "type" to "watchface_schedule_applied",
                    "ruleId" to rule.id,
                    "label" to rule.label,
                    "slotIndex" to rule.slotIndex,
                )
            )
            return mapOf("ok" to true, "applied" to true, "slotIndex" to rule.slotIndex, "label" to rule.label)
        }
        return res
    }

    fun resetWatchfaceScheduleDedupe() {
        lastAppliedScheduleKey = null
    }

    private fun syncCurrentVolumeToWatchAsync(audio: AudioManager) {
        val maxVol = audio.getStreamMaxVolume(AudioManager.STREAM_MUSIC).coerceAtLeast(1)
        val curVol = audio.getStreamVolume(AudioManager.STREAM_MUSIC).coerceIn(0, maxVol)
        val pct = ((curVol * 100.0) / maxVol).toInt().coerceIn(0, 100)
        serviceScope.launch {
            bleManager.pushMusicVolume(pct, 100)
        }
    }

    fun startGpsWorkout(sportId: Int, weightKg: Double, syncToWatch: Boolean): Map<String, Any?> {
        val res = gpsTracker.start(sportId, weightKg)
        if (res["ok"] != true) return res
        promoteToForeground("SOLIS · GPS Rota Kaydediliyor (0.00 km)", includeLocation = true)
        if (syncToWatch) {
            serviceScope.launch {
                bleManager.sendHealthControlPacket(GtsHealthPackets.buildWorkoutControl(true, sportId), "GPS Workout Start")
            }
        }
        gpsTickJob?.cancel()
        gpsTickJob = serviceScope.launch {
            var tickCount = 0
            while (gpsTracker.isActive) {
                delay(1_000L)
                val snap = gpsTracker.emitPeriodicTick() ?: break
                tickCount++
                val distKm = (snap["distanceKm"] as? Number)?.toDouble() ?: 0.0
                val durSec = (snap["durationSec"] as? Number)?.toInt() ?: 0
                val distM = (snap["distanceMeters"] as? Number)?.toDouble() ?: 0.0
                val cal = (snap["calories"] as? Number)?.toInt() ?: 0
                val pace = (snap["avgPaceSec"] as? Number)?.toInt() ?: 0
                if (tickCount % 3 == 0) {
                    val stateLabel = if (gpsTracker.isPaused) "Duraklatıldı" else String.format("%.2f km", distKm)
                    updateNotification("SOLIS · GPS Antrenman ($stateLabel)")
                    if (syncToWatch && !gpsTracker.isPaused) {
                        bleManager.sendHealthControlPacket(
                            GtsHealthPackets.buildWorkoutGpsLiveData(sportId, durSec, distM, cal, pace),
                            "GPS Live FD 44",
                        )
                    }
                }
            }
        }
        return res
    }

    fun pauseGpsWorkout(syncToWatch: Boolean): Map<String, Any?> {
        val res = gpsTracker.pause()
        val state = res["state"] as? Map<*, *>
        val sportId = (state?.get("sportId") as? Number)?.toInt() ?: 1
        val dur = (state?.get("durationSec") as? Number)?.toInt() ?: 0
        if (syncToWatch) {
            serviceScope.launch {
                bleManager.sendHealthControlPacket(GtsHealthPackets.buildWorkoutPauseResume(true, sportId, dur), "GPS Pause FD 22")
            }
        }
        return res
    }

    fun resumeGpsWorkout(syncToWatch: Boolean): Map<String, Any?> {
        val res = gpsTracker.resume()
        val state = res["state"] as? Map<*, *>
        val sportId = (state?.get("sportId") as? Number)?.toInt() ?: 1
        val dur = (state?.get("durationSec") as? Number)?.toInt() ?: 0
        if (syncToWatch) {
            serviceScope.launch {
                bleManager.sendHealthControlPacket(GtsHealthPackets.buildWorkoutPauseResume(false, sportId, dur), "GPS Resume FD 33")
            }
        }
        return res
    }

    fun stopGpsWorkout(syncToWatch: Boolean): Map<String, Any?> {
        gpsTickJob?.cancel()
        gpsTickJob = null
        val res = gpsTracker.stop()
        val workout = res["workout"] as? Map<*, *>
        val sportId = (workout?.get("sportId") as? Number)?.toInt() ?: 1
        if (syncToWatch) {
            serviceScope.launch {
                bleManager.sendHealthControlPacket(GtsHealthPackets.buildWorkoutControl(false, sportId), "GPS Workout Stop")
            }
        }
        if (!findPhoneController.isRinging) {
            demoteFromForeground()
        }
        return res
    }

    fun stopFindPhoneAlarm() {
        findPhoneController.stopRinging { ringing ->
            broadcastEvent(mapOf("type" to "find_phone_state", "ringing" to ringing))
            if (!ringing) {
                demoteFromForeground()
            }
        }
    }

    private fun handleForegroundLifecycleForEvent(event: Map<String, Any?>) {
        if (event["type"] != "upload_progress") return
        val phase = event["phase"] as? String ?: return
        when (phase) {
            "handshake", "transfer", "finalizing", "verifying" -> {
                val pct = (event["percent"] as? Number)?.toInt() ?: 0
                promoteToForeground("SOLIS · Kadran aktarılıyor (%$pct)…")
            }
            "complete", "error", "idle" -> {
                if (!findPhoneController.isRinging && (!::gpsTracker.isInitialized || !gpsTracker.isActive)) {
                    demoteFromForeground()
                }
            }
        }
    }

    private fun handleWatchAction(action: String, payload: Map<String, Any?>) {
        when (action) {
            "media_play_pause", "media_next", "media_previous", "media_volume_up", "media_volume_down" -> {
                dispatchMediaKey(action)
                broadcastEvent(mapOf("type" to "watch_media_action", "action" to action))
            }
            "find_phone_start" -> {
                findPhoneController.startRinging { ringing ->
                    broadcastEvent(mapOf("type" to "find_phone_state", "ringing" to ringing))
                    if (ringing) {
                        promoteToForeground("SOLIS · Telefonu Bul çalıyor! Susturmak için dokun")
                    } else {
                        demoteFromForeground()
                    }
                }
            }
            "find_phone_stop" -> stopFindPhoneAlarm()
            "camera_shutter" -> {
                val out = LinkedHashMap<String, Any?>()
                out["type"] = "camera_shutter"
                out.putAll(payload)
                broadcastEvent(out)
            }
            "call_reject" -> {
                val ended = callBridge.rejectIncomingCall()
                broadcastEvent(mapOf("type" to "call_reject", "ended" to ended))
            }
            "call_mute" -> {
                val silenced = callBridge.silenceRinger()
                broadcastEvent(mapOf("type" to "call_mute", "silenced" to silenced))
            }
            "quick_sms_reply" -> {
                val phone = payload["phone"] as? String ?: ""
                val msg = payload["message"] as? String ?: ""
                serviceScope.launch {
                    val sent = callBridge.sendQuickReplySms(phone, msg)
                    bleManager.pushSmsReplyResult(sent)
                    callBridge.rejectIncomingCall()
                    broadcastEvent(mapOf("type" to "quick_sms_sent", "phone" to phone, "message" to msg, "ok" to sent))
                }
            }
        }
    }

    private fun sendMediaKeyEvent(audio: AudioManager, keyCode: Int) {
        val now = SystemClock.uptimeMillis()
        audio.dispatchMediaKeyEvent(KeyEvent(now, now, KeyEvent.ACTION_DOWN, keyCode, 0))
        audio.dispatchMediaKeyEvent(KeyEvent(now, now, KeyEvent.ACTION_UP, keyCode, 0))
    }

    private fun broadcastEvent(event: Map<String, Any?>) {
        for (listener in listeners) {
            listener(event)
        }
    }

    private fun setupQuietNotificationChannel() {
        val manager = getSystemService(NotificationManager::class.java) ?: return
        manager.cancel(NOTIFICATION_ID)
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            // Clean up legacy low-importance channel so Samsung One UI never shows a sticky icon
            manager.deleteNotificationChannel(LEGACY_CHANNEL_ID)
            val channel = NotificationChannel(
                CHANNEL_ID,
                "SOLIS Aktif İşlemler",
                NotificationManager.IMPORTANCE_MIN,
            ).apply {
                description = "Yalnızca kadran yüklerken veya Telefonu Bul çalarken geçici görünür"
                setShowBadge(false)
            }
            manager.createNotificationChannel(channel)
        }
    }

    private fun buildNotification(contentText: String): Notification {
        val openIntent = Intent(this, MainActivity::class.java).apply {
            flags = Intent.FLAG_ACTIVITY_SINGLE_TOP or Intent.FLAG_ACTIVITY_CLEAR_TOP
        }
        val openPending = PendingIntent.getActivity(
            this,
            0,
            openIntent,
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE,
        )

        val builder = NotificationCompat.Builder(this, CHANNEL_ID)
            .setSmallIcon(R.mipmap.ic_launcher)
            .setContentTitle("SOLIS")
            .setContentText(contentText)
            .setOngoing(true)
            .setSilent(true)
            .setOnlyAlertOnce(true)
            .setPriority(NotificationCompat.PRIORITY_MIN)
            .setCategory(NotificationCompat.CATEGORY_SERVICE)
            .setContentIntent(openPending)

        if (::findPhoneController.isInitialized && findPhoneController.isRinging) {
            val silenceIntent = Intent(this, GtsForegroundService::class.java).apply {
                action = ACTION_SILENCE_FIND_PHONE
            }
            val silencePending = PendingIntent.getService(
                this,
                1,
                silenceIntent,
                PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE,
            )
            builder.addAction(0, "Sustur", silencePending)
        }

        return builder.build()
    }

    @Synchronized
    private fun promoteToForeground(text: String, includeLocation: Boolean = false) {
        try {
            val notification = buildNotification(text)
            if (!isForegroundActive || includeLocation) {
                if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
                    var types = ServiceInfo.FOREGROUND_SERVICE_TYPE_CONNECTED_DEVICE or
                        ServiceInfo.FOREGROUND_SERVICE_TYPE_DATA_SYNC
                    if (includeLocation) {
                        types = types or ServiceInfo.FOREGROUND_SERVICE_TYPE_LOCATION
                    }
                    startForeground(
                        NOTIFICATION_ID,
                        notification,
                        types,
                    )
                } else {
                    startForeground(NOTIFICATION_ID, notification)
                }
                isForegroundActive = true
            } else {
                updateNotification(text)
            }
        } catch (e: Exception) {
            Log.w(TAG, "Unable to promote temporary foreground notification: ${e.message}")
        }
    }

    @Synchronized
    private fun demoteFromForeground() {
        if (!isForegroundActive) return
        isForegroundActive = false
        try {
            stopForeground(STOP_FOREGROUND_REMOVE)
        } catch (e: Exception) {
            Log.w(TAG, "Unable to remove temporary foreground notification: ${e.message}")
        }
    }

    private fun updateNotification(text: String) {
        val manager = getSystemService(NotificationManager::class.java)
        manager?.notify(NOTIFICATION_ID, buildNotification(text))
    }
}
