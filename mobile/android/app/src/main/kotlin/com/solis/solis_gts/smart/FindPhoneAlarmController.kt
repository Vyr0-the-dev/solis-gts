package com.solis.solis_gts.smart

import android.content.Context
import android.hardware.camera2.CameraCharacteristics
import android.hardware.camera2.CameraManager
import android.media.AudioAttributes
import android.media.AudioManager
import android.media.Ringtone
import android.media.RingtoneManager
import android.os.Build
import android.os.VibrationEffect
import android.os.Vibrator
import android.os.VibratorManager
import android.util.Log
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.delay
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch

/**
 * Triggers loud alarm sound (bypassing Silent/Vibrate via USAGE_ALARM), haptic vibration,
 * and rear flashlight strobe when QCY Watch GTS sends `D1 0A` ("Find Phone").
 */
class FindPhoneAlarmController(private val context: Context) {
    companion object {
        private const val TAG = "SolisFindPhone"
        private const val MAX_RING_MS = 40_000L
    }

    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.Main)
    private var ringtone: Ringtone? = null
    private var strobeJob: Job? = null
    private var originalAlarmVol: Int? = null
    @Volatile var isRinging: Boolean = false
        private set

    fun startRinging(onStateChanged: (Boolean) -> Unit) {
        if (isRinging) return
        isRinging = true
        onStateChanged(true)

        try {
            val audio = context.getSystemService(Context.AUDIO_SERVICE) as AudioManager
            originalAlarmVol = audio.getStreamVolume(AudioManager.STREAM_ALARM)
            val maxVol = audio.getStreamMaxVolume(AudioManager.STREAM_ALARM)
            audio.setStreamVolume(AudioManager.STREAM_ALARM, (maxVol * 0.85).toInt().coerceAtLeast(1), 0)

            val uri = RingtoneManager.getDefaultUri(RingtoneManager.TYPE_ALARM)
                ?: RingtoneManager.getDefaultUri(RingtoneManager.TYPE_RINGTONE)
            val rt = RingtoneManager.getRingtone(context, uri)
            rt?.audioAttributes = AudioAttributes.Builder()
                .setUsage(AudioAttributes.USAGE_ALARM)
                .setContentType(AudioAttributes.CONTENT_TYPE_SONIFICATION)
                .build()
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.P) {
                rt?.isLooping = true
            }
            rt?.play()
            ringtone = rt
        } catch (e: Exception) {
            Log.w(TAG, "Alarm audio error: ${e.message}")
        }

        startVibration()

        strobeJob?.cancel()
        strobeJob = scope.launch {
            val camMgr = context.getSystemService(Context.CAMERA_SERVICE) as? CameraManager
            val rearFlashId = findRearFlashCameraId(camMgr)
            val startMs = System.currentTimeMillis()
            var torchOn = false
            try {
                while (isActive && isRinging && (System.currentTimeMillis() - startMs) < MAX_RING_MS) {
                    if (camMgr != null && rearFlashId != null) {
                        torchOn = !torchOn
                        try {
                            camMgr.setTorchMode(rearFlashId, torchOn)
                        } catch (_: Exception) {
                        }
                    }
                    delay(360L)
                }
            } finally {
                if (camMgr != null && rearFlashId != null) {
                    try {
                        camMgr.setTorchMode(rearFlashId, false)
                    } catch (_: Exception) {
                    }
                }
                if (isRinging) {
                    stopRinging(onStateChanged)
                }
            }
        }
    }

    fun stopRinging(onStateChanged: (Boolean) -> Unit) {
        if (!isRinging) return
        isRinging = false
        strobeJob?.cancel()
        strobeJob = null

        try {
            ringtone?.stop()
        } catch (_: Exception) {
        }
        ringtone = null

        try {
            val prevVol = originalAlarmVol
            if (prevVol != null) {
                val audio = context.getSystemService(Context.AUDIO_SERVICE) as AudioManager
                audio.setStreamVolume(AudioManager.STREAM_ALARM, prevVol, 0)
            }
        } catch (_: Exception) {
        }
        originalAlarmVol = null

        stopVibration()
        onStateChanged(false)
    }

    private fun startVibration() {
        try {
            val pattern = longArrayOf(0, 450, 250, 450, 250)
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
                val vm = context.getSystemService(Context.VIBRATOR_MANAGER_SERVICE) as VibratorManager
                vm.defaultVibrator.vibrate(VibrationEffect.createWaveform(pattern, 0))
            } else {
                @Suppress("DEPRECATION")
                val v = context.getSystemService(Context.VIBRATOR_SERVICE) as Vibrator
                v.vibrate(VibrationEffect.createWaveform(pattern, 0))
            }
        } catch (_: Exception) {
        }
    }

    private fun stopVibration() {
        try {
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
                val vm = context.getSystemService(Context.VIBRATOR_MANAGER_SERVICE) as VibratorManager
                vm.defaultVibrator.cancel()
            } else {
                @Suppress("DEPRECATION")
                val v = context.getSystemService(Context.VIBRATOR_SERVICE) as Vibrator
                v.cancel()
            }
        } catch (_: Exception) {
        }
    }

    private fun findRearFlashCameraId(camMgr: CameraManager?): String? {
        if (camMgr == null) return null
        return try {
            camMgr.cameraIdList.firstOrNull { id ->
                val chars = camMgr.getCameraCharacteristics(id)
                val hasFlash = chars.get(CameraCharacteristics.FLASH_INFO_AVAILABLE) == true
                val facingBack = chars.get(CameraCharacteristics.LENS_FACING) == CameraCharacteristics.LENS_FACING_BACK
                hasFlash && facingBack
            }
        } catch (_: Exception) {
            null
        }
    }
}
