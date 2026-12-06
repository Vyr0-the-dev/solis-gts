package com.solis.solis_gts.smart

import android.annotation.SuppressLint
import android.content.Context
import android.location.Location
import android.location.LocationListener
import android.location.LocationManager
import android.os.Bundle
import android.os.Looper
import android.os.SystemClock
import android.util.Log
import java.util.concurrent.CopyOnWriteArrayList
import kotlin.math.atan2
import kotlin.math.cos
import kotlin.math.max
import kotlin.math.sin
import kotlin.math.sqrt

data class GpsTrackPoint(
    val lat: Double,
    val lng: Double,
    val altitudeM: Double,
    val speedMps: Double,
    val accuracyM: Double,
    val timestampMs: Long,
    val cumDistanceM: Double,
) {
    fun toMap(): Map<String, Any> = mapOf(
        "lat" to lat,
        "lng" to lng,
        "alt" to altitudeM,
        "speed" to speedMps,
        "acc" to accuracyM,
        "ts" to timestampMs,
        "dist" to cumDistanceM,
    )
}

data class GpsKmSplit(
    val kmIndex: Int,
    val splitDurationSec: Int,
    val paceSecPerKm: Int,
    val elevationGainM: Double,
    val avgHr: Int,
) {
    fun toMap(): Map<String, Any> = mapOf(
        "km" to kmIndex,
        "durationSec" to splitDurationSec,
        "paceSec" to paceSecPerKm,
        "elevGainM" to elevationGainM,
        "avgHr" to avgHr,
    )
}

/**
 * Native Android GPS outdoor workout route tracker.
 * Runs inside [com.solis.solis_gts.ble.GtsForegroundService] so recording continues cleanly
 * even with the screen off or locked, while relaying live metrics to Flutter and via `FD 44` to QCY Watch GTS.
 */
