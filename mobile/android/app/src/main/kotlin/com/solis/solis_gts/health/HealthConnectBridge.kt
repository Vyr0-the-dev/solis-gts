package com.solis.solis_gts.health

import android.content.Context
import android.util.Log
import androidx.health.connect.client.HealthConnectClient
import androidx.health.connect.client.permission.HealthPermission
import androidx.health.connect.client.records.DistanceRecord
import androidx.health.connect.client.records.ExerciseSessionRecord
import androidx.health.connect.client.records.HeartRateRecord
import androidx.health.connect.client.records.OxygenSaturationRecord
import androidx.health.connect.client.records.Record
import androidx.health.connect.client.records.SleepSessionRecord
import androidx.health.connect.client.records.StepsRecord
import androidx.health.connect.client.records.TotalCaloriesBurnedRecord
import androidx.health.connect.client.records.metadata.Metadata
import androidx.health.connect.client.units.Energy
import androidx.health.connect.client.units.Length
import androidx.health.connect.client.units.Percentage
import java.time.Instant
import java.time.LocalDate
import java.time.ZoneId
import java.time.format.DateTimeFormatter

/**
 * Real Android Google Health Connect bridge (`androidx.health.connect:connect-client:1.1.0`).
 * Performs deterministic `clientRecordId` upserts so repeated syncs never create duplicates.
 */
class HealthConnectBridge(private val context: Context) {
    companion object {
        private const val TAG = "SolisHealthConnect"
        private const val PROVIDER_PACKAGE = "com.google.android.apps.healthdata"

        val REQUIRED_PERMISSIONS: Set<String> = setOf(
            HealthPermission.getWritePermission(StepsRecord::class),
            HealthPermission.getWritePermission(HeartRateRecord::class),
            HealthPermission.getWritePermission(SleepSessionRecord::class),
            HealthPermission.getWritePermission(OxygenSaturationRecord::class),
            HealthPermission.getWritePermission(ExerciseSessionRecord::class),
            HealthPermission.getWritePermission(TotalCaloriesBurnedRecord::class),
            HealthPermission.getWritePermission(DistanceRecord::class),
        )
    }

    suspend fun getStatus(): Map<String, Any?> {
        val sdkStatus = HealthConnectClient.getSdkStatus(context, PROVIDER_PACKAGE)
        val availability = when (sdkStatus) {
            HealthConnectClient.SDK_AVAILABLE -> "available"
            HealthConnectClient.SDK_UNAVAILABLE_PROVIDER_UPDATE_REQUIRED -> "update_required"
            else -> "unavailable"
        }
        var grantedCount = 0
        var hasPermissions = false
        if (sdkStatus == HealthConnectClient.SDK_AVAILABLE) {
            try {
                val client = HealthConnectClient.getOrCreate(context)
                val granted = client.permissionController.getGrantedPermissions()
                grantedCount = REQUIRED_PERMISSIONS.count { it in granted }
                hasPermissions = granted.containsAll(REQUIRED_PERMISSIONS)
            } catch (e: Exception) {
                Log.w(TAG, "Failed checking Health Connect permissions: ${e.message}")
            }
        }
        return mapOf(
            "availability" to availability,
            "hasPermissions" to hasPermissions,
            "grantedCount" to grantedCount,
            "requiredCount" to REQUIRED_PERMISSIONS.size,
        )
    }

