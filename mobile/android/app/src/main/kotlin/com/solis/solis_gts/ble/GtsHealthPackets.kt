package com.solis.solis_gts.ble

import java.text.SimpleDateFormat
import java.util.Calendar
import java.util.Locale
import java.util.TimeZone

data class GtsStepHourly(
    val dateKey: String,
    val hour: Int,
    val steps: Int,
    val calories: Double,
    val distanceKm: Double,
) {
    fun toMap(): Map<String, Any?> = mapOf(
        "dateKey" to dateKey,
        "hour" to hour,
        "steps" to steps,
        "calories" to calories,
        "distanceKm" to distanceKm,
    )
}

data class GtsHrSample(
    val dateKey: String,
    val minuteOfDay: Int,
    val bpm: Int,
) {
    fun toMap(): Map<String, Any?> = mapOf(
        "dateKey" to dateKey,
        "minuteOfDay" to minuteOfDay,
        "bpm" to bpm,
    )
}

data class GtsSleepSegment(
    val startMin: Int,
    val endMin: Int,
    val durationMin: Int,
    val stage: Int, // 0=Deep, 1=Light, 2=Awake, 3=REM
) {
    fun toMap(): Map<String, Any?> = mapOf(
        "startMin" to startMin,
        "endMin" to endMin,
        "durationMin" to durationMin,
        "stage" to stage,
    )
}

data class GtsSleepNight(
    val dateKey: String,
    val totalMin: Int,
    val deepMin: Int,
    val lightMin: Int,
    val remMin: Int,
    val awakeMin: Int,
    val awakeCount: Int,
    val segments: List<GtsSleepSegment>,
) {
    fun toMap(): Map<String, Any?> = mapOf(
        "dateKey" to dateKey,
        "totalMin" to totalMin,
        "deepMin" to deepMin,
        "lightMin" to lightMin,
        "remMin" to remMin,
        "awakeMin" to awakeMin,
        "awakeCount" to awakeCount,
        "segments" to segments.map { it.toMap() },
    )
}

data class GtsSpo2Sample(
    val dateKey: String,
    val minuteOfDay: Int,
    val spo2: Int,
) {
    fun toMap(): Map<String, Any?> = mapOf(
        "dateKey" to dateKey,
        "minuteOfDay" to minuteOfDay,
        "spo2" to spo2,
    )
}

data class GtsStressSample(
    val dateKey: String,
    val minuteOfDay: Int,
    val mood: Int,
    val stress: Int,
    val fatigue: Int,
) {
    fun toMap(): Map<String, Any?> = mapOf(
        "dateKey" to dateKey,
        "minuteOfDay" to minuteOfDay,
        "mood" to mood,
        "stress" to stress,
        "fatigue" to fatigue,
    )
}

data class GtsBpSample(
    val dateKey: String,
    val minuteOfDay: Int,
    val systolic: Int,
    val diastolic: Int,
) {
    fun toMap(): Map<String, Any?> = mapOf(
        "dateKey" to dateKey,
        "minuteOfDay" to minuteOfDay,
        "systolic" to systolic,
        "diastolic" to diastolic,
    )
}

data class GtsBreatheSample(
    val dateKey: String,
    val minuteOfDay: Int,
    val breathsPerMin: Int,
) {
    fun toMap(): Map<String, Any?> = mapOf(
        "dateKey" to dateKey,
        "minuteOfDay" to minuteOfDay,
        "breathsPerMin" to breathsPerMin,
    )
}

data class GtsStandingSample(
    val dateKey: String,
    val startMinute: Int,
    val durationMin: Int,
) {
    fun toMap(): Map<String, Any?> = mapOf(
        "dateKey" to dateKey,
        "startMinute" to startMinute,
        "durationMin" to durationMin,
    )
}

data class GtsWorkoutRecord(
    val id: String,
    val sportId: Int,
    val startMs: Long,
    val durationSec: Int,
    val steps: Int,
    val calories: Int,
    val distanceKm: Double,
    val avgHr: Int,
    val maxHr: Int,
    val minHr: Int,
    val paceSec: Int,
    val hrIntervalSec: Int,
    val hrSamples: List<Int>,
) {
    fun toMap(): Map<String, Any?> = mapOf(
        "id" to id,
        "sportId" to sportId,
        "startMs" to startMs,
        "durationSec" to durationSec,
        "steps" to steps,
        "calories" to calories,
        "distanceKm" to distanceKm,
        "avgHr" to avgHr,
        "maxHr" to maxHr,
        "minHr" to minHr,
        "paceSec" to paceSec,
        "hrIntervalSec" to hrIntervalSec,
        "hrSamples" to hrSamples,
    )
}

data class GtsLiveWorkoutSample(
    val sportId: Int,
    val hr: Int,
    val calories: Int,
    val paceSec: Int,
    val steps: Int,
    val count: Int,
    val distanceKm: Double,
) {
    fun toMap(): Map<String, Any?> = mapOf(
        "sportId" to sportId,
        "hr" to hr,
        "calories" to calories,
        "paceSec" to paceSec,
        "steps" to steps,
        "count" to count,
        "distanceKm" to distanceKm,
    )
}

/**
 * Verified QCY Watch GTS (`WA22GTSA` / `RH303LDV002985`) Health & Multi-Sports TX/RX wire codecs.
 * Every byte offset and capability branch matches the decompiled UTE SDK (`WriteCommandToBLE`,
 * `CommandUtil`, `DataProcessing`, `BluetoothLeService`, `MoodPressureProcessing`, `OxygenUtil`,
 * `MultipleSportsModesUtils`).
 */
object GtsHealthPackets {
    // ── TX Commands (55FF / 33F1) ───────────────────────────────────────────────

