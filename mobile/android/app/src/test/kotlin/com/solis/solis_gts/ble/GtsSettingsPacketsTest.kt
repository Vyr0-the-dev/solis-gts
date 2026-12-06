package com.solis.solis_gts.ble

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class GtsSettingsPacketsTest {
    @Test
    fun buildLabelAlarmPacketsProducesValidChunked51WithXorCrcAndClear() {
        val clear = GtsSettingsPackets.buildLabelAlarmPackets(emptyList())
        assertEquals(1, clear.size)
        assertEquals("51fc", clear[0].toHex())

        val pkts = GtsSettingsPackets.buildLabelAlarmPackets(
            listOf(
                GtsWatchAlarm(id = 1, enabled = true, hour = 7, minute = 30, daysMask = 0x3E, label = "Sabah"),
                GtsWatchAlarm(id = 2, enabled = false, hour = 21, minute = 0, daysMask = 0x7F, label = "Ilac"),
            ),
            maxCommLen = 244,
        )
        assertEquals(2, pkts.size) // 1 data packet + 1 FD finish packet
        assertEquals(0x51, pkts[0][0].toInt() and 0xFF)
        assertEquals(0x00, pkts[0][1].toInt() and 0xFF)
        assertEquals(0x51, pkts[1][0].toInt() and 0xFF)
        assertEquals(0xFD, pkts[1][1].toInt() and 0xFF)

        var expectedCrc = 0
        for (i in 1 until pkts[0].size) {
            expectedCrc = expectedCrc xor (pkts[0][i].toInt() and 0xFF)
        }
        assertEquals(expectedCrc, pkts[1][2].toInt() and 0xFF)
    }

    @Test
    fun buildDndSedentaryWaterAndSystemPacketsMatchJADX() {
        val dnd = GtsSettingsPackets.buildDndPacket(true, muteMessages = true, muteVibration = true, 22, 30, 7, 0)
        assertEquals("d706161e070001", dnd.toHex())

        val sed = GtsSettingsPackets.buildSedentaryPacket(true, 60, 9, 0, 18, 30, noDisturbNoon = true)
        assertEquals(12, sed.size)
        assertEquals("d3013c020301000900121e01", sed.toHex())

        val alarm = GtsSettingsPackets.buildClassicAlarmPacketAB(
            GtsWatchAlarm(id = 1, enabled = true, hour = 7, minute = 30, daysMask = 0x3E, label = "Sabah"),
        )
        assertEquals("ab3e071e020a020001", alarm.toHex())
        assertEquals("ab7f07000000000002", GtsSettingsPackets.buildClassicAlarmPacketAB(
            GtsWatchAlarm(id = 2, enabled = false, hour = 7, minute = 0, daysMask = 0x7F, label = ""),
        ).toHex())

        assertEquals("3f0301012c", GtsSettingsPackets.buildTodayTarget3F(3, 300, true).toHex())
        assertEquals("3f040100001f40", GtsSettingsPackets.buildTodayTarget3F(4, 8000, true).toHex())
        assertEquals("3f050100001388", GtsSettingsPackets.buildTodayTarget3F(5, 5000, true).toHex())
        assertEquals("290107ea0c01051c", GtsSettingsPackets.buildMenstrualCycle29(true, "20261201", 5, 28).toHex())
        assertEquals("380102005d15755f", GtsSettingsPackets.buildQueryBt3State38().toHex())
        assertEquals("380201", GtsSettingsPackets.buildSetBt3Enabled38(true).toHex())
        assertEquals("380200", GtsSettingsPackets.buildSetBt3Enabled38(false).toHex())

        val water = GtsSettingsPackets.buildDrinkWaterPacket(true, 90, 8, 0, 21, 0, noDisturbNoon = false)
        assertEquals(12, water.size)
        assertEquals("d4015a020301000800150000", water.toHex())

        val a9 = GtsSettingsPackets.buildDeviceParamsA9(
            screenTimeoutSec = 15,
            raiseToWake = true,
            antiLost = true,
            tempCelsius = true,
        )
        assertEquals(19, a9.size)
        assertEquals(0xA9, a9[0].toInt() and 0xFF)
        assertEquals(15, a9[5].toInt() and 0xFF)
        assertEquals(1, a9[10].toInt() and 0xFF)
        assertEquals(1, a9[15].toInt() and 0xFF)
        assertEquals(1, a9[17].toInt() and 0xFF)

        assertEquals("a00101", GtsSettingsPackets.buildUnitAndClockFormatA0(metric = true, is24Hour = true).toHex())
        assertEquals("a00202", GtsSettingsPackets.buildUnitAndClockFormatA0(metric = false, is24Hour = false).toHex())
        assertEquals("afab10", GtsSettingsPackets.buildWatchLanguageAF(16).toHex()) // Turkish = 16
        assertEquals("afab02", GtsSettingsPackets.buildWatchLanguageAF(2).toHex())  // English = 2
        assertEquals("deff01", GtsSettingsPackets.buildWristHandDE(isLeftHand = true).toHex())
        assertEquals("deff02", GtsSettingsPackets.buildWristHandDE(isLeftHand = false).toHex())
        assertTrue(a9[11].toInt() and 0xFF == 0xFF) // HR alerts left untouched
        // Null tempCelsius must still write 0x01 (°C), never 0xFF (avoids firmware 0x020B56BC uninit-r8 °F bug)
        assertEquals(1, GtsSettingsPackets.buildDeviceParamsA9(screenTimeoutSec = 10)[17].toInt() and 0xFF)
        assertEquals("260603", GtsSettingsPackets.buildSetActiveWatchFace26(3).toHex())
        assertEquals("260500", GtsSettingsPackets.buildQueryActiveWatchFace26(0).toHex())
        assertEquals("d10d4b", GtsSmartPackets.buildMusicVolumeLevelPacketD1(75).toHex())
        assertEquals("d10e64", GtsSmartPackets.buildMusicVolumeMaxPacketD1(100).toHex())
    }

    private fun ByteArray.toHex(): String = joinToString("") { "%02x".format(it) }
}
