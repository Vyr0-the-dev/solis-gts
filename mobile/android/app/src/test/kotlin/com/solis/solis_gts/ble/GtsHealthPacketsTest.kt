package com.solis.solis_gts.ble

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertTrue
import org.junit.Test

class GtsHealthPacketsTest {
    @Test
    fun txCommandsMatchVerifiedJADXWireBytes() {
        assertEquals("b2fa", GtsHealthPackets.buildSyncSteps().toHex())
        assertEquals("f7fa", GtsHealthPackets.buildSync24hHeartRate().toHex())
        assertEquals("f701", GtsHealthPackets.buildSet24hHeartRateEnabled(true).toHex())
        assertEquals("f702", GtsHealthPackets.buildSet24hHeartRateEnabled(false).toHex())
        assertEquals("e511", GtsHealthPackets.buildLiveHeartRateCommand(true).toHex())
        assertEquals("e500", GtsHealthPackets.buildLiveHeartRateCommand(false).toHex())
        assertEquals("3101", GtsHealthPackets.buildSyncSleepRem().toHex())
        assertEquals("34fa", GtsHealthPackets.buildSyncSpo2().toHex())
        assertEquals("3411", GtsHealthPackets.buildLiveSpo2Command(true).toHex())
        assertEquals("3400", GtsHealthPackets.buildLiveSpo2Command(false).toHex())
        assertEquals("340301001e", GtsHealthPackets.buildAutoSpo2Command(true, 30).toHex())
        assertEquals("44fa", GtsHealthPackets.buildSyncStressMood().toHex())
        assertEquals("440301003c", GtsHealthPackets.buildAutoStressCommand(true, 60).toHex())
        assertEquals("fdfa", GtsHealthPackets.buildSyncWorkouts().toHex())
        assertEquals("fd110101", GtsHealthPackets.buildWorkoutControl(true, 1).toHex())
        assertEquals("fd000101", GtsHealthPackets.buildWorkoutControl(false, 1).toHex())
    }

    @Test
    fun buildHeartRateAlertsA9SetsMinMaxAndPreservesUnsetFF() {
        val enabled = GtsHealthPackets.buildHeartRateAlertsA9(true, minBpm = 52, maxBpm = 165, stepGoal = 10000)
        assertEquals(19, enabled.size)
        assertEquals(0xA9, enabled[0].toInt() and 0xFF)
        assertEquals(0x00, enabled[1].toInt() and 0xFF)
        assertEquals(0xFF, enabled[2].toInt() and 0xFF) // height untouched
        assertEquals(10000, ((enabled[6].toInt() and 0xFF) shl 24) or ((enabled[7].toInt() and 0xFF) shl 16) or ((enabled[8].toInt() and 0xFF) shl 8) or (enabled[9].toInt() and 0xFF))
        assertEquals(165, enabled[11].toInt() and 0xFF)
        assertEquals(0, enabled[12].toInt() and 0xFF)
        assertEquals(52, enabled[18].toInt() and 0xFF)

        val disabled = GtsHealthPackets.buildHeartRateAlertsA9(false, minBpm = 52, maxBpm = 165)
        assertEquals(0xFE, disabled[11].toInt() and 0xFF)
        assertEquals(0x00, disabled[18].toInt() and 0xFF)
    }

    @Test
    fun parseStepHourlyAndDone() {
        // 2026-11-22 14:00, 1250 steps (0x04E2)
        val frame = byteArrayOf(0xB2.toByte(), 0x07, 0xEA.toByte(), 11, 22, 14, 0x04, 0xE2.toByte())
        val parsed = GtsHealthPackets.parseStepHourly(frame)
        assertNotNull(parsed)
        assertEquals("20261122", parsed!!.dateKey)
        assertEquals(14, parsed.hour)
        assertEquals(1250, parsed.steps)
        assertTrue(parsed.distanceKm > 0.8)
        assertTrue(parsed.calories > 45.0)
        assertTrue(GtsHealthPackets.isStepSyncDone(byteArrayOf(0xB2.toByte(), 0xFD.toByte())))
    }

    @Test
    fun parseHr24hOfflineMatchesJADXTenMinuteSlots() {
        // 2026-11-22 hour=10 -> baseMin=600, idx=6 -> 600-(11*10)=490 (08:10), idx=17 -> 600 (10:00)
        val frame = ByteArray(18)
        frame[0] = 0xF7.toByte()
        frame[1] = 0x07
        frame[2] = 0xEA.toByte()
        frame[3] = 11
        frame[4] = 22
        frame[5] = 10
        frame[6] = 68 // valid at 490
        frame[7] = 0  // invalid ignored
        frame[17] = 82 // valid at 600
        val samples = GtsHealthPackets.parseHr24hOffline(frame)
        assertEquals(2, samples.size)
        assertEquals("20261122", samples[0].dateKey)
        assertEquals(490, samples[0].minuteOfDay)
        assertEquals(68, samples[0].bpm)
        assertEquals(600, samples[1].minuteOfDay)
        assertEquals(82, samples[1].bpm)
    }