    /**
     * Encodes optional 12-digit `yyyyMMddHHmm` timestamp into 6 bytes matching `CommandUtil.java`
     * (`list4 & 0x2000 = ON` on WA22GTSA).
     */
    private fun encodeTimestamp6(
        sinceTimestamp: String?,
        zeroTime: Boolean = false,
        sleepMinusOneDayAt18: Boolean = false,
    ): ByteArray {
        val raw = sinceTimestamp?.filter { it.isDigit() } ?: return ByteArray(0)
        if (raw.length != 12) return ByteArray(0)
        var y = raw.substring(0, 4).toIntOrNull() ?: return ByteArray(0)
        var mo = raw.substring(4, 6).toIntOrNull() ?: return ByteArray(0)
        var d = raw.substring(6, 8).toIntOrNull() ?: return ByteArray(0)
        var h = raw.substring(8, 10).toIntOrNull() ?: return ByteArray(0)
        var mi = raw.substring(10, 12).toIntOrNull() ?: return ByteArray(0)
        if (y !in 2020..2099 || mo !in 1..12 || d !in 1..31 || h !in 0..23 || mi !in 0..59) {
            return ByteArray(0)
        }
        if (sleepMinusOneDayAt18) {
            val cal = Calendar.getInstance(TimeZone.getDefault())
            cal.set(y, mo - 1, d, 18, 0, 0)
            cal.add(Calendar.DAY_OF_MONTH, -1)
            y = cal.get(Calendar.YEAR)
            mo = cal.get(Calendar.MONTH) + 1
            d = cal.get(Calendar.DAY_OF_MONTH)
            h = 18
            mi = 0
        } else if (zeroTime) {
            h = 0
            mi = 0
        }
        return byteArrayOf(
            ((y ushr 8) and 0xFF).toByte(),
            (y and 0xFF).toByte(),
            (mo and 0xFF).toByte(),
            (d and 0xFF).toByte(),
            (h and 0xFF).toByte(),
            (mi and 0xFF).toByte(),
        )
    }

    private fun withOptionalTimestamp(prefix0: Byte, prefix1: Byte, ts: ByteArray): ByteArray {
        if (ts.size != 6) return byteArrayOf(prefix0, prefix1)
        return byteArrayOf(prefix0, prefix1, ts[0], ts[1], ts[2], ts[3], ts[4], ts[5])
    }

    /** B2 FA [6B ts]: sync hourly step records */
    fun buildSyncSteps(sinceTimestamp: String? = null): ByteArray =
        withOptionalTimestamp(0xB2.toByte(), 0xFA.toByte(), encodeTimestamp6(sinceTimestamp, zeroTime = true))

    /** F7 FA [6B ts]: sync 24-hour continuous HR history (live GTS w2 & 0x4000 == true) */
    fun buildSync24hHeartRate(sinceTimestamp: String? = null): ByteArray =
        withOptionalTimestamp(0xF7.toByte(), 0xFA.toByte(), encodeTimestamp6(sinceTimestamp))

    /** F7 01 / F7 02: toggle 24-hour continuous HR monitoring */
    fun buildSet24hHeartRateEnabled(enabled: Boolean): ByteArray =
        byteArrayOf(0xF7.toByte(), if (enabled) 0x01 else 0x02)

    /** E5 11 / E5 00: start or stop live on-demand HR measurement */
    fun buildLiveHeartRateCommand(start: Boolean): ByteArray =
        byteArrayOf(0xE5.toByte(), if (start) 0x11 else 0x00)

    /**
     * A9 00 <17 bytes>: DeviceParametersInfo packet (`WriteCommandToBLE.sendDeviceParametersInfoToBLE`).
     * Always writes explicit `out[17]` (1=°C / 2=°F) because RH303LDV002985 `cmd_0xA9` (`0x020B56BC`)
     * leaves `r8` uninitialized when `out[17] == 0xFF`, corrupting the watch to Fahrenheit.
     */
    fun buildHeartRateAlertsA9(
        enabled: Boolean,
        minBpm: Int,
        maxBpm: Int,
        stepGoal: Int? = null,
        tempCelsius: Boolean = true,
    ): ByteArray {
        val out = ByteArray(19) { 0xFF.toByte() }
        out[0] = 0xA9.toByte()
        out[1] = 0x00
        if (stepGoal != null && stepGoal > 0) {
            out[6] = ((stepGoal ushr 24) and 0xFF).toByte()
            out[7] = ((stepGoal ushr 16) and 0xFF).toByte()
            out[8] = ((stepGoal ushr 8) and 0xFF).toByte()
            out[9] = (stepGoal and 0xFF).toByte()
        }
        val clampedMax = maxBpm.coerceIn(100, 200)
        val clampedMin = minBpm.coerceIn(40, 100)
        out[11] = if (enabled) clampedMax.toByte() else 0xFE.toByte()
        out[12] = 0x00
        out[17] = if (tempCelsius) 0x01 else 0x02
        out[18] = if (enabled) clampedMin.toByte() else 0x00
        return out
    }

    /** 31 01 [6B ts]: sync REM sleep algorithm records (live GTS w4 & 0x40000 == true) */
    fun buildSyncSleepRem(sinceTimestamp: String? = null): ByteArray =
        withOptionalTimestamp(0x31, 0x01, encodeTimestamp6(sinceTimestamp, sleepMinusOneDayAt18 = true))

    /** 34 FA [6B ts]: sync SpO2 blood oxygen history */
    fun buildSyncSpo2(sinceTimestamp: String? = null): ByteArray =
        withOptionalTimestamp(0x34, 0xFA.toByte(), encodeTimestamp6(sinceTimestamp))

    /** 34 11 / 34 00: start or stop live on-demand SpO2 test */
    fun buildLiveSpo2Command(start: Boolean): ByteArray =
        byteArrayOf(0x34, if (start) 0x11 else 0x00)

    /** 34 03 <0|1> <intervalHi> <intervalLo>: toggle periodic SpO2 monitoring */
    fun buildAutoSpo2Command(enabled: Boolean, intervalMinutes: Int = 30): ByteArray {
        val iv = intervalMinutes.coerceIn(10, 120)
        return byteArrayOf(
            0x34,
            0x03,
            if (enabled) 0x01 else 0x00,
            ((iv ushr 8) and 0xFF).toByte(),
            (iv and 0xFF).toByte(),
        )
    }

    /** 34 04 <en> <sh> <sm> <eh> <em >: SpO2 auto-test active window (`WriteCommandToBLE.syncOxygenTimePeriod`) */
    fun buildSpo2TimePeriod(
        enabled: Boolean,
        startHour: Int,
        startMinute: Int,
        endHour: Int,
        endMinute: Int,
    ): ByteArray = byteArrayOf(
        0x34,
        0x04,
        if (enabled) 0x01 else 0x00,
        startHour.coerceIn(0, 23).toByte(),
        startMinute.coerceIn(0, 59).toByte(),
        endHour.coerceIn(0, 23).toByte(),
        endMinute.coerceIn(0, 59).toByte(),
    )

