package com.solis.solis_gts.smart

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertTrue
import org.junit.Test

class GtsSmartAutomationTest {
    @Test
    fun antiSpamFilterEnforcesCooldownGroupMuteQuietHoursAndVipBypass() {
        val map = HashMap<String, Long>()
        val cfg = NotificationRuleConfig(
            cooldownSec = 30,
            muteGroupChats = true,
            vipOnlyMode = false,
            vipSendersRaw = "Annem, Patron",
            quietHoursEnabled = true,
            quietFromHour = 23,
            quietToHour = 7,
            mutedKeywordsRaw = "otp, reklam",
        )

        // Normal daytime message passes, second within 30s suppressed
        val d1 = GtsNotificationFilter.evaluate(cfg, "wa|ali", "Ali", "Ali: selam", false, 100_000L, 14, map)
        assertTrue(d1.allowed)
        val d2 = GtsNotificationFilter.evaluate(cfg, "wa|ali", "Ali", "Ali: nasilsin", false, 110_000L, 14, map)
        assertFalse(d2.allowed)
        assertEquals("cooldown", d2.reason)

        // After 31s passes again
        val d3 = GtsNotificationFilter.evaluate(cfg, "wa|ali", "Ali", "Ali: orada misin", false, 131_000L, 14, map)
        assertTrue(d3.allowed)

        // Group chat muted for normal sender, bypassed for VIP
        val g1 = GtsNotificationFilter.evaluate(cfg, "wa|grup", "Aile Grubu: Ali", "Aile Grubu: Ali: foto", true, 200_000L, 14, map)
        assertFalse(g1.allowed)
        assertEquals("group_muted", g1.reason)

        val gVip = GtsNotificationFilter.evaluate(cfg, "wa|grup", "Aile: Annem", "Aile: Annem: ara beni", true, 205_000L, 14, map)
        assertTrue(gVip.allowed)
        assertTrue(gVip.isVip)

        // Overnight quiet hours (02:00) blocks normal, allows VIP
        val qNorm = GtsNotificationFilter.evaluate(cfg, "wa|veli", "Veli", "Veli: gece mesaji", false, 300_000L, 2, map)
        assertFalse(qNorm.allowed)
        assertEquals("quiet_hours", qNorm.reason)

        val qVip = GtsNotificationFilter.evaluate(cfg, "wa|patron", "Patron", "Patron: acil", false, 301_000L, 2, map)
        assertTrue(qVip.allowed)

        // Muted keyword always blocks even for VIP
        val kw = GtsNotificationFilter.evaluate(cfg, "sms|bank", "Annem", "Annem: OTP 1234", false, 400_000L, 14, map)
        assertFalse(kw.allowed)
        assertEquals("muted_keyword", kw.reason)

        // VIP-only mode blocks non-VIP during daytime
        val vipOnly = cfg.copy(vipOnlyMode = true)
        val nonVip = GtsNotificationFilter.evaluate(vipOnly, "wa|can", "Can", "Can: merhaba", false, 500_000L, 14, map)
        assertFalse(nonVip.allowed)
        assertEquals("vip_only", nonVip.reason)
    }

    @Test
    fun watchfaceSchedulerResolvesDaytimeEveningAndOvernightWrap() {
        val rules = listOf(
            WatchfaceScheduleRule(id = "morning", enabled = true, hour = 8, minute = 0, slotIndex = 1, daysMask = 0x7F, label = "Sabah"),
            WatchfaceScheduleRule(id = "evening", enabled = true, hour = 19, minute = 30, slotIndex = 6, daysMask = 0x7F, label = "Akşam"),
            WatchfaceScheduleRule(id = "night", enabled = true, hour = 23, minute = 0, slotIndex = 2, daysMask = 0x7F, label = "Gece"),
        )

        val r1 = GtsWatchfaceScheduler.resolveActiveRule(rules, dayOfWeekMon1ToSun7 = 3, hour = 10, minute = 15)
        assertNotNull(r1)
        assertEquals(1, r1!!.slotIndex)

        val r2 = GtsWatchfaceScheduler.resolveActiveRule(rules, dayOfWeekMon1ToSun7 = 3, hour = 20, minute = 0)
        assertEquals(6, r2!!.slotIndex)

        // 02:30 AM before 08:00 wraps cleanly to yesterday's 23:00 night slot (#2)
        val r3 = GtsWatchfaceScheduler.resolveActiveRule(rules, dayOfWeekMon1ToSun7 = 4, hour = 2, minute = 30)
        assertEquals(2, r3!!.slotIndex)
    }
}
