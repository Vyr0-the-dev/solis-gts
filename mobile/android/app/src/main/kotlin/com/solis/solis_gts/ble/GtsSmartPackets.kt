package com.solis.solis_gts.ble

import kotlin.math.abs
import kotlin.math.min

data class GtsWeatherDay(
    val uteCode: Int,
    val maxTemp: Int,
    val minTemp: Int,
)

data class GtsContactEntry(
    val name: String,
    val phone: String,
)

/**
 * Verified wire-format packet builders matching decompiled `WriteCommandToBLE.java`
 * for QCY Watch GTS (`WA22GTSA` / `RH303LDV002985`).
 */
object GtsSmartPackets {

    // Verified GlobalVariable.java messageType IDs
    const val MSG_TYPE_CALL = 0
    const val MSG_TYPE_QQ = 1
    const val MSG_TYPE_WECHAT = 2
    const val MSG_TYPE_SMS = 3
    const val MSG_TYPE_OTHER = 4
    const val MSG_TYPE_FACEBOOK = 5
    const val MSG_TYPE_TWITTER = 6
    const val MSG_TYPE_WHATSAPP = 7
    const val MSG_TYPE_SKYPE = 8
    const val MSG_TYPE_MESSENGER = 9
    const val MSG_TYPE_INSTAGRAM = 13
    const val MSG_TYPE_GMAIL = 19
    const val MSG_TYPE_TELEGRAM = 24
    const val MSG_TYPE_WHATSAPP_BUSINESS = 52

    /**
     * Builds the `0xC5` chunked text push sequence (`sendTextToBle` + `sendTextSectionKey`)
     * terminated by `C5 FD` for `33F1`.
     */
    fun buildNotificationPackets(text: String, messageType: Int): List<ByteArray> {
        val unicodeBytes = GtsTextCleaner.encodeUtf16Be(text, maxBytes = 240)
        if (unicodeBytes.isEmpty()) return emptyList()

        // GBUtils.hexStringToBytess: [msgType, unicodeLen, ...unicodeBytes]
        val framed = ByteArray(unicodeBytes.size + 2)
        framed[0] = (messageType and 0xFF).toByte()
        framed[1] = (unicodeBytes.size and 0xFF).toByte()
        System.arraycopy(unicodeBytes, 0, framed, 2, unicodeBytes.size)

        val chunks = ArrayList<ByteArray>()
        var section = 0
        var offset = 0
        while (offset < framed.size) {
            val len = min(18, framed.size - offset)
            val pkt = ByteArray(2 + len)
            pkt[0] = 0xC5.toByte()
            pkt[1] = (section and 0xFF).toByte()
            System.arraycopy(framed, offset, pkt, 2, len)
            chunks.add(pkt)
            offset += len
            section++
        }
        chunks.add(byteArrayOf(0xC5.toByte(), 0xFD.toByte()))
        return chunks
    }

    /**
     * Signed-magnitude temperature encoding matching `WriteCommandToBLE.utedaydo(int)`.
     */
    fun encodeSignedTemp(tempC: Int): Byte {
        val clamped = tempC.coerceIn(-99, 99)
        return (if (clamped < 0) (abs(clamped) or 0x80) else clamped).toByte()
    }

