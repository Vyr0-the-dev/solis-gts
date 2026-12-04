package com.solis.solis_gts.ble

import java.nio.charset.StandardCharsets
import java.util.Calendar
import java.util.TimeZone
import kotlin.math.min

data class GtsWatchAlarm(
    val id: Int, // 1..5
    val enabled: Boolean,
    val hour: Int, // 0..23
    val minute: Int, // 0..59
    val daysMask: Int, // Sun=1, Mon=2, Tue=4, Wed=8, Thu=16, Fri=32, Sat=64, Everyday=127
    val label: String,
    val shakeCount: Int = 10,
)

/**
 * Verified QCY Watch GTS (`WA22GTSA` / `RH303LDV002985`) Phase 5 Watch Settings TX packet builders.
 * Every opcode and byte offset matches `WriteCommandToBLE.java` & `BandLanguageUtil.java` verbatim.
 */
object GtsSettingsPackets {
    /**
     * `0x51` BLE5 Labeled Alarm Clock packets (`WriteCommandToBLE.syncLabelAlarmClock` + `sendLabelAlarmClockSeciont`).
     * Sent on `56FF/34F1` (`CHAR_UTE_DATA_WRITE`).
     * Empty list returns `[0x51, 0xFC]` (clear all alarms).
     */
    fun buildLabelAlarmPackets(
        alarms: List<GtsWatchAlarm>,
        maxCommLen: Int = 244,
        nowMs: Long = System.currentTimeMillis(),
    ): List<ByteArray> {
        if (alarms.isEmpty()) {
            return listOf(byteArrayOf(0x51, 0xFC.toByte()))
        }

        val capped = alarms.take(5)
        val cal = Calendar.getInstance(TimeZone.getDefault()).apply { timeInMillis = nowMs }
        val year = cal.get(Calendar.YEAR)
        val month = cal.get(Calendar.MONTH) + 1
        val day = cal.get(Calendar.DAY_OF_MONTH)
        val curH = cal.get(Calendar.HOUR_OF_DAY)
        val curM = cal.get(Calendar.MINUTE)
        val curS = cal.get(Calendar.SECOND)

        val rawStream = ArrayList<Byte>()
        for (a in capped) {
            val cleaned = GtsTextCleaner.cleanForWatch(a.label, maxChars = 24)
            val utf16 = cleaned.toByteArray(StandardCharsets.UTF_16BE)
            val labelLen = min(utf16.size, 100)
            rawStream.add(((year ushr 8) and 0xFF).toByte())
            rawStream.add((year and 0xFF).toByte())
            rawStream.add((month and 0xFF).toByte())
            rawStream.add((day and 0xFF).toByte())
            rawStream.add((curH and 0xFF).toByte())
            rawStream.add((curM and 0xFF).toByte())
            rawStream.add((curS and 0xFF).toByte())
            rawStream.add(a.id.coerceIn(1, 5).toByte())
            rawStream.add(if (a.enabled) 1 else 0)
            rawStream.add(a.hour.coerceIn(0, 23).toByte())
            rawStream.add(a.minute.coerceIn(0, 59).toByte())
            rawStream.add((a.daysMask and 0x7F).toByte())
            rawStream.add(a.shakeCount.coerceIn(1, 20).toByte())
            rawStream.add(0x03)
            rawStream.add((labelLen and 0xFF).toByte())
            for (i in 0 until labelLen) {
                rawStream.add(utf16[i])
            }
        }

        val chunkPayloadMax = (maxCommLen - 2).coerceIn(18, 240)
        val packets = ArrayList<ByteArray>()
        var xorCrc = 0
        var offset = 0
        var section = 0
        while (offset < rawStream.size) {
            val take = min(chunkPayloadMax, rawStream.size - offset)
            val pkt = ByteArray(take + 2)
            pkt[0] = 0x51
            pkt[1] = (section and 0xFF).toByte()
            for (i in 0 until take) {
                pkt[i + 2] = rawStream[offset + i]
            }
            for (i in 1 until pkt.size) {
                xorCrc = xorCrc xor (pkt[i].toInt() and 0xFF)
            }
            packets.add(pkt)
            offset += take
            section++
        }
        packets.add(byteArrayOf(0x51, 0xFD.toByte(), (xorCrc and 0xFF).toByte()))
        return packets
    }

    /**
     * `0xD7` Do Not Disturb (`WriteCommandToBLE.sendDisturbToBle`, 7 bytes on `33F1`).
     * `flags = (endCall?8:0) | (muteMsg?4:0) | (muteMotor?2:0)`.
     */
    fun buildDndPacket(
        enabled: Boolean,
        muteMessages: Boolean,
        muteVibration: Boolean,
        fromHour: Int,
        fromMinute: Int,
        toHour: Int,
        toMinute: Int,
    ): ByteArray {
        val flags = (if (enabled && muteMessages) 4 else 0) or (if (enabled && muteVibration) 2 else 0)
        return byteArrayOf(
            0xD7.toByte(),
            flags.toByte(),
            fromHour.coerceIn(0, 23).toByte(),
            fromMinute.coerceIn(0, 59).toByte(),
            toHour.coerceIn(0, 23).toByte(),
            toMinute.coerceIn(0, 59).toByte(),
            if (enabled) 0x01 else 0x00,
        )
    }