    /** 44 FA [6B ts]: sync Stress / Mood / Fatigue history */
    fun buildSyncStressMood(sinceTimestamp: String? = null): ByteArray =
        withOptionalTimestamp(0x44, 0xFA.toByte(), encodeTimestamp6(sinceTimestamp))

    /** 44 11 <mode> / 44 00 FF FF FF 00: live on-demand Stress/Mood/Fatigue test (`MoodCommandUtil`) */
    fun buildLiveStressCommand(start: Boolean): ByteArray =
        if (start) {
            byteArrayOf(0x44, 0x11, 0x00)
        } else {
            byteArrayOf(0x44, 0x00, 0xFF.toByte(), 0xFF.toByte(), 0xFF.toByte(), 0x00)
        }

    /** 44 03 <0|1> <intervalHi> <intervalLo>: toggle periodic Stress monitoring */
    fun buildAutoStressCommand(enabled: Boolean, intervalMinutes: Int = 30): ByteArray {
        val iv = intervalMinutes.coerceIn(10, 120)
        return byteArrayOf(
            0x44,
            0x03,
            if (enabled) 0x01 else 0x00,
            ((iv ushr 8) and 0xFF).toByte(),
            (iv and 0xFF).toByte(),
        )
    }

    /** 44 04 <en> <sh> <sm> <eh> <em >: Stress auto-test active window (`MoodCommandUtil.getMoodComandTimePeriod`) */
    fun buildStressTimePeriod(
        enabled: Boolean,
        startHour: Int,
        startMinute: Int,
        endHour: Int,
        endMinute: Int,
    ): ByteArray = byteArrayOf(
        0x44,
        0x04,
        if (enabled) 0x01 else 0x00,
        startHour.coerceIn(0, 23).toByte(),
        startMinute.coerceIn(0, 59).toByte(),
        endHour.coerceIn(0, 23).toByte(),
        endMinute.coerceIn(0, 59).toByte(),
    )

    /** C7 11 / C7 00: start or stop live Blood Pressure measurement (`list1 & 0x100000 = ON`) */
    fun buildLiveBpCommand(start: Boolean): ByteArray =
        byteArrayOf(0xC7.toByte(), if (start) 0x11 else 0x00)

    /** C8 FA [6B ts]: sync offline Blood Pressure history */
    fun buildSyncBp(sinceTimestamp: String? = null): ByteArray =
        withOptionalTimestamp(0xC8.toByte(), 0xFA.toByte(), encodeTimestamp6(sinceTimestamp))

    /** 3B 11 / 3B 00: start or stop live Breathe Rate measurement (FW `0x020B6104` active) */
    fun buildLiveBreatheCommand(start: Boolean): ByteArray =
        byteArrayOf(0x3B, if (start) 0x11 else 0x00)

    /** 3B 03 <en> <ivHi> <ivLo>: periodic Breathe Rate monitoring */
    fun buildAutoBreatheCommand(enabled: Boolean, intervalMinutes: Int = 30): ByteArray {
        val iv = intervalMinutes.coerceIn(10, 120)
        return byteArrayOf(
            0x3B,
            0x03,
            if (enabled) 0x01 else 0x00,
            ((iv ushr 8) and 0xFF).toByte(),
            (iv and 0xFF).toByte(),
        )
    }

    /** 3B 04 <en> <sh> <sm> <eh> <em >: Breathe Rate auto-test active window */
    fun buildBreatheTimePeriod(
        enabled: Boolean,
        startHour: Int,
        startMinute: Int,
        endHour: Int,
        endMinute: Int,
    ): ByteArray = byteArrayOf(
        0x3B,
        0x04,
        if (enabled) 0x01 else 0x00,
        startHour.coerceIn(0, 23).toByte(),
        startMinute.coerceIn(0, 59).toByte(),
        endHour.coerceIn(0, 23).toByte(),
        endMinute.coerceIn(0, 59).toByte(),
    )

    /** 3B FA [6B ts]: sync offline Breathe Rate history */
    fun buildSyncBreathe(sinceTimestamp: String? = null): ByteArray =
        withOptionalTimestamp(0x3B, 0xFA.toByte(), encodeTimestamp6(sinceTimestamp))

    /** FD FA [6B ts]: sync recorded Multi-Sport workout sessions */
    fun buildSyncWorkouts(sinceTimestamp: String? = null): ByteArray =
        withOptionalTimestamp(0xFD.toByte(), 0xFA.toByte(), encodeTimestamp6(sinceTimestamp, zeroTime = true))

    /** FD 11/00 <sportId> <intervalMin>: start or stop workout mode on watch */
    fun buildWorkoutControl(start: Boolean, sportId: Int, intervalMinutes: Int = 1): ByteArray =
        byteArrayOf(
            0xFD.toByte(),
            if (start) 0x11 else 0x00,
            (sportId and 0xFF).toByte(),
            intervalMinutes.coerceIn(1, 255).toByte(),
        )

    /** FD 22 (pause) / FD 33 (resume) active workout (`WriteCommandToBLE.controlMultipleSportsModes`) */
    fun buildWorkoutPauseResume(
        pause: Boolean,
        sportId: Int,
        durationSec: Int,
        intervalMinutes: Int = 1,
    ): ByteArray {
        val dur = durationSec.coerceAtLeast(0)
        return byteArrayOf(
            0xFD.toByte(),
            if (pause) 0x22 else 0x33,
            (sportId and 0xFF).toByte(),
            intervalMinutes.coerceIn(1, 255).toByte(),
            ((dur / 3600) and 0xFF).toByte(),
            (((dur % 3600) / 60) and 0xFF).toByte(),
            ((dur % 60) and 0xFF).toByte(),
        )
    }