class SolisGpsTracker(
    private val context: Context,
    private val onTick: (Map<String, Any?>) -> Unit,
) {
    companion object {
        private const val TAG = "SolisGpsTracker"
        private const val MAX_ACCURACY_METERS = 38f
        private const val MAX_SPEED_MPS = 36.0 // ~130 km/h sanity cap
        private const val MIN_MOVE_METERS = 1.8
        private const val ELEVATION_DEADBAND_M = 2.5

        fun haversineMeters(lat1: Double, lon1: Double, lat2: Double, lon2: Double): Double {
            val r = 6_371_000.0
            val dLat = Math.toRadians(lat2 - lat1)
            val dLon = Math.toRadians(lon2 - lon1)
            val a = sin(dLat / 2.0) * sin(dLat / 2.0) +
                cos(Math.toRadians(lat1)) * cos(Math.toRadians(lat2)) *
                sin(dLon / 2.0) * sin(dLon / 2.0)
            return 2.0 * r * atan2(sqrt(a), sqrt(max(0.0, 1.0 - a)))
        }

        fun metForSport(sportId: Int, speedKmh: Double): Double = when (sportId) {
            1 -> when {
                speedKmh >= 11.0 -> 11.0
                speedKmh >= 8.0 -> 8.8
                else -> 7.0
            } // Running
            3 -> if (speedKmh >= 5.5) 4.3 else 3.5 // Walking
            5 -> when {
                speedKmh >= 22.0 -> 10.0
                speedKmh >= 16.0 -> 7.5
                else -> 5.8
            } // Cycling
            11 -> 6.0 // Hiking
            else -> 6.5
        }
    }

    @Volatile var isActive: Boolean = false
        private set
    @Volatile var isPaused: Boolean = false
        private set

    private var sportId: Int = 1
    private var weightKg: Double = 70.0
    private var startedEpochMs: Long = 0L
    private var activeStartElapsedMs: Long = 0L
    private var accumulatedElapsedMs: Long = 0L
    private var totalDistanceM: Double = 0.0
    private var totalElevationGainM: Double = 0.0
    private var smoothedAltitudeM: Double? = null
    private var currentSpeedMps: Double = 0.0
    private var maxSpeedMps: Double = 0.0
    private var latestHrBpm: Int = 0
    private var hrSum: Long = 0L
    private var hrCount: Int = 0
    private var maxHrBpm: Int = 0
    private var lastSplitKm: Int = 0
    private var lastSplitElapsedSec: Int = 0
    private var lastSplitElevGainM: Double = 0.0
    private var splitHrSum: Long = 0L
    private var splitHrCount: Int = 0

    private val points = CopyOnWriteArrayList<GpsTrackPoint>()
    private val splits = CopyOnWriteArrayList<GpsKmSplit>()
    private var locationManager: LocationManager? = null

    private val locationListener = object : LocationListener {
        override fun onLocationChanged(location: Location) {
            handleLocation(location)
        }

        @Deprecated("Deprecated in Android API 29")
        override fun onStatusChanged(provider: String?, status: Int, extras: Bundle?) {}
        override fun onProviderEnabled(provider: String) {}
        override fun onProviderDisabled(provider: String) {}
    }

    fun recordLiveHeartRate(bpm: Int) {
        if (!isActive || isPaused || bpm !in 35..230) return
        latestHrBpm = bpm
        hrSum += bpm
        hrCount += 1
        if (bpm > maxHrBpm) maxHrBpm = bpm
        splitHrSum += bpm
        splitHrCount += 1
    }

    @SuppressLint("MissingPermission")
    @Synchronized
    fun start(sportId: Int, weightKg: Double = 70.0): Map<String, Any?> {
        stopLocationUpdates()
        this.sportId = sportId
        this.weightKg = weightKg.coerceIn(30.0, 200.0)
        startedEpochMs = System.currentTimeMillis()
        activeStartElapsedMs = SystemClock.elapsedRealtime()
        accumulatedElapsedMs = 0L
        totalDistanceM = 0.0
        totalElevationGainM = 0.0
        smoothedAltitudeM = null
        currentSpeedMps = 0.0
        maxSpeedMps = 0.0
        latestHrBpm = 0
        hrSum = 0L
        hrCount = 0
        maxHrBpm = 0
        lastSplitKm = 0
        lastSplitElapsedSec = 0
        lastSplitElevGainM = 0.0
        splitHrSum = 0L
        splitHrCount = 0
        points.clear()
        splits.clear()

        val lm = context.getSystemService(Context.LOCATION_SERVICE) as? LocationManager
            ?: return mapOf("ok" to false, "error" to "LocationManager unavailable")
        locationManager = lm

        var registered = false
        try {
            if (lm.isProviderEnabled(LocationManager.GPS_PROVIDER)) {
                lm.requestLocationUpdates(LocationManager.GPS_PROVIDER, 1_000L, 1.5f, locationListener, Looper.getMainLooper())
                registered = true
            }
        } catch (e: Exception) {
            Log.w(TAG, "GPS_PROVIDER registration failed: ${e.message}")
        }
        try {
            if (lm.isProviderEnabled(LocationManager.NETWORK_PROVIDER)) {
                lm.requestLocationUpdates(LocationManager.NETWORK_PROVIDER, 3_000L, 5f, locationListener, Looper.getMainLooper())
                registered = true
            }
        } catch (e: Exception) {
            Log.w(TAG, "NETWORK_PROVIDER registration failed: ${e.message}")
        }

        if (!registered) {
            return mapOf("ok" to false, "error" to "GPS konumu açılamadı — Konum iznini ve GPS servisini kontrol et.")
        }

        isActive = true
        isPaused = false
        // Seed initial last-known location if recent (< 60s)
        try {
            val seed = lm.getLastKnownLocation(LocationManager.GPS_PROVIDER)
                ?: lm.getLastKnownLocation(LocationManager.NETWORK_PROVIDER)
            if (seed != null && (System.currentTimeMillis() - seed.time) < 60_000L && seed.accuracy <= 60f) {
                handleLocation(seed)
            }
        } catch (_: Exception) {
        }

        val snap = snapshot(includePoints = true)
        onTick(snap)
        return mapOf("ok" to true, "state" to snap)
    }

    @Synchronized
    fun pause(): Map<String, Any?> {
        if (!isActive || isPaused) return mapOf("ok" to true, "state" to snapshot(includePoints = false))
        accumulatedElapsedMs += SystemClock.elapsedRealtime() - activeStartElapsedMs
        isPaused = true
        currentSpeedMps = 0.0
        val snap = snapshot(includePoints = false)
        onTick(snap)
        return mapOf("ok" to true, "state" to snap)
    }

    @Synchronized
    fun resume(): Map<String, Any?> {
        if (!isActive || !isPaused) return mapOf("ok" to true, "state" to snapshot(includePoints = false))
        activeStartElapsedMs = SystemClock.elapsedRealtime()
        isPaused = false
        val snap = snapshot(includePoints = false)
        onTick(snap)
        return mapOf("ok" to true, "state" to snap)
    }

    @Synchronized
    fun stop(): Map<String, Any?> {
        if (isActive && !isPaused) {
            accumulatedElapsedMs += SystemClock.elapsedRealtime() - activeStartElapsedMs
        }
        stopLocationUpdates()
        val finalSnap = snapshot(includePoints = true).toMutableMap()
        finalSnap["isActive"] = false
        finalSnap["isPaused"] = false
        finalSnap["endedAtMs"] = System.currentTimeMillis()
        isActive = false
        isPaused = false
        onTick(finalSnap)
        return mapOf("ok" to true, "workout" to finalSnap)
    }

    fun emitPeriodicTick(): Map<String, Any?>? {
        if (!isActive) return null
        val snap = snapshot(includePoints = false)
        onTick(snap)
        return snap
    }

    fun elapsedSeconds(): Int {
        if (!isActive && accumulatedElapsedMs == 0L) return 0
        val totalMs = if (isActive && !isPaused) {
            accumulatedElapsedMs + (SystemClock.elapsedRealtime() - activeStartElapsedMs)
        } else {
            accumulatedElapsedMs
        }
        return (totalMs / 1000L).toInt().coerceAtLeast(0)
    }

    fun snapshot(includePoints: Boolean = true): Map<String, Any?> {
        val elapsedSec = elapsedSeconds()
        val distKm = totalDistanceM / 1000.0
        val avgSpeedKmh = if (elapsedSec > 0 && distKm > 0.005) distKm / (elapsedSec / 3600.0) else 0.0
        val curSpeedKmh = if (isPaused) 0.0 else currentSpeedMps * 3.6
        val avgPaceSec = if (distKm >= 0.02 && elapsedSec > 0) (elapsedSec / distKm).toInt().coerceIn(60, 3600) else 0
        val curPaceSec = if (!isPaused && currentSpeedMps > 0.35) (1000.0 / currentSpeedMps).toInt().coerceIn(60, 3600) else 0
        val met = metForSport(sportId, if (avgSpeedKmh > 0.5) avgSpeedKmh else curSpeedKmh)
        val calories = (met * weightKg * (elapsedSec / 3600.0)).toInt().coerceAtLeast(0)
        val avgHr = if (hrCount > 0) (hrSum / hrCount).toInt() else 0

        val out = LinkedHashMap<String, Any?>()
        out["type"] = "gps_workout_tick"
        out["isActive"] = isActive
        out["isPaused"] = isPaused
        out["sportId"] = sportId
        out["startedAtMs"] = startedEpochMs
        out["durationSec"] = elapsedSec
        out["distanceMeters"] = totalDistanceM
        out["distanceKm"] = distKm
        out["currentSpeedKmh"] = curSpeedKmh
        out["avgSpeedKmh"] = avgSpeedKmh
        out["maxSpeedKmh"] = maxSpeedMps * 3.6
        out["currentPaceSec"] = curPaceSec
        out["avgPaceSec"] = avgPaceSec
        out["elevationGainM"] = totalElevationGainM
        out["calories"] = calories
        out["latestHr"] = latestHrBpm
        out["avgHr"] = avgHr
        out["maxHr"] = maxHrBpm
        out["pointCount"] = points.size
        out["lastPoint"] = points.lastOrNull()?.toMap()
        out["splits"] = splits.map { it.toMap() }
        if (includePoints) {
            out["points"] = points.map { it.toMap() }
        }
        return out
    }

    private fun handleLocation(loc: Location) {
        if (!isActive || isPaused) return
        if (loc.hasAccuracy() && loc.accuracy > MAX_ACCURACY_METERS) return

        val nowMs = System.currentTimeMillis()
        val prev = points.lastOrNull()
        if (prev != null) {
            val deltaM = haversineMeters(prev.lat, prev.lng, loc.latitude, loc.longitude)
            val dtSec = ((nowMs - prev.timestampMs).coerceAtLeast(500L)) / 1000.0
            val derivedSpeed = deltaM / dtSec
            if (derivedSpeed > MAX_SPEED_MPS) return
            if (deltaM < MIN_MOVE_METERS) return
            totalDistanceM += deltaM
            currentSpeedMps = if (loc.hasSpeed() && loc.speed > 0.2f) loc.speed.toDouble() else derivedSpeed
            if (currentSpeedMps > maxSpeedMps && currentSpeedMps < MAX_SPEED_MPS) {
                maxSpeedMps = currentSpeedMps
            }
        } else {
            currentSpeedMps = if (loc.hasSpeed() && loc.speed > 0.2f) loc.speed.toDouble() else 0.0
        }

        val alt = if (loc.hasAltitude()) loc.altitude else (smoothedAltitudeM ?: 0.0)
        val prevSmooth = smoothedAltitudeM
        if (prevSmooth == null) {
            smoothedAltitudeM = alt
        } else {
            val nextSmooth = prevSmooth * 0.75 + alt * 0.25
            val dAlt = nextSmooth - prevSmooth
            if (dAlt > ELEVATION_DEADBAND_M) {
                totalElevationGainM += dAlt
                smoothedAltitudeM = nextSmooth
            } else if (dAlt < -ELEVATION_DEADBAND_M) {
                smoothedAltitudeM = nextSmooth
            }
        }

        points.add(
            GpsTrackPoint(
                lat = loc.latitude,
                lng = loc.longitude,
                altitudeM = alt,
                speedMps = currentSpeedMps,
                accuracyM = loc.accuracy.toDouble(),
                timestampMs = nowMs,
                cumDistanceM = totalDistanceM,
            )
        )

        // Record automatic 1-km splits (Strava style)
        val completedKm = (totalDistanceM / 1000.0).toInt()
        if (completedKm > lastSplitKm) {
            val nowElapsed = elapsedSeconds()
            val splitDur = (nowElapsed - lastSplitElapsedSec).coerceAtLeast(1)
            val splitElev = (totalElevationGainM - lastSplitElevGainM).coerceAtLeast(0.0)
            val splitHr = if (splitHrCount > 0) (splitHrSum / splitHrCount).toInt() else latestHrBpm
            splits.add(
                GpsKmSplit(
                    kmIndex = completedKm,
                    splitDurationSec = splitDur,
                    paceSecPerKm = splitDur,
                    elevationGainM = splitElev,
                    avgHr = splitHr,
                )
            )
            lastSplitKm = completedKm
            lastSplitElapsedSec = nowElapsed
            lastSplitElevGainM = totalElevationGainM
            splitHrSum = 0L
            splitHrCount = 0
        }

        onTick(snapshot(includePoints = false))
    }

    private fun stopLocationUpdates() {
        try {
            locationManager?.removeUpdates(locationListener)
        } catch (_: Exception) {
        }
    }
}