    /**
     * `0xD5` Sedentary Reminder (`WriteCommandToBLE.sendSedentaryRemindCommand`, 12 bytes on `33F1`).
     */
    fun buildSedentaryPacket(
        enabled: Boolean,
        intervalMinutes: Int,
        fromHour: Int,
        fromMinute: Int,
        toHour: Int,
        toMinute: Int,
        noDisturbNoon: Boolean,
    ): ByteArray = byteArrayOf(
        0xD5.toByte(),
        if (enabled) 0x01 else 0x00,
        intervalMinutes.coerceIn(30, 180).toByte(),
        0x02,
        0x03,
        0x01,
        0x00,
        fromHour.coerceIn(0, 23).toByte(),
        fromMinute.coerceIn(0, 59).toByte(),
        toHour.coerceIn(0, 23).toByte(),
        toMinute.coerceIn(0, 59).toByte(),
        if (noDisturbNoon) 0x01 else 0x00,
    )

    /**
     * `0xD4` Drink Water Reminder (`WriteCommandToBLE.sendDrinkWaterRemindCommand`, 12 bytes on `33F1`).
     */
    fun buildDrinkWaterPacket(
        enabled: Boolean,
        intervalMinutes: Int,
        fromHour: Int,
        fromMinute: Int,
        toHour: Int,
        toMinute: Int,
        noDisturbNoon: Boolean,
    ): ByteArray = byteArrayOf(
        0xD4.toByte(),
        if (enabled) 0x01 else 0x00,
        intervalMinutes.coerceIn(30, 180).toByte(),
        0x02,
        0x03,
        0x01,
        0x00,
        fromHour.coerceIn(0, 23).toByte(),
        fromMinute.coerceIn(0, 59).toByte(),
        toHour.coerceIn(0, 23).toByte(),
        toMinute.coerceIn(0, 59).toByte(),
        if (noDisturbNoon) 0x01 else 0x00,
    )

    /**
     * `0xA9` Device Parameters (`WriteCommandToBLE.sendDeviceParametersInfoToBLE`, 19 bytes on `33F1`).
     * Unset fields are `0xFF` so untouched watch settings remain intact.
     */
    fun buildDeviceParamsA9(
        screenTimeoutSec: Int? = null,
        raiseToWake: Boolean? = null,
        antiLost: Boolean? = null,
        tempCelsius: Boolean? = null,
        heightCm: Int? = null,
        weightKg: Int? = null,
        age: Int? = null,
        isMale: Boolean? = null,
    ): ByteArray {
        val out = ByteArray(19) { 0xFF.toByte() }
        out[0] = 0xA9.toByte()
        out[1] = 0x00
        if (heightCm != null) {
            out[2] = heightCm.coerceIn(100, 230).toByte()
        }
        if (weightKg != null) {
            val w = weightKg.coerceIn(30, 200)
            out[3] = ((w ushr 8) and 0xFF).toByte()
            out[4] = (w and 0xFF).toByte()
        }
        if (screenTimeoutSec != null) {
            out[5] = screenTimeoutSec.coerceIn(5, 30).toByte()
        }
        if (raiseToWake != null) {
            out[10] = if (raiseToWake) 0x01 else 0x00
        }
        out[12] = 0x00
        if (age != null) {
            out[13] = age.coerceIn(10, 100).toByte()
        }
        if (isMale != null) {
            out[14] = if (isMale) 0x01 else 0x02
        }
        if (antiLost != null) {
            out[15] = if (antiLost) 0x01 else 0x00
        }
        // Firmware cmd_0xA9 (0x020B56BC..0x020B56DC) leaves r8 uninitialized when out[17] is 0xFF and still
        // calls setTempUnit(r8), corrupting the watch into Fahrenheit. Always send explicit 0x01 (°C) or 0x02 (°F).
        out[17] = if (tempCelsius != false) 0x01 else 0x02
        return out
    }

    /**
     * `0xA0` Distance Unit & 12h/24h Clock Format (`WriteCommandToBLE.sendUnitAndHourFormatToBLE`).
     * `b[1]: 1=Metric(km), 2=Imperial(mi)` · `b[2]: 1=24h, 2=12h`.
     */
    fun buildUnitAndClockFormatA0(metric: Boolean, is24Hour: Boolean): ByteArray =
        byteArrayOf(
            0xA0.toByte(),
            if (metric) 0x01 else 0x02,
            if (is24Hour) 0x01 else 0x02,
        )

    /**
     * `0xAF AB <langId>` Watch UI Language (`WriteCommandToBLE.sendBandLanguageNumber`).
     * Verified `BandLanguageUtil.java` IDs: `16=TR`, `2=EN`, `5=DE`, `7=FR`, `6=ES`, `8=IT`, `14=RU`, `10=AR`, `1=CN`.
     */
    fun buildWatchLanguageAF(langId: Int): ByteArray =
        byteArrayOf(0xAF.toByte(), 0xAB.toByte(), (langId and 0xFF).toByte())

    /**
     * `0xDE FF <1=Left|2=Right>` Wrist Wear Preference (`WriteCommandToBLE.controlDialSwitchAandLeftRightHand`).
     */
    fun buildWristHandDE(isLeftHand: Boolean): ByteArray =
        byteArrayOf(0xDE.toByte(), 0xFF.toByte(), if (isLeftHand) 0x01 else 0x02)
}