    /** FD 44 (13B): push phone GPS distance, calories, duration & pace to watch during active workout */
    fun buildWorkoutGpsLiveData(
        sportId: Int,
        durationSec: Int,
        distanceMeters: Double,
        calories: Int,
        paceSecPerKm: Int,
        intervalMinutes: Int = 1,
    ): ByteArray {
        val dur = durationSec.coerceAtLeast(0)
        val distKm = (distanceMeters / 1000.0).coerceAtLeast(0.0)
        val kmInt = distKm.toInt().coerceIn(0, 255)
        val kmFrac = (((distKm - kmInt) * 100.0).toInt()).coerceIn(0, 99)
        val cal = calories.coerceIn(0, 65535)
        val paceClamped = paceSecPerKm.coerceIn(0, 5999)
        return byteArrayOf(
            0xFD.toByte(),
            0x44,
            (sportId and 0xFF).toByte(),
            intervalMinutes.coerceIn(1, 255).toByte(),
            ((dur / 3600) and 0xFF).toByte(),
            (((dur % 3600) / 60) and 0xFF).toByte(),
            ((dur % 60) and 0xFF).toByte(),
            ((cal ushr 8) and 0xFF).toByte(),
            (cal and 0xFF).toByte(),
            (kmInt and 0xFF).toByte(),
            (kmFrac and 0xFF).toByte(),
            ((paceClamped / 60) and 0xFF).toByte(),
            ((paceClamped % 60) and 0xFF).toByte(),
        )
    }

    /** FD 66 AA: query watch supported sports bitmask */
    fun buildQuerySupportedSports(): ByteArray =
        byteArrayOf(0xFD.toByte(), 0x66, 0xAA.toByte())

    /** FD AA: query currently active sport mode */
    fun buildQueryActiveSport(): ByteArray =
        byteArrayOf(0xFD.toByte(), 0xAA.toByte())

    /** FD 77 AA: query watch's currently displayed sports list (`WriteCommandToBLE.queryBandCurrentDisplaySports`) */
    fun buildQueryDisplaySportsFd77(): ByteArray =
        byteArrayOf(0xFD.toByte(), 0x77, 0xAA.toByte())

    /**
     * FD 55 <seq> ...: write watch's displayed sports list in 15-sport chunks
     * (`WriteCommandToBLE.controlBandDisplaySportsListSection`).
     */
    fun buildDisplaySportsWritePacketsFd55(sportIds: List<Int>): List<ByteArray> {
        val clean = sportIds.distinct().filter { it in 1..254 }
        if (clean.isEmpty()) return emptyList()
        val size = clean.size
        val sizeHi = ((size ushr 8) and 0xFF).toByte()
        val sizeLo = (size and 0xFF).toByte()
        val fullChunks = size / 15
        val rem = size % 15
        val out = ArrayList<ByteArray>()
        if (fullChunks == 0) {
            val pkt = ByteArray(rem + 5)
            pkt[0] = 0xFD.toByte()
            pkt[1] = 0x55
            pkt[2] = 0x00
            pkt[3] = sizeHi
            pkt[4] = sizeLo
            for (i in 0 until rem) pkt[i + 5] = (clean[i] and 0xFF).toByte()
            out.add(pkt)
            return out
        }
        for (c in 0 until fullChunks) {
            val pkt = ByteArray(20)
            pkt[0] = 0xFD.toByte()
            pkt[1] = 0x55
            pkt[2] = (c and 0xFF).toByte()
            pkt[3] = sizeHi
            pkt[4] = sizeLo
            val base = c * 15
            for (i in 0 until 15) pkt[i + 5] = (clean[base + i] and 0xFF).toByte()
            out.add(pkt)
        }
        if (rem > 0) {
            val pkt = ByteArray(rem + 3)
            pkt[0] = 0xFD.toByte()
            pkt[1] = 0x55
            pkt[2] = (fullChunks and 0xFF).toByte()
            val base = fullChunks * 15
            for (i in 0 until rem) pkt[i + 3] = (clean[base + i] and 0xFF).toByte()
            out.add(pkt)
        }
        return out
    }

    /** 3F 01 02: sync standing hours history (`WriteCommandToBLE.syncStandingTimeData`) */
    fun buildSyncStandingTime3F(): ByteArray =
        byteArrayOf(0x3F, 0x01, 0x02)

    /** 44 0C: clear mood/stress/fatigue history stored on watch (`MoodCommandUtil.getMoodComandDeleteData`, on `34F1`) */
    fun buildDeleteMoodStressData44(): ByteArray =
        byteArrayOf(0x44, 0x0C)

    // ── RX Parsers ──────────────────────────────────────────────────────────────

    fun isStepSyncDone(frame: ByteArray): Boolean =
        frame.size >= 2 && u8(frame[0]) == 0xB2 && u8(frame[1]) == 0xFD

    /**
     * Parses `B2` hourly step packet (`DataProcessing.stepOffLineDataOperate`):
     * `b[0]=0xB2, b[1..2]=year BE16, b[3]=month, b[4]=day, b[5]=hour, b[6..7]=steps BE16`.
     */
    fun parseStepHourly(
        frame: ByteArray,
        heightCm: Int = 172,
        weightKg: Double = 70.0,
    ): GtsStepHourly? {
        if (frame.size < 8 || u8(frame[0]) != 0xB2 || u8(frame[1]) == 0xFD) return null
        val year = u16(frame[1], frame[2])
        val month = u8(frame[3])
        val day = u8(frame[4])
        val hour = u8(frame[5])
        if (year !in 2020..2099 || month !in 1..12 || day !in 1..31 || hour !in 0..23) return null
        val steps = u16(frame[6], frame[7])
        val strideM = (heightCm * 0.418) / 100.0
        val distKm = (steps * strideM) / 1000.0
        val kcal = distKm * weightKg * 0.82
        return GtsStepHourly(
            dateKey = formatDateKey(year, month, day),
            hour = hour,
            steps = steps,
            calories = kcal,
            distanceKm = distKm,
        )
    }

    fun isHr24hSyncDone(frame: ByteArray): Boolean =
        frame.size >= 2 && u8(frame[0]) == 0xF7 && u8(frame[1]) == 0xFD

