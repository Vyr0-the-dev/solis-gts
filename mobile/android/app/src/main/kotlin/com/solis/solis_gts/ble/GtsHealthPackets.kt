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

    /** B2 FA: sync hourly step records */
    fun buildSyncSteps(): ByteArray = byteArrayOf(0xB2.toByte(), 0xFA.toByte())

    /** F7 FA: sync 24-hour continuous HR history (live GTS w2 & 0x4000 == true) */
    fun buildSync24hHeartRate(): ByteArray = byteArrayOf(0xF7.toByte(), 0xFA.toByte())

    /** F7 01 / F7 02: toggle 24-hour continuous HR monitoring */
    fun buildSet24hHeartRateEnabled(enabled: Boolean): ByteArray =
        byteArrayOf(0xF7.toByte(), if (enabled) 0x01 else 0x02)

    /** E5 11 / E5 00: start or stop live on-demand HR measurement */
    fun buildLiveHeartRateCommand(start: Boolean): ByteArray =
        byteArrayOf(0xE5.toByte(), if (start) 0x11 else 0x00)

    /**
     * A9 00 <17 bytes>: DeviceParametersInfo packet (`WriteCommandToBLE.sendDeviceParametersInfoToBLE`).
     * Unset fields are filled with `0xFF` so existing watch parameters remain untouched.
     */
    fun buildHeartRateAlertsA9(
        enabled: Boolean,
        minBpm: Int,
        maxBpm: Int,
        stepGoal: Int? = null,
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
        out[18] = if (enabled) clampedMin.toByte() else 0x00
        return out
    }

    /** 31 01: sync REM sleep algorithm records (live GTS w4 & 0x40000 == true) */
    fun buildSyncSleepRem(): ByteArray = byteArrayOf(0x31, 0x01)

    /** 34 FA: sync SpO2 blood oxygen history */
    fun buildSyncSpo2(): ByteArray = byteArrayOf(0x34, 0xFA.toByte())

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

    /** 44 FA: sync Stress / Mood / Fatigue history */
    fun buildSyncStressMood(): ByteArray = byteArrayOf(0x44, 0xFA.toByte())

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

    /** FD FA: sync recorded Multi-Sport workout sessions */
    fun buildSyncWorkouts(): ByteArray = byteArrayOf(0xFD.toByte(), 0xFA.toByte())

    /** FD 11/00 <sportId> <intervalMin>: start or stop workout mode on watch */
    fun buildWorkoutControl(start: Boolean, sportId: Int, intervalMinutes: Int = 1): ByteArray =
        byteArrayOf(
            0xFD.toByte(),
            if (start) 0x11 else 0x00,
            (sportId and 0xFF).toByte(),
            intervalMinutes.coerceIn(1, 255).toByte(),
        )

    /** FD 66 AA: query watch supported sports bitmask */
    fun buildQuerySupportedSports(): ByteArray =
        byteArrayOf(0xFD.toByte(), 0x66, 0xAA.toByte())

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
