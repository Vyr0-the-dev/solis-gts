package com.solis.solis_gts.smart

import android.content.Context
import org.json.JSONArray
import org.json.JSONObject
import java.util.Calendar

data class WatchfaceScheduleRule(
    val id: String,
    val enabled: Boolean,
    val hour: Int,
    val minute: Int,
    val slotIndex: Int,
    val daysMask: Int = 0x7F, // bit0=Mon .. bit6=Sun
    val label: String = "",
) {
    fun minuteOfDay(): Int = hour.coerceIn(0, 23) * 60 + minute.coerceIn(0, 59)

    fun matchesWeekday(mon1ToSun7: Int): Boolean {
        val bit = (mon1ToSun7 - 1).coerceIn(0, 6)
        return (daysMask and (1 shl bit)) != 0
    }

    fun toMap(): Map<String, Any> = mapOf(
        "id" to id,
        "enabled" to enabled,
        "hour" to hour,
        "minute" to minute,
        "slotIndex" to slotIndex,
        "daysMask" to daysMask,
        "label" to label,
    )

    fun toJson(): JSONObject = JSONObject().apply {
        put("id", id)
        put("enabled", enabled)
        put("hour", hour.coerceIn(0, 23))
        put("minute", minute.coerceIn(0, 59))
        put("slotIndex", slotIndex.coerceIn(1, 6))
        put("daysMask", daysMask and 0x7F)
        put("label", label)
    }

    companion object {
        fun fromJson(obj: JSONObject): WatchfaceScheduleRule = WatchfaceScheduleRule(
            id = obj.optString("id", "rule_${System.currentTimeMillis()}"),
            enabled = obj.optBoolean("enabled", true),
            hour = obj.optInt("hour", 8).coerceIn(0, 23),
            minute = obj.optInt("minute", 0).coerceIn(0, 59),
            slotIndex = obj.optInt("slotIndex", 1).coerceIn(1, 6),
            daysMask = obj.optInt("daysMask", 0x7F) and 0x7F,
            label = obj.optString("label", ""),
        )

        fun fromMap(m: Map<String, Any?>): WatchfaceScheduleRule = WatchfaceScheduleRule(
            id = (m["id"] as? String)?.ifBlank { null } ?: "rule_${System.currentTimeMillis()}",
            enabled = m["enabled"] != false,
            hour = ((m["hour"] as? Number)?.toInt() ?: 8).coerceIn(0, 23),
            minute = ((m["minute"] as? Number)?.toInt() ?: 0).coerceIn(0, 59),
            slotIndex = ((m["slotIndex"] as? Number)?.toInt() ?: 1).coerceIn(1, 6),
            daysMask = ((m["daysMask"] as? Number)?.toInt() ?: 0x7F) and 0x7F,
            label = (m["label"] as? String) ?: "",
        )
    }
}

data class WatchfaceScheduleConfig(
    val enabled: Boolean,
    val rules: List<WatchfaceScheduleRule>,
)

/**
 * Time-based automatic watchface slot switcher (`0x26 06 <slot>`).
 * Resolves the active scheduled slot at any minute without re-uploading `.bin` files.
 */
object GtsWatchfaceScheduler {
    private const val PREFS_NAME = "solis_smart_prefs"
    private const val KEY_ENABLED = "wf_schedule_enabled"
    private const val KEY_RULES_JSON = "wf_schedule_rules_json"

    val defaultRules: List<WatchfaceScheduleRule> = listOf(
        WatchfaceScheduleRule(id = "morning", enabled = true, hour = 8, minute = 0, slotIndex = 1, daysMask = 0x7F, label = "Sabah"),
        WatchfaceScheduleRule(id = "evening", enabled = true, hour = 19, minute = 0, slotIndex = 6, daysMask = 0x7F, label = "Akşam Özel"),
        WatchfaceScheduleRule(id = "night", enabled = true, hour = 23, minute = 0, slotIndex = 2, daysMask = 0x7F, label = "Gece"),
    )

    fun load(context: Context): WatchfaceScheduleConfig {
        val prefs = context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
        val enabled = prefs.getBoolean(KEY_ENABLED, false)
        val raw = prefs.getString(KEY_RULES_JSON, null)
        if (raw.isNullOrBlank()) {
            return WatchfaceScheduleConfig(enabled = enabled, rules = defaultRules)
        }
        return try {
            val arr = JSONArray(raw)
            val list = ArrayList<WatchfaceScheduleRule>(arr.length())
            for (i in 0 until arr.length()) {
                val obj = arr.optJSONObject(i) ?: continue
                list.add(WatchfaceScheduleRule.fromJson(obj))
            }
            WatchfaceScheduleConfig(enabled = enabled, rules = list)
        } catch (_: Exception) {
            WatchfaceScheduleConfig(enabled = enabled, rules = defaultRules)
        }
    }

    fun save(context: Context, enabled: Boolean, rules: List<WatchfaceScheduleRule>) {
        val arr = JSONArray()
        for (r in rules) arr.put(r.toJson())
        context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
            .edit()
            .putBoolean(KEY_ENABLED, enabled)
            .putString(KEY_RULES_JSON, arr.toString())
            .apply()
    }

    /**
     * Resolves which enabled rule should currently be active at `(dayOfWeekMon1ToSun7, hour, minute)`.
     * Picks the latest enabled rule today at or before `nowMin`; if none today yet, wraps to
     * yesterday's latest enabled rule so overnight schedules (e.g. 23:00 -> 08:00) stay accurate at 02:00.
     */
    fun resolveActiveRule(
        rules: List<WatchfaceScheduleRule>,
        dayOfWeekMon1ToSun7: Int,
        hour: Int,
        minute: Int,
    ): WatchfaceScheduleRule? {
        val enabledRules = rules.filter { it.enabled }
        if (enabledRules.isEmpty()) return null
        val nowMin = hour.coerceIn(0, 23) * 60 + minute.coerceIn(0, 59)

        val todayRule = enabledRules
            .filter { it.matchesWeekday(dayOfWeekMon1ToSun7) && it.minuteOfDay() <= nowMin }
            .maxByOrNull { it.minuteOfDay() }
        if (todayRule != null) return todayRule

        val yesterdayDow = if (dayOfWeekMon1ToSun7 <= 1) 7 else dayOfWeekMon1ToSun7 - 1
        return enabledRules
            .filter { it.matchesWeekday(yesterdayDow) }
            .maxByOrNull { it.minuteOfDay() }
    }

    fun calendarToMon1Sun7(cal: Calendar): Int = when (cal.get(Calendar.DAY_OF_WEEK)) {
        Calendar.MONDAY -> 1
        Calendar.TUESDAY -> 2
        Calendar.WEDNESDAY -> 3
        Calendar.THURSDAY -> 4
        Calendar.FRIDAY -> 5
        Calendar.SATURDAY -> 6
        else -> 7
    }
}