    /**
     * Parses `F7` offline 24h HR packet (`DataProcessing.rate24HourOffLineDataOperate`):
     * `b[0]=0xF7, b[1..2]=year, b[3]=month, b[4]=day, b[5]=hour, b[6..17]=12 ten-minute BPM slots`.
     */
    fun parseHr24hOffline(frame: ByteArray): List<GtsHrSample> {
        if (frame.size < 7 || u8(frame[0]) != 0xF7) return emptyList()
        val sub = u8(frame[1])
        if (sub == 0xFD || sub == 0x01 || sub == 0x02 || sub == 0x03 || sub == 0x04) return emptyList()
        val year = u16(frame[1], frame[2])
        val month = u8(frame[3])
        val day = u8(frame[4])
        if (year !in 2020..2099 || month !in 1..12 || day !in 1..31) return emptyList()

        var dateKey = formatDateKey(year, month, day)
        var hour = u8(frame[5])
        if (hour == 0) {
            dateKey = previousDateKey(dateKey)
            hour = 24
        }
        if (hour !in 1..24) return emptyList()

        val baseMin = hour * 60
        val out = ArrayList<GtsHrSample>(12)
        for (idx in 6 until frame.size) {
            val bpm = u8(frame[idx])
            val minuteOfDay = baseMin - ((17 - idx) * 10)
            if (bpm in 41..199 && minuteOfDay in 0..1440) {
                out.add(GtsHrSample(dateKey = dateKey, minuteOfDay = minuteOfDay.coerceAtMost(1439), bpm = bpm))
            }
        }
        return out
    }

    /**
     * Parses `F7 03` realtime 24h HR packet (`DataProcessing.rate24HourRealTimeDataOperate`).
     */
    fun parseHr24hRealtime(frame: ByteArray): GtsHrSample? {
        if (frame.size < 9 || u8(frame[0]) != 0xF7 || u8(frame[1]) != 0x03) return null
        val year = u16(frame[2], frame[3])
        val month = u8(frame[4])
        val day = u8(frame[5])
        if (year !in 2020..2099 || month !in 1..12 || day !in 1..31) return null
        var dateKey = formatDateKey(year, month, day)
        var hour = u8(frame[6])
        val minute = u8(frame[7])
        val bpm = u8(frame[8])
        if (bpm !in 41..199) return null
        if (hour == 0 && minute == 0) {
            dateKey = previousDateKey(dateKey)
            hour = 24
        }
        val minuteOfDay = (hour * 60 + minute).coerceIn(0, 1439)
        return GtsHrSample(dateKey = dateKey, minuteOfDay = minuteOfDay, bpm = bpm)
    }

    /**
     * Parses `E5` live on-demand HR packet (`DataProcessing.rateRealTimeDataOperate`).
     * Returns `(bpm, isFinal)` or `null`.
     */
    fun parseLiveHrE5(frame: ByteArray): Pair<Int, Boolean>? {
        if (frame.size < 4 || u8(frame[0]) != 0xE5) return null
        if (u8(frame[2]) != 0x00) return null
        val bpm = u8(frame[3])
        if (bpm !in 35..220) return null
        val isFinal = u8(frame[1]) == 0x00
        return bpm to isFinal
    }

    fun isSpo2SyncDone(frame: ByteArray): Boolean =
        frame.size == 4 && u8(frame[0]) == 0x34 && u8(frame[1]) == 0xFA && u8(frame[2]) == 0xFD

    /**
     * Parses `34 FA` offline SpO2 packet (`BluetoothLeService` L3571 & `OxygenUtil`).
     */
    fun parseSpo2Offline(frame: ByteArray): List<GtsSpo2Sample> {
        if (frame.size < 9 || u8(frame[0]) != 0x34 || u8(frame[1]) != 0xFA) return emptyList()
        if (frame.size == 4 && u8(frame[2]) == 0xFD) return emptyList()
        val year = u16(frame[2], frame[3])
        val month = u8(frame[4])
        val day = u8(frame[5])
        if (year !in 2020..2099 || month !in 1..12 || day !in 1..31) return emptyList()
        var dateKey = formatDateKey(year, month, day)
        var hour = u8(frame[6])
        if (hour == 0) {
            dateKey = previousDateKey(dateKey)
            hour = 24
        }
        if (hour !in 1..24) return emptyList()

        val baseMin = hour * 60
        val out = ArrayList<GtsSpo2Sample>()
        for (i in 0 until (frame.size - 8)) {
            val raw = u8(frame[i + 8])
            if (raw == 0xFF || raw < 70 || raw > 100) continue
            val minuteOfDay = (baseMin - ((11 - i) * 10)).coerceIn(0, 1439)
            out.add(GtsSpo2Sample(dateKey = dateKey, minuteOfDay = minuteOfDay, spo2 = raw))
        }
        return out
    }

    /**
     * Parses live `34 11 <status> <val>` or final `34 00 <status> <val>` SpO2 packet.
     * Returns `(spo2, isFinal)` or `null`.
     */
    fun parseLiveSpo2(frame: ByteArray): Pair<Int, Boolean>? {
        if (frame.size < 4 || u8(frame[0]) != 0x34) return null
        val sub = u8(frame[1])
        if (sub != 0x11 && sub != 0x00) return null
        if (u8(frame[2]) != 0x00) return null
        val spo2 = u8(frame[3]).coerceIn(0, 100)
        if (spo2 < 70) return null
        return spo2 to (sub == 0x00)
    }

    fun isStressSyncDone(frame: ByteArray): Boolean =
        frame.size == 4 && u8(frame[0]) == 0x44 && u8(frame[1]) == 0xFA && u8(frame[2]) == 0xFD

    /**
     * Parses `44 FA` offline Mood / Pressure (Stress) / Fatigue packet (`MoodPressureProcessing` L198).
     */
    fun parseStressOffline(frame: ByteArray): List<GtsStressSample> {
        if (frame.size < 11 || u8(frame[0]) != 0x44 || u8(frame[1]) != 0xFA) return emptyList()
        if (frame.size == 4 && u8(frame[2]) == 0xFD) return emptyList()
        val year = u16(frame[2], frame[3])
        val month = u8(frame[4])
        val day = u8(frame[5])
        if (year !in 2020..2099 || month !in 1..12 || day !in 1..31) return emptyList()
        var dateKey = formatDateKey(year, month, day)
        var hour = u8(frame[6])
        if (hour == 0) {
            dateKey = previousDateKey(dateKey)
            hour = 24
        }
        if (hour !in 1..24) return emptyList()

        val baseMin = hour * 60
        val count = (frame.size - 8) / 3
        val out = ArrayList<GtsStressSample>(count)
        for (i in 0 until count) {
            val base = 8 + i * 3
            val mood = u8(frame[base])
            val stress = u8(frame[base + 1])
            val fatigue = u8(frame[base + 2])
            if (mood == 0xFF && stress == 0xFF && fatigue == 0xFF) continue
            val minuteOfDay = (baseMin - ((11 - i) * 10)).coerceIn(0, 1439)
            out.add(
                GtsStressSample(
                    dateKey = dateKey,
                    minuteOfDay = minuteOfDay,
                    mood = if (mood == 0xFF) -1 else mood,
                    stress = if (stress == 0xFF) -1 else stress.coerceIn(0, 100),
                    fatigue = if (fatigue == 0xFF) -1 else fatigue.coerceIn(0, 100),
                )
            )
        }
        return out
    }

