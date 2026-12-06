package com.solis.solis_gts.smart

data class NotificationRuleConfig(
    val cooldownSec: Int = 0,
    val muteGroupChats: Boolean = false,
    val vipOnlyMode: Boolean = false,
    val vipSendersRaw: String = "",
    val quietHoursEnabled: Boolean = false,
    val quietFromHour: Int = 23,
    val quietToHour: Int = 7,
    val mutedKeywordsRaw: String = "",
)

data class NotificationFilterDecision(
    val allowed: Boolean,
    val reason: String,
    val isVip: Boolean,
)

/**
 * Pure, testable Anti-Spam & Priority Notification Rules Engine for QCY Watch GTS.
 * Runs inside [SolisNotificationListener] even when Flutter UI is closed.
 */
object GtsNotificationFilter {
    fun parseTokens(raw: String): List<String> =
        raw.split(',', ';', '\n')
            .map { it.trim().lowercase() }
            .filter { it.isNotEmpty() }

    fun isWithinQuietHours(hourOfDay: Int, fromHour: Int, toHour: Int): Boolean {
        val h = hourOfDay.coerceIn(0, 23)
        val from = fromHour.coerceIn(0, 23)
        val to = toHour.coerceIn(0, 23)
        if (from == to) return false
        return if (from < to) {
            h in from until to
        } else {
            h >= from || h < to
        }
    }

    fun evaluate(
        config: NotificationRuleConfig,
        senderKey: String,
        title: String,
        combinedText: String,
        isGroupChat: Boolean,
        nowMs: Long,
        hourOfDay: Int,
        lastRelayBySender: MutableMap<String, Long>,
    ): NotificationFilterDecision {
        val lowerTitle = title.lowercase()
        val lowerCombined = combinedText.lowercase()

        // 1. Muted keywords always block (e.g. "OTP", "reklam")
        val mutedKeywords = parseTokens(config.mutedKeywordsRaw)
        if (mutedKeywords.any { lowerCombined.contains(it) }) {
            return NotificationFilterDecision(allowed = false, reason = "muted_keyword", isVip = false)
        }

        // 2. Check VIP priority list
        val vips = parseTokens(config.vipSendersRaw)
        val isVip = vips.isNotEmpty() && vips.any { lowerTitle.contains(it) || lowerCombined.contains(it) }

        // 3. VIP-only focus mode
        if (config.vipOnlyMode && !isVip) {
            return NotificationFilterDecision(allowed = false, reason = "vip_only", isVip = false)
        }

        // 4. Quiet hours (VIP bypasses)
        if (config.quietHoursEnabled && !isVip &&
            isWithinQuietHours(hourOfDay, config.quietFromHour, config.quietToHour)
        ) {
            return NotificationFilterDecision(allowed = false, reason = "quiet_hours", isVip = false)
        }

        // 5. Group chat mute (VIP bypasses)
        if (config.muteGroupChats && isGroupChat && !isVip) {
            return NotificationFilterDecision(allowed = false, reason = "group_muted", isVip = false)
        }

        // 6. Anti-spam per-sender cooldown (VIP bypasses)
        val cooldownMs = config.cooldownSec.coerceIn(0, 600) * 1_000L
        if (cooldownMs > 0L && !isVip) {
            val prevMs = lastRelayBySender[senderKey]
            if (prevMs != null && (nowMs - prevMs) < cooldownMs) {
                return NotificationFilterDecision(allowed = false, reason = "cooldown", isVip = false)
            }
        }

        lastRelayBySender[senderKey] = nowMs
        // Bound map memory
        if (lastRelayBySender.size > 128) {
            val cutoff = nowMs - 600_000L
            lastRelayBySender.entries.removeIf { it.value < cutoff }
        }
        return NotificationFilterDecision(allowed = true, reason = if (isVip) "vip_pass" else "allowed", isVip = isVip)
    }
}
