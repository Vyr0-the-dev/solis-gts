package com.solis.solis_gts.ble

import org.junit.Assert.assertArrayEquals
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class GtsSmartPacketsTest {

    @Test
    fun turkishAndEmojiCleanerProducesReadableGtsText() {
        val cleaned = GtsTextCleaner.cleanForWatch(
            "Şişli'de görüşürüz ❤️🔥 😂 ğüşıöç",
            enableCleaner = true,
            asciiFoldTurkish = true,
        )
        assertEquals("Sisli'de gorusuruz [Kalp] [Ates] :D gusioc", cleaned)
    }

    @Test
    fun notificationPushChunksMatchC5WireFormat() {
        val packets = GtsSmartPackets.buildNotificationPackets("Hi", GtsSmartPackets.MSG_TYPE_WHATSAPP)
        // [0x07, 0x04, 0x00, 'H', 0x00, 'i'] -> 6 bytes fits in single C5 00 chunk + C5 FD finish
        assertEquals(2, packets.size)
        assertArrayEquals(
            byteArrayOf(0xC5.toByte(), 0x00, 0x07, 0x04, 0x00, 'H'.code.toByte(), 0x00, 'i'.code.toByte()),
            packets[0],
        )
        assertArrayEquals(byteArrayOf(0xC5.toByte(), 0xFD.toByte()), packets[1])
    }

    @Test
    fun sevenDayWeatherEncodesSignedMagnitudeNegativeTempsAndFourPackets() {
        assertEquals((0x80 or 5).toByte(), GtsSmartPackets.encodeSignedTemp(-5))
        assertEquals(22.toByte(), GtsSmartPackets.encodeSignedTemp(22))

        val days = List(7) { i -> GtsWeatherDay(uteCode = 1 + (i % 5), maxTemp = 20 + i, minTemp = -2 + i) }
        val packets = GtsSmartPackets.buildSevenDayWeatherPackets(
            cityName = "Istanbul",
            currentTemp = 22,
            humidity = 48,
            uvIndex = 4,
            days = days,
        )
        assertEquals(4, packets.size)
        // CB FF city
        assertEquals(0xCB.toByte(), packets[0][0])
        assertEquals(0xFF.toByte(), packets[0][1])
        // CB 01 day 1 (21 bytes with hum & UV)
        assertEquals(21, packets[1].size)
        assertEquals(0xCB.toByte(), packets[1][0])
        assertEquals(0x01.toByte(), packets[1][1])
        assertEquals(48.toByte(), packets[1][19])
        assertEquals(4.toByte(), packets[1][20])
        // CB 02 days 2..5 (18 bytes) & CB 03 days 6..7 (10 bytes)
        assertEquals(18, packets[2].size)
        assertEquals(10, packets[3].size)
    }

    @Test
    fun musicMetadataQuickSmsContactsAndSosPacketsMatchDecompiledSdk() {
        val music = GtsSmartPackets.buildMusicMetadataPackets("Midnight Drift", isPlaying = true, volumePercent = 70)
        assertEquals(3, music.size)
        assertEquals(0x3A.toByte(), music[0][0])
        assertEquals(0x01.toByte(), music[0][1])
        assertEquals(0x01.toByte(), music[0][2])
        assertEquals(70.toByte(), music[0][4])
        assertArrayEquals(byteArrayOf(0x3A, 0xFA.toByte()), music[2])

        val sms = GtsSmartPackets.buildQuickSmsPackets(listOf("Toplantidayim", "Seni arayacagim"))
        assertEquals(3, sms.size)
        assertEquals(0x46.toByte(), sms[0][0])
        assertEquals(0xFA.toByte(), sms[0][1])
        assertEquals(2.toByte(), sms[0][2])
        assertEquals(0.toByte(), sms[0][3])
        assertArrayEquals(byteArrayOf(0x46, 0xFD.toByte()), sms[2])

        val contacts = GtsSmartPackets.buildContactsPackets(
            listOf(GtsContactEntry("Ali", "+905551234567")),
            maxCommLen = 244,
        )
        assertEquals(3, contacts.size)
        assertArrayEquals(byteArrayOf(0x37, 0xFA.toByte(), 0x01), contacts[0])
        assertArrayEquals(byteArrayOf(0x37, 0xFC.toByte(), 0xFD.toByte()), contacts[2])

        val sos = GtsSmartPackets.buildSosContactsPackets(
            listOf(GtsContactEntry("Acil", "112")),
            maxCommLen = 244,
        )
        assertEquals(2, sos.size)
        assertEquals(0x37.toByte(), sos[1][0])
        assertEquals(0xAD.toByte(), sos[1][1])
        assertEquals(0xFD.toByte(), sos[1][2])
        assertTrue(sos[1].size == 4)

        // Exact captured Find Watch (`UTEPedManager.findWatch` -> `findBand(2)`) & stop packets
        assertArrayEquals(
            byteArrayOf(0xAB.toByte(), 0x00, 0x00, 0x00, 0x01, 0x02, 0x07, 0x01),
            GtsSmartPackets.buildFindWatchPacket(vibrate = true),
        )
        assertArrayEquals(
            byteArrayOf(0xAB.toByte(), 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00),
            GtsSmartPackets.buildFindWatchPacket(vibrate = false),
        )

        // Incoming call + Quick SMS reply RX/TX (`45 FA`, `C1 04`, `52`)
        val caller = GtsSmartPackets.buildCallerPhoneNumberPacket45("+905551234567")
        assertEquals(0x45, caller[0].toInt() and 0xFF)
        assertEquals(0xFA, caller[1].toInt() and 0xFF)
        assertEquals(13, caller[2].toInt() and 0xFF)
        assertArrayEquals(byteArrayOf(0xC1.toByte(), 0x04), GtsSmartPackets.buildOffHookCommandC1())
        assertArrayEquals(byteArrayOf(0x52, 0x01), GtsSmartPackets.buildEndCallReplySmsStatus52(true))
        assertArrayEquals(byteArrayOf(0x52, 0xFE.toByte()), GtsSmartPackets.buildSmsReplyResult52(true))
        assertArrayEquals(byteArrayOf(0x52, 0xFF.toByte()), GtsSmartPackets.buildSmsReplyResult52(false))

        val phone = "+905551112233".toByteArray(Charsets.US_ASCII)
        val body = "Yoldayim".toByteArray(Charsets.UTF_8)
        val rx52 = byteArrayOf(0x52, phone.size.toByte()) + phone + byteArrayOf(body.size.toByte()) + body
        assertEquals("+905551112233" to "Yoldayim", GtsSmartPackets.parseWatchQuickSmsReply52(rx52))
    }
}