    @Test
    fun parseSleepRem3132AccumulatorDecodesDeepLightAwakeRem() {
        val acc = GtsHealthPackets.SleepRemAccumulator()
        // 31 01 07 EA 0B 16 04 (2026-11-22, 4 segments)
        acc.feed(byteArrayOf(0x31, 0x01, 0x07, 0xEA.toByte(), 11, 22, 4))
        // 32 + 4 x 6-byte segments:
        //  23:30 rawStage=1(Deep) dur=90
        //  01:00 rawStage=2(Light) dur=180
        //  04:00 rawStage=4(REM) dur=75
        //  05:15 rawStage=3(Awake) dur=15
        acc.feed(
            byteArrayOf(
                0x32,
                23, 30, 1, 0, 0, 90,
                1, 0, 2, 0, 0, 180.toByte(),
            )
        )
        acc.feed(
            byteArrayOf(
                0x32,
                4, 0, 4, 0, 0, 75,
                5, 15, 3, 0, 0, 15,
            )
        )
        assertFalse(acc.isComplete)
        acc.feed(byteArrayOf(0x31, 0x02))
        assertTrue(acc.isComplete)

        val nights = acc.results()
        assertEquals(1, nights.size)
        val n = nights[0]
        assertEquals("20261122", n.dateKey)
        assertEquals(90, n.deepMin)
        assertEquals(180, n.lightMin)
        assertEquals(75, n.remMin)
        assertEquals(15, n.awakeMin)
        assertEquals(1, n.awakeCount)
        assertEquals(345, n.totalMin) // Deep + Light + REM (excluding awake)
        assertEquals(4, n.segments.size)
    }

    @Test
    fun parseSpo2AndStressOfflinePackets() {
        val spo2Frame = byteArrayOf(0x34, 0xFA.toByte(), 0x07, 0xEA.toByte(), 11, 22, 12, 0x00, 98, 0xFF.toByte(), 97)
        val spo2 = GtsHealthPackets.parseSpo2Offline(spo2Frame)
        assertEquals(2, spo2.size)
        assertEquals(98, spo2[0].spo2)
        assertEquals(97, spo2[1].spo2)

        val stressFrame = byteArrayOf(
            0x44, 0xFA.toByte(), 0x07, 0xEA.toByte(), 11, 22, 14, 0x00,
            1, 42, 30, // valid triplet
            0xFF.toByte(), 0xFF.toByte(), 0xFF.toByte(), // empty triplet
        )
        val stress = GtsHealthPackets.parseStressOffline(stressFrame)
        assertEquals(1, stress.size)
        assertEquals(1, stress[0].mood)
        assertEquals(42, stress[0].stress)
        assertEquals(30, stress[0].fatigue)
    }

    @Test
    fun workoutFdAccumulatorAssemblesCompleteSessionAndHrTrace() {
        val acc = GtsHealthPackets.WorkoutFdAccumulator()
        // Expected count = 1
        acc.feed(byteArrayOf(0xFD.toByte(), 0xFA.toByte(), 0, 0, 0, 0, 0, 0, 0, 1))
        // Serial 0: sportId=1 (Running), 2026-11-22 08:30:00, duration=1800s (0x000708)
        acc.feed(
            byteArrayOf(
                0xFD.toByte(), 0x00, 0x00, 1, 0, 4,
                0x07, 0xEA.toByte(), 11, 22, 8, 30, 0,
                0, 0, 0, 0,
                0x00, 0x07, 0x08,
            )
        )
        // Serial 1: steps=4200 (0x001068), count=0, kcal=310 (0x0136), dist=3.45km, avg=142, max=168, min=112, pace=5:12, iv=1(10s)
        acc.feed(
            byteArrayOf(
                0xFD.toByte(), 0x00, 0x01,
                0x00, 0x10, 0x68,
                0x00, 0x00,
                0x01, 0x36,
                3, 45,
                142.toByte(), 168.toByte(), 112,
                5, 12,
                1,
            )
        )
        // Serial 2: HR trace bytes
        acc.feed(byteArrayOf(0xFD.toByte(), 0x00, 0x02, 118, 134.toByte(), 156.toByte(), 168.toByte()))
        // End of session
        acc.feed(byteArrayOf(0xFD.toByte(), 0xFD.toByte(), 0x01))

        assertTrue(acc.isAllDone())
        val sessions = acc.results()
        assertEquals(1, sessions.size)
        val w = sessions[0]
        assertEquals(1, w.sportId)
        assertEquals(1800, w.durationSec)
        assertEquals(4200, w.steps)
        assertEquals(310, w.calories)
        assertEquals(3.45, w.distanceKm, 0.01)
        assertEquals(142, w.avgHr)
        assertEquals(168, w.maxHr)
        assertEquals(112, w.minHr)
        assertEquals(312, w.paceSec)
        assertEquals(listOf(118, 134, 156, 168), w.hrSamples)
    }

    private fun ByteArray.toHex(): String = joinToString("") { "%02x".format(it) }
}
