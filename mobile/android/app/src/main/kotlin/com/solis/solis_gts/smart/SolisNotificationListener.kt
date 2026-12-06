package com.solis.solis_gts.smart

import android.app.Notification
import android.content.ComponentName
import android.content.ContentValues
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.media.AudioManager
import android.media.MediaMetadata
import android.media.session.MediaController
import android.media.session.MediaSessionManager
import android.media.session.PlaybackState
import android.os.Build
import android.os.Environment
import android.provider.MediaStore
import android.provider.Settings
import android.service.notification.NotificationListenerService
import android.service.notification.StatusBarNotification
import android.util.Log
import com.solis.solis_gts.ble.GtsForegroundService
import com.solis.solis_gts.ble.GtsSmartPackets
import com.solis.solis_gts.ble.GtsTextCleaner
import java.io.File
import java.util.Calendar
import java.util.concurrent.ConcurrentHashMap
import java.util.concurrent.atomic.AtomicInteger

/**
 * Native Android NotificationListenerService + active MediaSession observer.
 *
 * Runs even when Flutter UI is closed:
 *  1. Filters notifications by user-enabled app packages and keyword blocklist, runs
 *     SOLIS Turkish & Emoji Cleaner, and forwards them via `0xC5` to QCY Watch GTS.
 *  2. Watches active Android MediaSessions (Spotify, YouTube Music, etc.) and pushes
 *     live track title/artist + playback state (`0x3A`) to the watch automatically.
 */