    /**
     * Inserts/upserts real watch-synced biometric records into Google Health Connect.
     */
    suspend fun pushSyncedHealthData(
        stepsHourly: List<Map<String, Any?>>,
        hrSamples: List<Map<String, Any?>>,
        sleepNights: List<Map<String, Any?>>,
        spo2Samples: List<Map<String, Any?>>,
        workouts: List<Map<String, Any?>>,
    ): Map<String, Any?> {
        val sdkStatus = HealthConnectClient.getSdkStatus(context, PROVIDER_PACKAGE)
        if (sdkStatus != HealthConnectClient.SDK_AVAILABLE) {
            return mapOf("ok" to false, "error" to "Health Connect is not available on this device (status=$sdkStatus)")
        }

        val client = HealthConnectClient.getOrCreate(context)
        val granted = client.permissionController.getGrantedPermissions()
        if (!granted.containsAll(REQUIRED_PERMISSIONS)) {
            return mapOf("ok" to false, "error" to "Health Connect write permissions not granted")
        }

        val zone = ZoneId.systemDefault()
        val fmt = DateTimeFormatter.ofPattern("yyyyMMdd")
        val records = ArrayList<Record>()

        // 1. Hourly Steps + Distance + Calories
        for (row in stepsHourly) {
            val dateKey = row["dateKey"] as? String ?: continue
            val hour = (row["hour"] as? Number)?.toInt() ?: continue
            val steps = (row["steps"] as? Number)?.toLong() ?: continue
            if (steps <= 0L) continue
            val date = runCatching { LocalDate.parse(dateKey, fmt) }.getOrNull() ?: continue
            val startZdt = date.atTime(hour.coerceIn(0, 23), 0).atZone(zone)
            val endZdt = startZdt.plusMinutes(59).plusSeconds(59)
            val key = "solis_step_${dateKey}_$hour"
            records.add(
                StepsRecord(
                    startTime = startZdt.toInstant(),
                    startZoneOffset = startZdt.offset,
                    endTime = endZdt.toInstant(),
                    endZoneOffset = endZdt.offset,
                    count = steps,
                    metadata = Metadata.manualEntry(clientRecordId = key),
                )
            )
            val distKm = (row["distanceKm"] as? Number)?.toDouble() ?: 0.0
            if (distKm > 0.01) {
                records.add(
                    DistanceRecord(
                        startTime = startZdt.toInstant(),
                        startZoneOffset = startZdt.offset,
                        endTime = endZdt.toInstant(),
                        endZoneOffset = endZdt.offset,
                        distance = Length.kilometers(distKm),
                        metadata = Metadata.manualEntry(clientRecordId = "solis_dist_${dateKey}_$hour"),
                    )
                )
            }
            val kcal = (row["calories"] as? Number)?.toDouble() ?: 0.0
            if (kcal > 0.5) {
                records.add(
                    TotalCaloriesBurnedRecord(
                        startTime = startZdt.toInstant(),
                        startZoneOffset = startZdt.offset,
                        endTime = endZdt.toInstant(),
                        endZoneOffset = endZdt.offset,
                        energy = Energy.kilocalories(kcal),
                        metadata = Metadata.manualEntry(clientRecordId = "solis_kcal_${dateKey}_$hour"),
                    )
                )
            }
        }

        // 2. 24h Heart Rate samples (grouped by dateKey)
        val hrByDay = hrSamples.groupBy { it["dateKey"] as? String ?: "" }
        for ((dateKey, dayRows) in hrByDay) {
            if (dateKey.length != 8 || dayRows.isEmpty()) continue
            val date = runCatching { LocalDate.parse(dateKey, fmt) }.getOrNull() ?: continue
            val hcSamples = dayRows.mapNotNull { row ->
                val minOfDay = (row["minuteOfDay"] as? Number)?.toInt() ?: return@mapNotNull null
                val bpm = (row["bpm"] as? Number)?.toLong() ?: return@mapNotNull null
                if (bpm !in 30L..230L) return@mapNotNull null
                val zdt = date.atStartOfDay(zone).plusMinutes(minOfDay.toLong())
                HeartRateRecord.Sample(time = zdt.toInstant(), beatsPerMinute = bpm)
            }.sortedBy { it.time }
            if (hcSamples.isEmpty()) continue
            val first = hcSamples.first().time
            val last = hcSamples.last().time.let { if (it == first) first.plusSeconds(60) else it }
            val offset = zone.rules.getOffset(first)
            records.add(
                HeartRateRecord(
                    startTime = first,
                    startZoneOffset = offset,
                    endTime = last,
                    endZoneOffset = zone.rules.getOffset(last),
                    samples = hcSamples,
                    metadata = Metadata.manualEntry(clientRecordId = "solis_hr_$dateKey"),
                )
            )
        }

        // 3. Sleep + REM sessions
        for (night in sleepNights) {
            val dateKey = night["dateKey"] as? String ?: continue
            val date = runCatching { LocalDate.parse(dateKey, fmt) }.getOrNull() ?: continue
            @Suppress("UNCHECKED_CAST")
            val segs = (night["segments"] as? List<Map<String, Any?>>) ?: continue
            if (segs.isEmpty()) continue

            val hcStages = ArrayList<SleepSessionRecord.Stage>()
            var sessionStart: Instant? = null
            var sessionEnd: Instant? = null

            for (seg in segs) {
                val startMin = (seg["startMin"] as? Number)?.toInt() ?: continue
                val durMin = (seg["durationMin"] as? Number)?.toInt() ?: continue
                val stage = (seg["stage"] as? Number)?.toInt() ?: continue
                if (durMin <= 0) continue

                // Bedtime hours >= 18:00 belong to the previous calendar evening of wake-up `dateKey`
                val baseDate = if (startMin >= 18 * 60) date.minusDays(1) else date
                val sInstant = baseDate.atStartOfDay(zone).plusMinutes(startMin.toLong()).toInstant()
                val eInstant = sInstant.plusSeconds(durMin.toLong() * 60L)
                if (sessionStart == null || sInstant.isBefore(sessionStart)) sessionStart = sInstant
                if (sessionEnd == null || eInstant.isAfter(sessionEnd)) sessionEnd = eInstant

                val hcStageType = when (stage) {
                    0 -> SleepSessionRecord.STAGE_TYPE_DEEP
                    1 -> SleepSessionRecord.STAGE_TYPE_LIGHT
                    2 -> SleepSessionRecord.STAGE_TYPE_AWAKE
                    3 -> SleepSessionRecord.STAGE_TYPE_REM
                    else -> SleepSessionRecord.STAGE_TYPE_SLEEPING
                }
                hcStages.add(SleepSessionRecord.Stage(sInstant, eInstant, hcStageType))
            }

            if (sessionStart != null && sessionEnd != null && sessionEnd.isAfter(sessionStart)) {
                records.add(
                    SleepSessionRecord(
                        startTime = sessionStart,
                        startZoneOffset = zone.rules.getOffset(sessionStart),
                        endTime = sessionEnd,
                        endZoneOffset = zone.rules.getOffset(sessionEnd),
                        title = "SOLIS · QCY Watch GTS",
                        stages = hcStages.sortedBy { it.startTime },
                        metadata = Metadata.manualEntry(clientRecordId = "solis_sleep_$dateKey"),
                    )
                )
            }
        }

        // 4. SpO2 samples
        for (row in spo2Samples) {
            val dateKey = row["dateKey"] as? String ?: continue
            val minOfDay = (row["minuteOfDay"] as? Number)?.toInt() ?: continue
            val spo2 = (row["spo2"] as? Number)?.toDouble() ?: continue
            if (spo2 < 70.0 || spo2 > 100.0) continue
            val date = runCatching { LocalDate.parse(dateKey, fmt) }.getOrNull() ?: continue
            val zdt = date.atStartOfDay(zone).plusMinutes(minOfDay.toLong())
            records.add(
                OxygenSaturationRecord(
                    time = zdt.toInstant(),
                    zoneOffset = zdt.offset,
                    percentage = Percentage(spo2),
                    metadata = Metadata.manualEntry(clientRecordId = "solis_spo2_${dateKey}_$minOfDay"),
                )
            )
        }

        // 5. Workouts
        for (w in workouts) {
            val id = w["id"] as? String ?: continue
            val sportId = (w["sportId"] as? Number)?.toInt() ?: 0
            val startMs = (w["startMs"] as? Number)?.toLong() ?: continue
            val durSec = (w["durationSec"] as? Number)?.toLong() ?: continue
            if (startMs <= 0L || durSec <= 10L) continue
            val startInst = Instant.ofEpochMilli(startMs)
            val endInst = startInst.plusSeconds(durSec)
            records.add(
                ExerciseSessionRecord(
                    startTime = startInst,
                    startZoneOffset = zone.rules.getOffset(startInst),
                    endTime = endInst,
                    endZoneOffset = zone.rules.getOffset(endInst),
                    exerciseType = mapSportIdToHealthConnect(sportId),
                    title = (w["sportName"] as? String) ?: "SOLIS Antrenman",
                    metadata = Metadata.manualEntry(clientRecordId = "solis_workout_$id"),
                )
            )
        }

        if (records.isEmpty()) {
            return mapOf("ok" to true, "insertedCount" to 0)
        }

        return try {
            var totalInserted = 0
            // Batch in chunks of 100 to respect Health Connect IPC limits
            for (batch in records.chunked(100)) {
                client.insertRecords(batch)
                totalInserted += batch.size
            }
            Log.i(TAG, "Synced $totalInserted records to Google Health Connect")
            mapOf("ok" to true, "insertedCount" to totalInserted)
        } catch (e: Exception) {
            Log.e(TAG, "Health Connect insertRecords failed: ${e.message}")
            mapOf("ok" to false, "error" to (e.message ?: "Health Connect insert failed"))
        }
    }