    /**
     * Builds `CB FF` city name + `CB 01` (today 21B with humidity/UV) + `CB 02` (days 2..5)
     * + `CB 03` (days 6..7) for `34F1` (`list6 & 0x800 = ON` on WA22GTSA).
     */
    fun buildSevenDayWeatherPackets(
        cityName: String,
        currentTemp: Int,
        humidity: Int,
        uvIndex: Int,
        days: List<GtsWeatherDay>,
        pm25: Int = 18,
        aqi: Int = 35,
    ): List<ByteArray> {
        require(days.isNotEmpty()) { "At least 1 weather day is required" }
        val paddedDays = List(7) { idx -> days[min(idx, days.lastIndex)] }
        val cleanCity = GtsTextCleaner.cleanForWatch(cityName, enableCleaner = true, asciiFoldTurkish = false, maxChars = 40)
        val packets = ArrayList<ByteArray>(4)

        // 1. City name UTF-8: CB FF <len> <utf8>
        if (cleanCity.isNotEmpty()) {
            val cityUtf8 = cleanCity.toByteArray(Charsets.UTF_8)
            val len = min(cityUtf8.size, 100)
            val cityPkt = ByteArray(3 + len)
            cityPkt[0] = 0xCB.toByte()
            cityPkt[1] = 0xFF.toByte()
            cityPkt[2] = (len and 0xFF).toByte()
            System.arraycopy(cityUtf8, 0, cityPkt, 3, len)
            packets.add(cityPkt)
        }

        // 2. Day 1 (21 bytes: CB 01 ...)
        val d0 = paddedDays[0]
        val day1 = ByteArray(21)
        day1[0] = 0xCB.toByte()
        day1[1] = 0x01
        day1[2] = (d0.uteCode and 0xFF).toByte()
        day1[3] = 0x00
        day1[4] = encodeSignedTemp(currentTemp)
        day1[5] = encodeSignedTemp(d0.maxTemp)
        day1[6] = encodeSignedTemp(d0.minTemp)
        day1[7] = ((pm25 shr 8) and 0xFF).toByte()
        day1[8] = (pm25 and 0xFF).toByte()
        day1[9] = ((aqi shr 8) and 0xFF).toByte()
        day1[10] = (aqi and 0xFF).toByte()
        val asciiCity = GtsTextCleaner.cleanForWatch(cityName, enableCleaner = true, asciiFoldTurkish = true, maxChars = 8)
            .toByteArray(Charsets.US_ASCII)
        for (i in 0 until min(asciiCity.size, 8)) {
            day1[11 + i] = asciiCity[i]
        }
        day1[19] = (humidity.coerceIn(0, 100) and 0xFF).toByte()
        day1[20] = (uvIndex.coerceIn(0, 15) and 0xFF).toByte()
        packets.add(day1)

        // 3. Days 2..5 (18 bytes: CB 02 ...)
        val day2to5 = ByteArray(18)
        day2to5[0] = 0xCB.toByte()
        day2to5[1] = 0x02
        for (i in 0 until 4) {
            val d = paddedDays[i + 1]
            val off = 2 + i * 4
            day2to5[off] = (d.uteCode and 0xFF).toByte()
            day2to5[off + 1] = 0x00
            day2to5[off + 2] = encodeSignedTemp(d.maxTemp)
            day2to5[off + 3] = encodeSignedTemp(d.minTemp)
        }
        packets.add(day2to5)

        // 4. Days 6..7 (10 bytes: CB 03 ...)
        val day6to7 = ByteArray(10)
        day6to7[0] = 0xCB.toByte()
        day6to7[1] = 0x03
        for (i in 0 until 2) {
            val d = paddedDays[i + 5]
            val off = 2 + i * 4
            day6to7[off] = (d.uteCode and 0xFF).toByte()
            day6to7[off + 1] = 0x00
            day6to7[off + 2] = encodeSignedTemp(d.maxTemp)
            day6to7[off + 3] = encodeSignedTemp(d.minTemp)
        }
        packets.add(day6to7)

        return packets
    }

    /**
     * Builds the `0x3A` song metadata + play status sequence (`sendSongInformationToBle`)
     * for `34F1`: `3A 01` status -> `3A 06` UTF-8 title (<=52 B) -> `3A FA` end.
     */
    fun buildMusicMetadataPackets(
        titleAndArtist: String,
        isPlaying: Boolean,
        volumePercent: Int,
        durationSeconds: Int = -1,
        positionSeconds: Int = -1,
    ): List<ByteArray> {
        val packets = ArrayList<ByteArray>(3)

        val status = ByteArray(13)
        status[0] = 0x3A
        status[1] = 0x01
        status[2] = if (isPlaying) 0x01 else 0x02
        status[3] = 0xFF.toByte()
        status[4] = (volumePercent.coerceIn(0, 100) and 0xFF).toByte()
        writeBeIntOrFF(status, 5, durationSeconds)
        writeBeIntOrFF(status, 9, positionSeconds)
        packets.add(status)

        val cleanTitle = GtsTextCleaner.cleanForWatch(
            titleAndArtist,
            enableCleaner = true,
            asciiFoldTurkish = true,
            maxChars = 50,
        )
        if (cleanTitle.isNotEmpty()) {
            val utf8 = cleanTitle.toByteArray(Charsets.UTF_8)
            val len = min(utf8.size, 52)
            val titlePkt = ByteArray(3 + len)
            titlePkt[0] = 0x3A
            titlePkt[1] = 0x06
            titlePkt[2] = (len and 0xFF).toByte()
            System.arraycopy(utf8, 0, titlePkt, 3, len)
            packets.add(titlePkt)
        }

        packets.add(byteArrayOf(0x3A, 0xFA.toByte()))
        return packets
    }