class SolisNotificationListener : NotificationListenerService() {
    companion object {
        private const val TAG = "SolisNotifListener"
        private const val PREFS_NAME = "solis_smart_prefs"

        @Volatile
        var currentTrackTitle: String = ""
            private set

        @Volatile
        var currentTrackArtist: String = ""
            private set

        @Volatile
        var currentTrackApp: String = ""
            private set

        @Volatile
        var currentIsPlaying: Boolean = false
            private set

        val suppressedSpamCount = AtomicInteger(0)

        fun isEnabled(context: Context): Boolean {
            val flat = Settings.Secure.getString(
                context.contentResolver,
                "enabled_notification_listeners",
            ) ?: return false
            return flat.contains(context.packageName)
        }

        fun loadSmartPrefs(context: Context): Map<String, Any> {
            val p = context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
            val customPkgs = (p.getStringSet("enabled_custom_packages", emptySet()) ?: emptySet()).sorted()
            return mapOf(
                "masterEnabled" to p.getBoolean("master_enabled", true),
                "whatsapp" to p.getBoolean("app_whatsapp", true),
                "instagram" to p.getBoolean("app_instagram", true),
                "telegram" to p.getBoolean("app_telegram", true),
                "sms" to p.getBoolean("app_sms", true),
                "gmail" to p.getBoolean("app_gmail", true),
                "twitter" to p.getBoolean("app_twitter", false),
                "otherApps" to p.getBoolean("app_other", false),
                "trEmojiCleaner" to p.getBoolean("tr_emoji_cleaner", true),
                "asciiFoldTurkish" to p.getBoolean("ascii_fold_turkish", true),
                "mediaSyncEnabled" to p.getBoolean("media_sync_enabled", true),
                "callAlertsEnabled" to p.getBoolean("call_alerts_enabled", true),
                "quickSmsReplyEnabled" to p.getBoolean("quick_sms_reply_enabled", true),
                "mutedKeywords" to (p.getString("muted_keywords", "") ?: ""),
                "customPackages" to customPkgs,
                "cooldownSec" to p.getInt("anti_spam_cooldown_sec", 0),
                "muteGroupChats" to p.getBoolean("anti_spam_mute_groups", false),
                "vipOnlyMode" to p.getBoolean("anti_spam_vip_only", false),
                "vipSenders" to (p.getString("anti_spam_vip_senders", "") ?: ""),
                "quietHoursEnabled" to p.getBoolean("anti_spam_quiet_enabled", false),
                "quietFromHour" to p.getInt("anti_spam_quiet_from", 23),
                "quietToHour" to p.getInt("anti_spam_quiet_to", 7),
                "suppressedCount" to suppressedSpamCount.get(),
            )
        }

        fun saveSmartPrefs(context: Context, values: Map<String, Any?>) {
            val ed = context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE).edit()
            (values["masterEnabled"] as? Boolean)?.let { ed.putBoolean("master_enabled", it) }
            (values["whatsapp"] as? Boolean)?.let { ed.putBoolean("app_whatsapp", it) }
            (values["instagram"] as? Boolean)?.let { ed.putBoolean("app_instagram", it) }
            (values["telegram"] as? Boolean)?.let { ed.putBoolean("app_telegram", it) }
            (values["sms"] as? Boolean)?.let { ed.putBoolean("app_sms", it) }
            (values["gmail"] as? Boolean)?.let { ed.putBoolean("app_gmail", it) }
            (values["twitter"] as? Boolean)?.let { ed.putBoolean("app_twitter", it) }
            (values["otherApps"] as? Boolean)?.let { ed.putBoolean("app_other", it) }
            (values["trEmojiCleaner"] as? Boolean)?.let { ed.putBoolean("tr_emoji_cleaner", it) }
            (values["asciiFoldTurkish"] as? Boolean)?.let { ed.putBoolean("ascii_fold_turkish", it) }
            (values["mediaSyncEnabled"] as? Boolean)?.let { ed.putBoolean("media_sync_enabled", it) }
            (values["callAlertsEnabled"] as? Boolean)?.let { ed.putBoolean("call_alerts_enabled", it) }
            (values["quickSmsReplyEnabled"] as? Boolean)?.let { ed.putBoolean("quick_sms_reply_enabled", it) }
            (values["mutedKeywords"] as? String)?.let { ed.putString("muted_keywords", it) }
            (values["customPackages"] as? List<*>)?.let { list ->
                val set = list.mapNotNull { it?.toString()?.trim() }.filter { it.isNotEmpty() }.toSet()
                ed.putStringSet("enabled_custom_packages", set)
            }
            (values["cooldownSec"] as? Number)?.let { ed.putInt("anti_spam_cooldown_sec", it.toInt().coerceIn(0, 600)) }
            (values["muteGroupChats"] as? Boolean)?.let { ed.putBoolean("anti_spam_mute_groups", it) }
            (values["vipOnlyMode"] as? Boolean)?.let { ed.putBoolean("anti_spam_vip_only", it) }
            (values["vipSenders"] as? String)?.let { ed.putString("anti_spam_vip_senders", it) }
            (values["quietHoursEnabled"] as? Boolean)?.let { ed.putBoolean("anti_spam_quiet_enabled", it) }
            (values["quietFromHour"] as? Number)?.let { ed.putInt("anti_spam_quiet_from", it.toInt().coerceIn(0, 23)) }
            (values["quietToHour"] as? Number)?.let { ed.putInt("anti_spam_quiet_to", it.toInt().coerceIn(0, 23)) }
            ed.apply()
        }