    private fun mapSportIdToHealthConnect(sportId: Int): Int = when (sportId) {
        1, 27, 36, 115, 129, 130, 166 -> ExerciseSessionRecord.EXERCISE_TYPE_RUNNING
        21 -> ExerciseSessionRecord.EXERCISE_TYPE_RUNNING_TREADMILL
        2, 123, 134 -> ExerciseSessionRecord.EXERCISE_TYPE_BIKING
        18 -> ExerciseSessionRecord.EXERCISE_TYPE_BIKING_STATIONARY
        4, 207, 208, 209, 210 -> ExerciseSessionRecord.EXERCISE_TYPE_SWIMMING_POOL
        141 -> ExerciseSessionRecord.EXERCISE_TYPE_SWIMMING_OPEN_WATER
        9, 26, 35 -> ExerciseSessionRecord.EXERCISE_TYPE_WALKING
        8, 43, 111 -> ExerciseSessionRecord.EXERCISE_TYPE_HIKING
        5 -> ExerciseSessionRecord.EXERCISE_TYPE_BADMINTON
        6 -> ExerciseSessionRecord.EXERCISE_TYPE_TABLE_TENNIS
        7 -> ExerciseSessionRecord.EXERCISE_TYPE_TENNIS
        10 -> ExerciseSessionRecord.EXERCISE_TYPE_BASKETBALL
        11, 118 -> ExerciseSessionRecord.EXERCISE_TYPE_SOCCER
        12 -> ExerciseSessionRecord.EXERCISE_TYPE_BASEBALL
        13, 119 -> ExerciseSessionRecord.EXERCISE_TYPE_VOLLEYBALL
        14 -> ExerciseSessionRecord.EXERCISE_TYPE_CRICKET
        15, 74, 197 -> ExerciseSessionRecord.EXERCISE_TYPE_RUGBY
        17, 56, 57, 76, 120, 135, 149, 157, 182, 189, 190 -> ExerciseSessionRecord.EXERCISE_TYPE_DANCING
        19, 168, 169, 170, 171, 172, 173, 174 -> ExerciseSessionRecord.EXERCISE_TYPE_YOGA
        22 -> ExerciseSessionRecord.EXERCISE_TYPE_GYMNASTICS
        28, 51, 52, 80, 152, 153, 155, 187 -> ExerciseSessionRecord.EXERCISE_TYPE_STRENGTH_TRAINING
        31 -> ExerciseSessionRecord.EXERCISE_TYPE_ELLIPTICAL
        34, 58, 138, 176 -> ExerciseSessionRecord.EXERCISE_TYPE_BOXING
        37, 77, 124 -> ExerciseSessionRecord.EXERCISE_TYPE_SKIING
        38 -> ExerciseSessionRecord.EXERCISE_TYPE_ICE_HOCKEY
        41 -> ExerciseSessionRecord.EXERCISE_TYPE_ROWING_MACHINE
        49 -> ExerciseSessionRecord.EXERCISE_TYPE_PILATES
        50, 97 -> ExerciseSessionRecord.EXERCISE_TYPE_HIGH_INTENSITY_INTERVAL_TRAINING
        68 -> ExerciseSessionRecord.EXERCISE_TYPE_SNOWBOARDING
        75, 133 -> ExerciseSessionRecord.EXERCISE_TYPE_GOLF
        else -> ExerciseSessionRecord.EXERCISE_TYPE_OTHER_WORKOUT
    }
}
