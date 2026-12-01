package com.solis.solis_gts.smart

import android.annotation.SuppressLint
import android.content.Context
import android.location.Address
import android.location.Geocoder
import android.location.Location
import android.location.LocationManager
import android.os.Build
import kotlinx.coroutines.suspendCancellableCoroutine
import java.util.Locale
import kotlin.coroutines.resume

/**
 * Lightweight native Android coarse location + reverse-geocoding helper for Weather city detection.
 * Uses Android's built-in [LocationManager] and [Geocoder] — zero external SDK bloat.
 */
object NativeLocationHelper {
    @SuppressLint("MissingPermission")
    suspend fun resolveCurrentCity(context: Context): Map<String, Any?> {
        val lm = context.getSystemService(Context.LOCATION_SERVICE) as? LocationManager
            ?: return mapOf("ok" to false, "error" to "LocationManager unavailable")

        val bestLocation = findBestLastKnown(lm) ?: requestSingleLocation(context, lm)
            ?: return mapOf("ok" to false, "error" to "Konum alınamadı — Konum servisinin açık olduğundan emin ol.")

        val lat = bestLocation.latitude
        val lon = bestLocation.longitude
        val cityName = reverseGeocodeCity(context, lat, lon) ?: "Konumum"

        return mapOf(
            "ok" to true,
            "name" to cityName,
            "latitude" to lat,
            "longitude" to lon,
        )
    }

    @SuppressLint("MissingPermission")
    private fun findBestLastKnown(lm: LocationManager): Location? {
        val providers = buildList {
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
                add(LocationManager.FUSED_PROVIDER)
            }
            add(LocationManager.NETWORK_PROVIDER)
            add(LocationManager.GPS_PROVIDER)
            add(LocationManager.PASSIVE_PROVIDER)
        }
        var best: Location? = null
        for (provider in providers) {
            val loc = try {
                lm.getLastKnownLocation(provider)
            } catch (_: Exception) {
                null
            }
            if (loc != null && (best == null || loc.time > best.time)) {
                best = loc
            }
        }
        return best
    }

    @SuppressLint("MissingPermission")
    private suspend fun requestSingleLocation(
        context: Context,
        lm: LocationManager,
    ): Location? {
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.R) return null
        val provider = when {
            Build.VERSION.SDK_INT >= Build.VERSION_CODES.S &&
                lm.isProviderEnabled(LocationManager.FUSED_PROVIDER) -> LocationManager.FUSED_PROVIDER
            lm.isProviderEnabled(LocationManager.NETWORK_PROVIDER) -> LocationManager.NETWORK_PROVIDER
            lm.isProviderEnabled(LocationManager.GPS_PROVIDER) -> LocationManager.GPS_PROVIDER
            else -> return null
        }
        return suspendCancellableCoroutine { cont ->
            try {
                lm.getCurrentLocation(
                    provider,
                    null,
                    context.mainExecutor,
                ) { loc ->
                    if (cont.isActive) cont.resume(loc)
                }
            } catch (_: Exception) {
                if (cont.isActive) cont.resume(null)
            }
        }
    }

    private suspend fun reverseGeocodeCity(
        context: Context,
        lat: Double,
        lon: Double,
    ): String? {
        if (!Geocoder.isPresent()) return null
        val geocoder = Geocoder(context, Locale("tr", "TR"))
        return try {
            val addr: Address? = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
                suspendCancellableCoroutine { cont ->
                    geocoder.getFromLocation(lat, lon, 1) { list ->
                        if (cont.isActive) cont.resume(list.firstOrNull())
                    }
                }
            } else {
                @Suppress("DEPRECATION")
                geocoder.getFromLocation(lat, lon, 1)?.firstOrNull()
            }
            addr?.adminArea?.takeIf { it.isNotBlank() }
                ?: addr?.locality?.takeIf { it.isNotBlank() }
                ?: addr?.subAdminArea?.takeIf { it.isNotBlank() }
        } catch (_: Exception) {
            null
        }
    }
}