    /**
     * Parses 14-byte real-time `FD` workout update (`MultipleSportsModesUtils.*Real`).
     */
    fun parseLiveWorkoutFd(frame: ByteArray): GtsLiveWorkoutSample? {
        if (frame.size != 14 || u8(frame[0]) != 0xFD) return null
        val sportId = u8(frame[1])
        if (sportId == 0 || sportId == 0xFA || sportId == 0xFD || sportId == 0x66 || sportId == 0x48 || sportId == 0x77) {
            return null
        }
        val hr = u8(frame[2])
        val calories = u16(frame[3], frame[4])
        val paceSec = u8(frame[5]) * 60 + u8(frame[6])
        val steps = (u8(frame[7]) shl 16) or (u8(frame[8]) shl 8) or u8(frame[9])
        val count = u16(frame[10], frame[11])
        val distKm = u8(frame[12]) + (u8(frame[13]) / 100.0)
        return GtsLiveWorkoutSample(
            sportId = sportId,
            hr = hr,
            calories = calories,
            paceSec = paceSec,
            steps = steps,
            count = count,
            distanceKm = distKm,
        )
    }

    /** Parses live `44 11/00` Stress/Mood/Fatigue result -> `(mood, stress, fatigue, isFinal)` or `null`. */
    fun parseLiveStress44(frame: ByteArray): Map<String, Any>? {
        if (frame.size < 5 || u8(frame[0]) != 0x44) return null
        val sub = u8(frame[1])
        if (sub != 0x11 && sub != 0x00) return null
        val mood = u8(frame[2])
        val stress = u8(frame[3])
        val fatigue = u8(frame[4])
        if (mood == 0xFF && stress == 0xFF && fatigue == 0xFF) return null
        return mapOf(
            "mood" to (if (mood == 0xFF) -1 else mood),
            "stress" to (if (stress == 0xFF) -1 else stress.coerceIn(0, 100)),
            "fatigue" to (if (fatigue == 0xFF) -1 else fatigue.coerceIn(0, 100)),
            "isFinal" to (sub == 0x00),
        )
    }

    fun isBpSyncDone(frame: ByteArray): Boolean =
        frame.size >= 2 && u8(frame[0]) == 0xC8 && u8(frame[1]) == 0xFD

    /** Parses `C7` live BP (`DataProcessing.bloodPressureRealTimeDataOperate`): `(systolic, diastolic, isFinal)`. */
    fun parseLiveBpC7(frame: ByteArray): Triple<Int, Int, Boolean>? {
        if (frame.size < 5 || u8(frame[0]) != 0xC7) return null
        if (u8(frame[2]) != 0x00) return null
        val sys = u8(frame[3])
        val dia = u8(frame[4])
        if (sys !in 60..240 || dia !in 35..160) return null
        return Triple(sys, dia, u8(frame[1]) == 0x00)
    }

    /** Parses `C8` offline BP (`DataProcessing.bloodPressureOffLineDataOperate`). */
    fun parseBpOfflineC8(frame: ByteArray): GtsBpSample? {
        if (frame.size < 9 || u8(frame[0]) != 0xC8 || u8(frame[1]) == 0xFD) return null
        val year = u16(frame[1], frame[2])
        val month = u8(frame[3])
        val day = u8(frame[4])
        val hour = u8(frame[5])
        val min = u8(frame[6])
        val sys = u8(frame[7])
        val dia = u8(frame[8])
        if (year !in 2020..2099 || month !in 1..12 || day !in 1..31 || hour !in 0..23 || min !in 0..59) return null
        if (sys !in 60..240 || dia !in 35..160) return null
        return GtsBpSample(
            dateKey = formatDateKey(year, month, day),
            minuteOfDay = hour * 60 + min,
            systolic = sys,
            diastolic = dia,
        )
    }

    fun isBreatheSyncDone(frame: ByteArray): Boolean =
        frame.size >= 3 && u8(frame[0]) == 0x3B && u8(frame[1]) == 0xFA && u8(frame[2]) == 0xFD

    /** Parses `3B 11/00` live Breathe Rate (`breathsPerMin`, `isFinal`). */
    fun parseLiveBreathe3B(frame: ByteArray): Pair<Int, Boolean>? {
        if (frame.size < 4 || u8(frame[0]) != 0x3B) return null
        val sub = u8(frame[1])
        if (sub != 0x11 && sub != 0x00) return null
        if (u8(frame[2]) != 0x00) return null
        val bpm = u8(frame[3])
        if (bpm !in 5..60) return null
        return bpm to (sub == 0x00)
    }

    /** Parses `3B FA` offline Breathe Rate slots. */
    fun parseBreatheOffline3B(frame: ByteArray): List<GtsBreatheSample> {
        if (frame.size < 9 || u8(frame[0]) != 0x3B || u8(frame[1]) != 0xFA) return emptyList()
        if (u8(frame[2]) == 0xFD) return emptyList()
        val year = u16(frame[2], frame[3])
        val month = u8(frame[4])
        val day = u8(frame[5])
        if (year !in 2020..2099 || month !in 1..12 || day !in 1..31) return emptyList()
        var dateKey = formatDateKey(year, month, day)
        var hour = u8(frame[6])
        if (hour == 0) {
            dateKey = previousDateKey(dateKey)
            hour = 24
        }
        if (hour !in 1..24) return emptyList()
        val baseMin = hour * 60
        val out = ArrayList<GtsBreatheSample>()
        for (i in 0 until (frame.size - 8)) {
            val raw = u8(frame[i + 8])
            if (raw !in 5..60) continue
            val minuteOfDay = (baseMin - ((11 - i) * 10)).coerceIn(0, 1439)
            out.add(GtsBreatheSample(dateKey = dateKey, minuteOfDay = minuteOfDay, breathsPerMin = raw))
        }
        return out
    }