    fun buildMusicControlStatePacket(isPlaying: Boolean): ByteArray =
        byteArrayOf(0xD1.toByte(), 0x0C, if (isPlaying) 0x01 else 0x02)

    /** `D1 0D <vol>` current phone media volume (`WriteCommandToBLE.controlBandMusicVolume(vol, 0)`). */
    fun buildMusicVolumeLevelPacketD1(currentVolume: Int): ByteArray =
        byteArrayOf(0xD1.toByte(), 0x0D, currentVolume.coerceIn(0, 100).toByte())

    /** `D1 0E <maxVol>` phone media max volume scale (`WriteCommandToBLE.controlBandMusicVolume(maxVol, 1)`). */
    fun buildMusicVolumeMaxPacketD1(maxVolume: Int): ByteArray =
        byteArrayOf(0xD1.toByte(), 0x0E, maxVolume.coerceIn(1, 100).toByte())

    fun buildCameraModePacket(open: Boolean): ByteArray =
        byteArrayOf(0xC4.toByte(), if (open) 0x01 else 0x03)

    fun buildFindWatchPacket(vibrate: Boolean = true): ByteArray =
        if (vibrate) {
            // Exact verified UTEPedManager.findWatch() -> findBand(2) captured in official snoop
            byteArrayOf(0xAB.toByte(), 0x00, 0x00, 0x00, 0x01, 0x02, 0x07, 0x01)
        } else {
            // Exact verified WriteCommandToBLE.sendStopVibrationCommand()
            byteArrayOf(0xAB.toByte(), 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00)
        }

    fun buildEnableFindPhoneModePacket(enabled: Boolean = true): ByteArray =
        byteArrayOf(0xD1.toByte(), 0x0A, if (enabled) 0x01 else 0x00)

    /**
     * `45 FA <len> <asciiPhone>` sent on `34F1` when a phone call rings (verified in QCY snoop `btsnoop_full.txt`).
     */
    fun buildCallerPhoneNumberPacket45(phoneNumber: String): ByteArray {
        val clean = phoneNumber.filter { it.isDigit() || it == '+' || it == '*' || it == '#' }.take(32)
        val ascii = clean.toByteArray(Charsets.US_ASCII)
        val out = ByteArray(3 + ascii.size)
        out[0] = 0x45
        out[1] = 0xFA.toByte()
        out[2] = (ascii.size and 0xFF).toByte()
        System.arraycopy(ascii, 0, out, 3, ascii.size)
        return out
    }

    /**
     * `AB 00 00 00 01 <shakeCount> 02 01` incoming call alert (`WriteCommandToBLE.sendIncallCommand`).
     */
    fun buildIncomingCallVibratePacketAB(shakeCount: Int = 5): ByteArray =
        byteArrayOf(0xAB.toByte(), 0x00, 0x00, 0x00, 0x01, shakeCount.coerceIn(1, 20).toByte(), 0x02, 0x01)

    /**
     * `C1 04` call off-hook / hangup (`WriteCommandToBLE.sendOffHookCommand`, verified in QCY snoop).
     */
    fun buildOffHookCommandC1(): ByteArray = byteArrayOf(0xC1.toByte(), 0x04)

    /**
     * `D1 12 <02=mute|01=unmute>` call mute state (`WriteCommandToBLE.setMuteCallMode`).
     */
    fun buildMuteCallModeD1(muted: Boolean): ByteArray =
        byteArrayOf(0xD1.toByte(), 0x12, if (muted) 0x02 else 0x01)

    /**
     * `52 <01|00>` enable/disable end-call quick SMS reply on watch (`WriteCommandToBLE.sendEndCallReplySmsStatus`).
     */
    fun buildEndCallReplySmsStatus52(enabled: Boolean): ByteArray =
        byteArrayOf(0x52, if (enabled) 0x01 else 0x00)