        fun listInstalledLauncherApps(context: Context): List<Map<String, String>> {
            val pm = context.packageManager
            val intent = Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_LAUNCHER)
            val resolved = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
                pm.queryIntentActivities(intent, PackageManager.ResolveInfoFlags.of(0))
            } else {
                @Suppress("DEPRECATION")
                pm.queryIntentActivities(intent, 0)
            }
            val seen = LinkedHashMap<String, String>()
            for (ri in resolved) {
                val pkg = ri.activityInfo?.packageName ?: continue
                if (pkg == context.packageName) continue
                if (!seen.containsKey(pkg)) {
                    val label = runCatching { ri.loadLabel(pm).toString().trim() }.getOrDefault(pkg)
                    seen[pkg] = label.ifEmpty { pkg }
                }
            }
            return seen.entries
                .sortedBy { it.value.lowercase() }
                .map { mapOf("packageName" to it.key, "label" to it.value) }
        }

        fun savePhotoToGallery(context: Context, srcPath: String): Map<String, Any?> {
            val src = File(srcPath)
            if (!src.exists()) return mapOf("ok" to false, "error" to "Source photo missing")
            val filename = src.name.ifBlank { "SOLIS_${System.currentTimeMillis()}.jpg" }
            return try {
                val resolver = context.contentResolver
                val values = ContentValues().apply {
                    put(MediaStore.Images.Media.DISPLAY_NAME, filename)
                    put(MediaStore.Images.Media.MIME_TYPE, "image/jpeg")
                    if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
                        put(MediaStore.Images.Media.RELATIVE_PATH, "${Environment.DIRECTORY_PICTURES}/SOLIS")
                        put(MediaStore.Images.Media.IS_PENDING, 1)
                    }
                }
                val uri = resolver.insert(MediaStore.Images.Media.EXTERNAL_CONTENT_URI, values)
                    ?: return mapOf("ok" to false, "error" to "MediaStore insert failed")
                resolver.openOutputStream(uri)?.use { out ->
                    src.inputStream().use { input -> input.copyTo(out) }
                } ?: return mapOf("ok" to false, "error" to "MediaStore stream failed")
                if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
                    values.clear()
                    values.put(MediaStore.Images.Media.IS_PENDING, 0)
                    resolver.update(uri, values, null, null)
                }
                mapOf("ok" to true, "uri" to uri.toString(), "displayName" to filename)
            } catch (e: Exception) {
                Log.w(TAG, "savePhotoToGallery failed: ${e.message}")
                mapOf("ok" to false, "error" to (e.message ?: "Gallery save failed"))
            }
        }

        fun currentMediaSnapshot(): Map<String, Any?> = mapOf(
            "title" to currentTrackTitle,
            "artist" to currentTrackArtist,
            "app" to currentTrackApp,
            "isPlaying" to currentIsPlaying,
        )
    }

    private var mediaSessionManager: MediaSessionManager? = null
    private var activeController: MediaController? = null
    private var lastNotifSignature: String = ""
    private var lastNotifTimeMs: Long = 0L
    private val lastRelayBySender = ConcurrentHashMap<String, Long>()

    private val mediaCallback = object : MediaController.Callback() {
        override fun onMetadataChanged(metadata: MediaMetadata?) {
            syncActiveMediaSnapshot(activeController)
        }

        override fun onPlaybackStateChanged(state: PlaybackState?) {
            syncActiveMediaSnapshot(activeController)
        }
    }

    private val sessionsChangedListener = MediaSessionManager.OnActiveSessionsChangedListener { controllers ->
        attachTopMediaController(controllers)
    }

    override fun onListenerConnected() {
        super.onListenerConnected()
        Log.i(TAG, "NotificationListener connected")
        setupMediaSessionObserver()
    }

    override fun onListenerDisconnected() {
        teardownMediaSessionObserver()
        super.onListenerDisconnected()
    }

    override fun onDestroy() {
        teardownMediaSessionObserver()
        super.onDestroy()
    }

    override fun onNotificationPosted(sbn: StatusBarNotification?) {
        if (sbn == null) return
        if (sbn.packageName == packageName) return
        if (sbn.isOngoing) return

        val notif = sbn.notification ?: return
        if ((notif.flags and Notification.FLAG_GROUP_SUMMARY) != 0) return

        val prefs = applicationContext.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
        if (!prefs.getBoolean("master_enabled", true)) return

        val msgType = resolveEnabledMessageType(sbn.packageName, prefs) ?: return

        val extras = notif.extras ?: return
        val title = extras.getCharSequence(Notification.EXTRA_TITLE)?.toString()?.trim().orEmpty()
        val body = extras.getCharSequence(Notification.EXTRA_TEXT)?.toString()?.trim()
            ?: extras.getCharSequence(Notification.EXTRA_BIG_TEXT)?.toString()?.trim()
            ?: ""

        val combined = listOf(title, body).filter { it.isNotEmpty() }.joinToString(": ")
        if (combined.isEmpty()) return

        // Deduplicate burst updates within 2.5s
        val sig = "${sbn.packageName}|$combined"
        val now = System.currentTimeMillis()
        if (sig == lastNotifSignature && (now - lastNotifTimeMs) < 2_500L) return
        lastNotifSignature = sig
        lastNotifTimeMs = now

        // Anti-Spam & Priority Rules Engine (Cooldown, Group Mute, VIP Bypass/Only, Quiet Hours, Keywords)
        val isGroupChat = extras.getBoolean(Notification.EXTRA_IS_GROUP_CONVERSATION, false) ||
            !extras.getCharSequence(Notification.EXTRA_CONVERSATION_TITLE).isNullOrBlank() ||
            (title.contains(":") && (sbn.packageName.contains("whatsapp") || sbn.packageName.contains("telegram")))
        val ruleConfig = NotificationRuleConfig(
            cooldownSec = prefs.getInt("anti_spam_cooldown_sec", 0),
            muteGroupChats = prefs.getBoolean("anti_spam_mute_groups", false),
            vipOnlyMode = prefs.getBoolean("anti_spam_vip_only", false),
            vipSendersRaw = prefs.getString("anti_spam_vip_senders", "").orEmpty(),
            quietHoursEnabled = prefs.getBoolean("anti_spam_quiet_enabled", false),
            quietFromHour = prefs.getInt("anti_spam_quiet_from", 23),
            quietToHour = prefs.getInt("anti_spam_quiet_to", 7),
            mutedKeywordsRaw = prefs.getString("muted_keywords", "").orEmpty(),
        )
        val senderKey = "${sbn.packageName}|${title.ifEmpty { "default" }.lowercase()}"
        val decision = GtsNotificationFilter.evaluate(
            config = ruleConfig,
            senderKey = senderKey,
            title = title,
            combinedText = combined,
            isGroupChat = isGroupChat,
            nowMs = now,
            hourOfDay = Calendar.getInstance().get(Calendar.HOUR_OF_DAY),
            lastRelayBySender = lastRelayBySender,
        )
        if (!decision.allowed) {
            val count = suppressedSpamCount.incrementAndGet()
            Log.d(TAG, "Anti-spam suppressed (${decision.reason}, total=$count): $senderKey")
            return
        }

        val enableCleaner = prefs.getBoolean("tr_emoji_cleaner", true)
        val asciiFold = prefs.getBoolean("ascii_fold_turkish", true)
        val cleaned = GtsTextCleaner.cleanForWatch(
            raw = combined,
            enableCleaner = enableCleaner,
            asciiFoldTurkish = asciiFold,
            maxChars = 116,
        )
        if (cleaned.isEmpty()) return

        GtsForegroundService.activeInstance?.pushIncomingNotificationAsync(
            cleanedText = cleaned,
            messageType = msgType,
            packageName = sbn.packageName,
        )
    }

    private fun resolveEnabledMessageType(pkg: String, prefs: android.content.SharedPreferences): Int? {
        val customSet = prefs.getStringSet("enabled_custom_packages", emptySet()) ?: emptySet()
        val customAllowed = customSet.contains(pkg)
        return when (pkg) {
            "com.whatsapp" -> if (prefs.getBoolean("app_whatsapp", true) || customAllowed) GtsSmartPackets.MSG_TYPE_WHATSAPP else null
            "com.whatsapp.w4b" -> if (prefs.getBoolean("app_whatsapp", true) || customAllowed) GtsSmartPackets.MSG_TYPE_WHATSAPP_BUSINESS else null
            "com.instagram.android" -> if (prefs.getBoolean("app_instagram", true) || customAllowed) GtsSmartPackets.MSG_TYPE_INSTAGRAM else null
            "org.telegram.messenger", "org.telegram.messenger.web", "org.thunderdog.challegram" ->
                if (prefs.getBoolean("app_telegram", true) || customAllowed) GtsSmartPackets.MSG_TYPE_TELEGRAM else null
            "com.samsung.android.messaging", "com.google.android.apps.messaging", "com.android.mms" ->
                if (prefs.getBoolean("app_sms", true) || customAllowed) GtsSmartPackets.MSG_TYPE_SMS else null
            "com.google.android.gm" -> if (prefs.getBoolean("app_gmail", true) || customAllowed) GtsSmartPackets.MSG_TYPE_GMAIL else null
            "com.twitter.android", "com.x.android" -> if (prefs.getBoolean("app_twitter", false) || customAllowed) GtsSmartPackets.MSG_TYPE_TWITTER else null
            "com.facebook.orca" -> if (prefs.getBoolean("app_other", false) || customAllowed) GtsSmartPackets.MSG_TYPE_MESSENGER else null
            "com.facebook.katana" -> if (prefs.getBoolean("app_other", false) || customAllowed) GtsSmartPackets.MSG_TYPE_FACEBOOK else null
            else -> if (prefs.getBoolean("app_other", false) || customAllowed) GtsSmartPackets.MSG_TYPE_OTHER else null
        }
    }

    private fun setupMediaSessionObserver() {
        try {
            val mgr = getSystemService(Context.MEDIA_SESSION_SERVICE) as? MediaSessionManager ?: return
            mediaSessionManager = mgr
            val cn = ComponentName(this, SolisNotificationListener::class.java)
            mgr.addOnActiveSessionsChangedListener(sessionsChangedListener, cn)
            attachTopMediaController(mgr.getActiveSessions(cn))
        } catch (e: Exception) {
            Log.w(TAG, "MediaSession setup skipped: ${e.message}")
        }
    }

    private fun teardownMediaSessionObserver() {
        try {
            activeController?.unregisterCallback(mediaCallback)
            activeController = null
            mediaSessionManager?.removeOnActiveSessionsChangedListener(sessionsChangedListener)
            mediaSessionManager = null
        } catch (_: Exception) {
        }
    }

    private fun attachTopMediaController(controllers: List<MediaController>?) {
        activeController?.unregisterCallback(mediaCallback)
        val best = controllers?.firstOrNull {
            it.playbackState?.state == PlaybackState.STATE_PLAYING
        } ?: controllers?.firstOrNull()
        activeController = best
        best?.registerCallback(mediaCallback)
        syncActiveMediaSnapshot(best)
    }

    private fun syncActiveMediaSnapshot(controller: MediaController?) {
        val meta = controller?.metadata
        val title = meta?.getString(MediaMetadata.METADATA_KEY_TITLE)?.trim().orEmpty()
        val artist = meta?.getString(MediaMetadata.METADATA_KEY_ARTIST)?.trim().orEmpty()
        val playing = controller?.playbackState?.state == PlaybackState.STATE_PLAYING
        val pkg = controller?.packageName.orEmpty()
        val appLabel = when {
            pkg.contains("spotify") -> "Spotify"
            pkg.contains("youtube.music") -> "YouTube Music"
            pkg.contains("youtube") -> "YouTube"
            pkg.contains("samsung.android.app.music") -> "Samsung Music"
            pkg.isNotEmpty() -> pkg.substringAfterLast('.')
            else -> ""
        }

        val changed = title != currentTrackTitle || artist != currentTrackArtist || playing != currentIsPlaying
        currentTrackTitle = title
        currentTrackArtist = artist
        currentTrackApp = appLabel
        currentIsPlaying = playing

        if (!changed) return

        val prefs = applicationContext.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
        val audio = getSystemService(Context.AUDIO_SERVICE) as? AudioManager
        val volPct = if (audio != null) {
            val max = audio.getStreamMaxVolume(AudioManager.STREAM_MUSIC).coerceAtLeast(1)
            (audio.getStreamVolume(AudioManager.STREAM_MUSIC) * 100) / max
        } else {
            60
        }

        val combined = listOf(title, artist).filter { it.isNotEmpty() }.joinToString(" - ")
        GtsForegroundService.activeInstance?.onMediaSnapshotUpdated(
            title = title,
            artist = artist,
            app = appLabel,
            isPlaying = playing,
            volumePercent = volPct,
            pushToWatch = prefs.getBoolean("media_sync_enabled", true) && combined.isNotEmpty(),
            combinedWatchLabel = combined,
        )
    }
}