    /** Parses `FD 66 ...` watch supported sports bitmask response into 1-based sport IDs. */
    fun parseSupportedSportsFd66(frame: ByteArray): List<Int> {
        if (frame.size < 4 || u8(frame[0]) != 0xFD || u8(frame[1]) != 0x66) return emptyList()
        val out = ArrayList<Int>()
        // Bitmask bytes start at index 2 (MSB-first or LSB-first per byte; decode bit indices)
        val payloadBytes = frame.size - 2
        for (byteIdx in 0 until payloadBytes) {
            val b = u8(frame[frame.size - 1 - byteIdx])
            for (bit in 0 until 8) {
                if ((b and (1 shl bit)) != 0) {
                    out.add(byteIdx * 8 + bit + 1)
                }
            }
        }
        return out
    }

    /** Parses `FD AA <state> <sportId>` currently active sport response. Returns `(isActive, sportId)`. */
    fun parseCurrentSportFdAA(frame: ByteArray): Pair<Boolean, Int>? {
        if (frame.size < 3 || u8(frame[0]) != 0xFD || u8(frame[1]) != 0xAA) return null
        val state = u8(frame[2])
        val sportId = if (frame.size >= 4) u8(frame[3]) else 0
        return (state == 0x11 || state == 0x22) to sportId
    }

    /** Parses a single `FD 77 <seq> ...` frame into `(isDone, sportIds)` (`MultipleSportsModesUtils.getCurrentDisplaySports`). */
    fun parseDisplaySportsFd77Frame(frame: ByteArray): Pair<Boolean, List<Int>> {
        if (frame.size < 3 || u8(frame[0]) != 0xFD || u8(frame[1]) != 0x77) return false to emptyList()
        val seq = u8(frame[2])
        if (seq == 0xFD) return true to emptyList()
        val startIdx = if (seq == 0) 5 else 3
        val out = ArrayList<Int>()
        for (i in startIdx until frame.size) {
            val id = u8(frame[i])
            if (id in 1..254) out.add(id)
        }
        return false to out
    }

    fun isStandingSyncDone3F(frame: ByteArray): Boolean =
        frame.size >= 3 && u8(frame[0]) == 0x3F && u8(frame[1]) == 0x01 && u8(frame[2]) == 0xFA

    /**
     * Parses `3F 01 <sub!=FA> <yrHi> <yrLo> <mo> <day> [<hr> <min> <durHi> <durLo>]...`
     * matching `BluetoothLeService.java` + `StandingTimeUtils.java`.
     */
    fun parseStandingOffline3F(frame: ByteArray): List<GtsStandingSample> {
        if (frame.size < 11 || u8(frame[0]) != 0x3F || u8(frame[1]) != 0x01 || u8(frame[2]) == 0xFA) {
            return emptyList()
        }
        val year = u16(frame[3], frame[4])
        val month = u8(frame[5])
        val day = u8(frame[6])
        if (year !in 2020..2099 || month !in 1..12 || day !in 1..31) return emptyList()
        val dateKey = formatDateKey(year, month, day)
        val out = ArrayList<GtsStandingSample>()
        var offset = 7
        while (offset + 3 < frame.size) {
            val hour = u8(frame[offset])
            val min = u8(frame[offset + 1])
            val dur = u16(frame[offset + 2], frame[offset + 3])
            if (hour in 0..23 && min in 0..59 && dur in 1..720) {
                out.add(GtsStandingSample(dateKey = dateKey, startMinute = hour * 60 + min, durationMin = dur))
            }
            offset += 4
        }
        return out
    }

    // ── Stateful Accumulators for Multi-Frame Health Streams ───────────────────

    /**
     * Accumulates `31 01` (night header), `32 <bytes>` (6-byte stage blocks), and `31 02` (done)
     * matching `BluetoothLeService.utedaydo("31"/"32")` + `utedaynew(List)`.
     */
    class SleepRemAccumulator {
        private var currentDateKey: String? = null
        private val rawBuf = ArrayList<Byte>()
        private val nights = LinkedHashMap<String, GtsSleepNight>()
        var isComplete: Boolean = false
            private set

        fun feed(frame: ByteArray): Boolean {
            if (frame.size < 2) return false
            val cmd = u8(frame[0])
            when (cmd) {
                0x31 -> {
                    when (u8(frame[1])) {
                        0x01 -> {
                            flushCurrentNight()
                            if (frame.size >= 6) {
                                val y = u16(frame[2], frame[3])
                                val m = u8(frame[4])
                                val d = u8(frame[5])
                                currentDateKey = if (y in 2020..2099 && m in 1..12 && d in 1..31) {
                                    formatDateKey(y, m, d)
                                } else {
                                    null
                                }
                            }
                            return true
                        }
                        0x02 -> {
                            flushCurrentNight()
                            isComplete = true
                            return true
                        }
                    }
                }
                0x32 -> {
                    for (i in 1 until frame.size) {
                        rawBuf.add(frame[i])
                    }
                    return true
                }
            }
            return false
        }

        fun results(): List<GtsSleepNight> {
            flushCurrentNight()
            return nights.values.toList()
        }

        private fun flushCurrentNight() {
            val dateKey = currentDateKey ?: return
            if (rawBuf.size < 6) {
                rawBuf.clear()
                currentDateKey = null
                return
            }
            val segs = ArrayList<GtsSleepSegment>()
            var deepMin = 0
            var lightMin = 0
            var remMin = 0
            var awakeMin = 0
            var awakeCount = 0

            val count = rawBuf.size / 6
            for (i in 0 until count) {
                val o = i * 6
                val startH = u8(rawBuf[o])
                val startM = u8(rawBuf[o + 1])
                if (startH > 23 || startM > 59) continue
                val startMin = startH * 60 + startM
                val rawStage = u8(rawBuf[o + 2])
                val stage = (rawStage - 1).coerceIn(0, 3)
                val durMin = u16(rawBuf[o + 4], rawBuf[o + 5])
                if (durMin <= 0 || durMin > 720) continue
                val endMin = (startMin + durMin) % 1440
                segs.add(GtsSleepSegment(startMin, endMin, durMin, stage))
                when (stage) {
                    0 -> deepMin += durMin
                    1 -> lightMin += durMin
                    2 -> {
                        awakeMin += durMin
                        awakeCount++
                    }
                    3 -> remMin += durMin
                }
            }

            if (segs.isNotEmpty()) {
                val totalSleepMin = deepMin + lightMin + remMin
                nights[dateKey] = GtsSleepNight(
                    dateKey = dateKey,
                    totalMin = totalSleepMin,
                    deepMin = deepMin,
                    lightMin = lightMin,
                    remMin = remMin,
                    awakeMin = awakeMin,
                    awakeCount = awakeCount,
                    segments = segs,
                )
            }
            rawBuf.clear()
            currentDateKey = null
        }
    }