    /**
     * `52 <FE=ok|FF=fail>` report quick SMS send outcome back to watch (`WriteCommandToBLE.sendSmsWhetherSuccessfully`).
     */
    fun buildSmsReplyResult52(success: Boolean): ByteArray =
        byteArrayOf(0x52, if (success) 0xFE.toByte() else 0xFF.toByte())

    /**
     * Parses watch-initiated Quick SMS Reply trigger (`0x52 <phoneLen> <asciiPhone> <msgLen> <utf8Msg>`)
     * matching `BluetoothLeService.java:4574`. Returns `(phoneNumber, smsContent)` or `null`.
     */
    fun parseWatchQuickSmsReply52(frame: ByteArray): Pair<String, String>? {
        if (frame.size < 4 || (frame[0].toInt() and 0xFF) != 0x52) return null
        if ((frame[2].toInt() and 0xFF) == 0xFD) return null
        val phoneLen = frame[1].toInt() and 0xFF
        if (phoneLen <= 0 || phoneLen + 3 > frame.size) return null
        val msgLen = frame[phoneLen + 2].toInt() and 0xFF
        if (msgLen <= 0 || phoneLen + 3 + msgLen > frame.size) return null
        val phone = String(frame, 2, phoneLen, Charsets.US_ASCII).trim()
        val msg = String(frame, phoneLen + 3, msgLen, Charsets.UTF_8).trim()
        if (phone.isEmpty() || msg.isEmpty()) return null
        return phone to msg
    }

    /**
     * Builds the verified 99-contact phonebook sync sequence (`37 FA` start -> `37 FB` batches -> `37 FC FD` end).
     */
    fun buildContactsPackets(
        contacts: List<GtsContactEntry>,
        maxCommLen: Int = GtsProtocolConstants.DEFAULT_MAX_COMM_LEN,
    ): List<ByteArray> {
        val capped = contacts.take(99)
        if (capped.isEmpty()) return listOf(byteArrayOf(0x37, 0xFA.toByte(), 0x00), byteArrayOf(0x37, 0xFC.toByte(), 0xFD.toByte()))

        val packets = ArrayList<ByteArray>()
        packets.add(byteArrayOf(0x37, 0xFA.toByte(), (capped.size and 0xFF).toByte()))

        val commLen = maxCommLen.coerceIn(64, 244)
        val perContactSlot = 59 // Matches WriteCommandToBLE.sendSectionContacts (15 phone + 20 UTF16 name + 4 hdr)
        val perPacket = ((commLen - 3) / perContactSlot).coerceAtLeast(1)

        var idx = 0
        while (idx < capped.size) {
            val batchCount = min(perPacket, capped.size - idx)
            val pkt = ByteArray(commLen)
            pkt[0] = 0x37
            pkt[1] = 0xFB.toByte()
            pkt[2] = (batchCount and 0xFF).toByte()
            var cursor = 3
            for (k in 0 until batchCount) {
                val c = capped[idx + k]
                val phoneBytes = GtsTextCleaner.encodeContactPhone(c.phone)
                val cleanName = GtsTextCleaner.cleanForWatch(c.name, enableCleaner = true, asciiFoldTurkish = true, maxChars = 16)
                val nameBytes = GtsTextCleaner.encodeUtf16Be(cleanName, maxBytes = 32)
                if (cursor + 4 + phoneBytes.size + nameBytes.size > pkt.size) break
                pkt[cursor] = 0x37
                pkt[cursor + 1] = 0xFB.toByte()
                pkt[cursor + 2] = (phoneBytes.size and 0xFF).toByte()
                pkt[cursor + 3] = (nameBytes.size and 0xFF).toByte()
                cursor += 4
                System.arraycopy(phoneBytes, 0, pkt, cursor, phoneBytes.size)
                cursor += phoneBytes.size
                System.arraycopy(nameBytes, 0, pkt, cursor, nameBytes.size)
                cursor += nameBytes.size
            }
            packets.add(pkt)
            idx += batchCount
        }

        packets.add(byteArrayOf(0x37, 0xFC.toByte(), 0xFD.toByte()))
        return packets
    }

