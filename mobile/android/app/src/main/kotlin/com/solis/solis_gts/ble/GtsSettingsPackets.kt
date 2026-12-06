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
     * `0xAB` Classic Watch Alarm packet (`WriteCommandToBLE.sendToSetAlarmCommand`, 9 bytes on `33F1`).
     * Verified active in RH303LDV002985 firmware (`0x020B576E`).
     */
    fun buildClassicAlarmPacketAB(alarm: GtsWatchAlarm): ByteArray {
        val rawMask = alarm.daysMask and 0x7F
        val mask = if (rawMask == 0) 0x3E else rawMask
        val slot = alarm.id.coerceIn(1, 5)
        val out = ByteArray(9)
        out[0] = 0xAB.toByte()
        out[1] = mask.toByte()
        out[2] = alarm.hour.coerceIn(0, 23).toByte()
        out[3] = alarm.minute.coerceIn(0, 59).toByte()
        if (alarm.enabled) {
            out[4] = 0x02
            out[5] = alarm.shakeCount.coerceIn(1, 20).toByte()
            out[6] = 0x02
        } else {
            out[4] = 0x00
            out[5] = 0x00
            out[6] = 0x00
        }
        out[7] = 0x00
        out[8] = slot.toByte()
        return out
    }

    /**
     * `0xD3` Sedentary Reminder (`WriteCommandToBLE.sendSedentaryRemindCommand`, 12 bytes on `33F1`).
     * Verified in firmware (`0x020B5DFE`) and official QCY snoop (`D3 00 3C 02 03 01 00 09 00 15 00 01`).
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
        0xD3.toByte(),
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
     * `0x3F` Daily Activity Targets (`WriteCommandToBLE.sendTodayTargetCommand`, on `33F1`).
     * `type`: 1=standing(u16), 2=exerciseMin(u16), 3=caloriesKcal(u16), 4=steps(u32), 5=distanceMeters(u32).
     */
    fun buildTodayTarget3F(type: Int, value: Int, enabled: Boolean = true): ByteArray {
        val enByte: Byte = if (enabled) 0x01 else 0x00
        val v = value.coerceAtLeast(0)
        return when (type) {
            4, 5 -> byteArrayOf(
                0x3F,
                type.toByte(),
                enByte,
                ((v ushr 24) and 0xFF).toByte(),
                ((v ushr 16) and 0xFF).toByte(),
                ((v ushr 8) and 0xFF).toByte(),
                (v and 0xFF).toByte(),
            )
            else -> byteArrayOf(
                0x3F,
                type.coerceIn(1, 3).toByte(),
                enByte,
                ((v ushr 8) and 0xFF).toByte(),
                (v and 0xFF).toByte(),
            )
        }
    }

    /**
     * `0x29` Women's Health / Menstrual Cycle (`WriteCommandToBLE.setPhysiologicalPeriod`, 8 bytes on `33F1`).
     * `startDateYYYYMMDD`: 8-digit string e.g. `"20261201"`.
     */
    fun buildMenstrualCycle29(
        enabled: Boolean,
        startDateYYYYMMDD: String,
        periodDays: Int,
        cycleDays: Int,
    ): ByteArray {
        val digits = startDateYYYYMMDD.filter { it.isDigit() }
        val year = digits.take(4).toIntOrNull()?.coerceIn(2020, 2099) ?: 2026
        val month = digits.drop(4).take(2).toIntOrNull()?.coerceIn(1, 12) ?: 1
        val day = digits.drop(6).take(2).toIntOrNull()?.coerceIn(1, 31) ?: 1
        return byteArrayOf(
            0x29,
            if (enabled) 0x01 else 0x00,
            ((year ushr 8) and 0xFF).toByte(),
            (year and 0xFF).toByte(),
            month.toByte(),
            day.toByte(),
            periodDays.coerceIn(2, 15).toByte(),
            cycleDays.coerceIn(15, 60).toByte(),
        )
    }

    /**
     * `0x38 01 02 00 <rand4>` Query BT 3.0 Dual-Mode Calling state & Classic BT MAC (`34F1`).
     */
    fun buildQueryBt3State38(random4: ByteArray = byteArrayOf(0x5D, 0x15, 0x75, 0x5F)): ByteArray {
        val out = ByteArray(8)
        out[0] = 0x38
        out[1] = 0x01
        out[2] = 0x02
        out[3] = 0x00
        for (i in 0 until min(4, random4.size)) {
            out[4 + i] = random4[i]
        }
        return out
    }

    /**
     * `0x38 02 <01|00>` Toggle BT 3.0 Dual-Mode Calling on watch (`34F1`).
     */
    fun buildSetBt3Enabled38(enabled: Boolean): ByteArray =
        byteArrayOf(0x38, 0x02, if (enabled) 0x01 else 0x00)

    /**
     * `0xD2 <01=enable|02=disable> <mask>` Notification app-filter bitmask (`33F1`, FW `0x020B5DA8`).
     */
    fun buildNotifMaskD2(enable: Boolean, maskBytes: ByteArray): ByteArray {
        val out = ByteArray(2 + maskBytes.size)
        out[0] = 0xD2.toByte()
        out[1] = if (enable) 0x01 else 0x02
        System.arraycopy(maskBytes, 0, out, 2, maskBytes.size)
        return out
    }

    /**
     * `0xD4` Drink Water Reminder (note: stub `bx lr` in RH303LDV002985 FW `0x020B6B98`; kept for API compatibility).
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
     * `0x26 06 <slotIndex>` Switch active watchface slot on watch (`WriteCommandToBLE.setWhichWatchFace`, `33F1`).
     */
    fun buildSetActiveWatchFace26(slotIndex: Int): ByteArray =
        byteArrayOf(0x26, 0x06, slotIndex.coerceIn(1, 20).toByte())

    /**
     * `0x26 05 <slotIndex>` Query active watchface slot info (`WriteCommandToBLE.queryWhichWatchFaceInfo`, `33F1`).
     */
    fun buildQueryActiveWatchFace26(slotIndex: Int = 0): ByteArray =
        byteArrayOf(0x26, 0x05, slotIndex.coerceIn(0, 20).toByte())

    /**
     * `0xDE FF <1=Left|2=Right>` Wrist Wear Preference (`WriteCommandToBLE.controlDialSwitchAandLeftRightHand`).
     */
    fun buildWristHandDE(isLeftHand: Boolean): ByteArray =
        byteArrayOf(0xDE.toByte(), 0xFF.toByte(), if (isLeftHand) 0x01 else 0x02)
}