    /**
     * Accumulates `FD FA` (expected count), `FD 00 00` (session header), `FD 00 01` (metrics),
     * `FD <seq>` (HR samples), and `FD FD` (session end) matching `BluetoothLeService.utedayclass`.
     */
    class WorkoutFdAccumulator {
        var expectedSessions: Int = -1
            private set
        private var inSession = false
        private var sportId = 0
        private var startMs = 0L
        private var durationSec = 0
        private var steps = 0
        private var calories = 0
        private var distanceKm = 0.0
        private var avgHr = 0
        private var maxHr = 0
        private var minHr = 0
        private var paceSec = 0
        private var hrIntervalSec = 10
        private val hrSamples = ArrayList<Int>()
        private val completed = ArrayList<GtsWorkoutRecord>()

        val completedCount: Int
            get() = completed.size

        fun isAllDone(): Boolean = expectedSessions >= 0 && completed.size >= expectedSessions

        fun feed(frame: ByteArray): Boolean {
            if (frame.size < 3 || u8(frame[0]) != 0xFD) return false
            val b1 = u8(frame[1])

            // FD FA ... (len 10): total session count
            if (frame.size == 10 && b1 == 0xFA) {
                expectedSessions = u16(frame[8], frame[9])
                return true
            }

            // FD FD <?> (len 3): end of current session
            if (frame.size == 3 && b1 == 0xFD) {
                if (inSession && startMs > 0L) {
                    val cleanHr = hrSamples.filter { it in 35..220 }
                    val computedAvg = if (avgHr > 0) avgHr else if (cleanHr.isNotEmpty()) cleanHr.average().toInt() else 0
                    val computedMax = if (maxHr > 0) maxHr else (cleanHr.maxOrNull() ?: 0)
                    val computedMin = if (minHr > 0) minHr else (cleanHr.minOrNull() ?: 0)
                    completed.add(
                        GtsWorkoutRecord(
                            id = "${sportId}_$startMs",
                            sportId = sportId,
                            startMs = startMs,
                            durationSec = durationSec.coerceAtLeast(0),
                            steps = steps,
                            calories = calories,
                            distanceKm = distanceKm,
                            avgHr = computedAvg,
                            maxHr = computedMax,
                            minHr = computedMin,
                            paceSec = paceSec,
                            hrIntervalSec = hrIntervalSec.coerceAtLeast(10),
                            hrSamples = cleanHr,
                        )
                    )
                }
                resetCurrent()
                return true
            }

            if (b1 == 0x55 || b1 == 0x66 || b1 == 0x77 || b1 == 0x48) return false

            val serial = u16(frame[1], frame[2])
            when (serial) {
                0 -> {
                    if (frame.size < 13) return false
                    resetCurrent()
                    inSession = true
                    sportId = u8(frame[3])
                    val y = u16(frame[6], frame[7])
                    val mo = u8(frame[8])
                    val d = u8(frame[9])
                    val h = u8(frame[10])
                    val mi = u8(frame[11])
                    val s = u8(frame[12])
                    startMs = toLocalEpochMs(y, mo, d, h, mi, s)
                    // QCY Watch GTS w5 & 0x40000 is true -> 20-byte frame carries 24-bit durationSec in b[17..19]
                    durationSec = if (frame.size == 20) {
                        (u8(frame[17]) shl 16) or (u8(frame[18]) shl 8) or u8(frame[19])
                    } else {
                        0
                    }
                    return true
                }
                1 -> {
                    if (!inSession || frame.size < 18) return false
                    steps = (u8(frame[3]) shl 16) or (u8(frame[4]) shl 8) or u8(frame[5])
                    calories = u16(frame[8], frame[9])
                    distanceKm = u8(frame[10]) + (u8(frame[11]) / 100.0)
                    avgHr = u8(frame[12])
                    maxHr = u8(frame[13])
                    minHr = u8(frame[14])
                    paceSec = u8(frame[15]) * 60 + u8(frame[16])
                    hrIntervalSec = u8(frame[17]) * 10
                    return true
                }
                else -> {
                    if (!inSession) return false
                    for (i in 3 until frame.size) {
                        hrSamples.add(u8(frame[i]))
                    }
                    return true
                }
            }
        }

        fun results(): List<GtsWorkoutRecord> = completed.toList()

        private fun resetCurrent() {
            inSession = false
            sportId = 0
            startMs = 0L
            durationSec = 0
            steps = 0
            calories = 0
            distanceKm = 0.0
            avgHr = 0
            maxHr = 0
            minHr = 0
            paceSec = 0
            hrIntervalSec = 10
            hrSamples.clear()
        }
    }

    // ── Utilities ───────────────────────────────────────────────────────────────

    private fun u8(b: Byte): Int = b.toInt() and 0xFF
    private fun u16(hi: Byte, lo: Byte): Int = (u8(hi) shl 8) or u8(lo)

    private fun formatDateKey(y: Int, m: Int, d: Int): String =
        "%04d%02d%02d".format(Locale.US, y, m, d)

    private fun previousDateKey(dateKey: String): String {
        val fmt = SimpleDateFormat("yyyyMMdd", Locale.US)
        val parsed = runCatching { fmt.parse(dateKey) }.getOrNull() ?: return dateKey
        val cal = Calendar.getInstance()
        cal.time = parsed
        cal.add(Calendar.DAY_OF_MONTH, -1)
        return fmt.format(cal.time)
    }

    private fun toLocalEpochMs(y: Int, mo: Int, d: Int, h: Int, mi: Int, s: Int): Long {
        if (y !in 2020..2099 || mo !in 1..12 || d !in 1..31) return 0L
        val cal = Calendar.getInstance(TimeZone.getDefault())
        cal.set(y, mo - 1, d, h.coerceIn(0, 23), mi.coerceIn(0, 59), s.coerceIn(0, 59))
        cal.set(Calendar.MILLISECOND, 0)
        return cal.timeInMillis
    }
}