    /**
     * Builds Emergency SOS contacts sync (`37 AC` batches + XOR CRC -> `37 AD FD <crc>`, or `37 AE` clear).
     */
    fun buildSosContactsPackets(
        contacts: List<GtsContactEntry>,
        maxCommLen: Int = GtsProtocolConstants.DEFAULT_MAX_COMM_LEN,
    ): List<ByteArray> {
        val capped = contacts.take(5)
        if (capped.isEmpty()) return listOf(byteArrayOf(0x37, 0xAE.toByte()))

        val commLen = maxCommLen.coerceIn(64, 244)
        val perPacket = ((commLen - 3) / 59).coerceAtLeast(1)
        val packets = ArrayList<ByteArray>()
        var xorCrc = 0

        var idx = 0
        while (idx < capped.size) {
            val batchCount = min(perPacket, capped.size - idx)
            val pkt = ByteArray(commLen)
            pkt[0] = 0x37
            pkt[1] = 0xAC.toByte()
            pkt[2] = (batchCount and 0xFF).toByte()
            var cursor = 3
            for (k in 0 until batchCount) {
                val c = capped[idx + k]
                val phoneBytes = GtsTextCleaner.encodeContactPhone(c.phone)
                val cleanName = GtsTextCleaner.cleanForWatch(c.name, enableCleaner = true, asciiFoldTurkish = true, maxChars = 16)
                val nameBytes = GtsTextCleaner.encodeUtf16Be(cleanName, maxBytes = 32)
                if (cursor + 4 + phoneBytes.size + nameBytes.size > pkt.size) break
                pkt[cursor] = 0x37
                pkt[cursor + 1] = 0xAC.toByte()
                pkt[cursor + 2] = (phoneBytes.size and 0xFF).toByte()
                pkt[cursor + 3] = (nameBytes.size and 0xFF).toByte()
                cursor += 4
                System.arraycopy(phoneBytes, 0, pkt, cursor, phoneBytes.size)
                cursor += phoneBytes.size
                System.arraycopy(nameBytes, 0, pkt, cursor, nameBytes.size)
                cursor += nameBytes.size
            }
            for (b in 2 until pkt.size) {
                xorCrc = xorCrc xor (pkt[b].toInt() and 0xFF)
            }
            packets.add(pkt)
            idx += batchCount
        }

        packets.add(byteArrayOf(0x37, 0xAD.toByte(), 0xFD.toByte(), (xorCrc and 0xFF).toByte()))
        return packets
    }

    /**
     * Builds Quick SMS Reply templates (`46 FA <total> <idx> <len> <utf8<=90>` -> `46 FD`, or `46 FB` clear).
     */
    fun buildQuickSmsPackets(templates: List<String>): List<ByteArray> {
        val cleaned = templates
            .map { GtsTextCleaner.cleanForWatch(it, enableCleaner = true, asciiFoldTurkish = false, maxChars = 70) }
            .filter { it.isNotEmpty() }
            .take(5)
        if (cleaned.isEmpty()) return listOf(byteArrayOf(0x46, 0xFB.toByte()))

        val packets = ArrayList<ByteArray>(cleaned.size + 1)
        for ((index, text) in cleaned.withIndex()) {
            val utf8 = text.toByteArray(Charsets.UTF_8)
            val len = min(utf8.size, 90)
            val pkt = ByteArray(5 + len)
            pkt[0] = 0x46
            pkt[1] = 0xFA.toByte()
            pkt[2] = (cleaned.size and 0xFF).toByte()
            pkt[3] = (index and 0xFF).toByte()
            pkt[4] = (len and 0xFF).toByte()
            System.arraycopy(utf8, 0, pkt, 5, len)
            packets.add(pkt)
        }
        packets.add(byteArrayOf(0x46, 0xFD.toByte()))
        return packets
    }

    private fun writeBeIntOrFF(target: ByteArray, offset: Int, value: Int) {
        if (value < 0) {
            target[offset] = 0xFF.toByte()
            target[offset + 1] = 0xFF.toByte()
            target[offset + 2] = 0xFF.toByte()
            target[offset + 3] = 0xFF.toByte()
        } else {
            target[offset] = ((value shr 24) and 0xFF).toByte()
            target[offset + 1] = ((value shr 16) and 0xFF).toByte()
            target[offset + 2] = ((value shr 8) and 0xFF).toByte()
            target[offset + 3] = (value and 0xFF).toByte()
        }
    }
}
