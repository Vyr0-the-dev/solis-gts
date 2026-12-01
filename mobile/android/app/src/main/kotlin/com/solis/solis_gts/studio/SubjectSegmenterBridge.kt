package com.solis.solis_gts.studio

import android.content.Context
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.Canvas
import android.graphics.ImageDecoder
import android.graphics.Rect
import android.os.Build
import android.util.Log
import com.google.android.gms.common.moduleinstall.ModuleInstall
import com.google.android.gms.common.moduleinstall.ModuleInstallRequest
import com.google.mlkit.vision.common.InputImage
import com.google.mlkit.vision.segmentation.Segmentation
import com.google.mlkit.vision.segmentation.selfie.SelfieSegmenterOptions
import com.google.mlkit.vision.segmentation.subject.SubjectSegmentation
import com.google.mlkit.vision.segmentation.subject.SubjectSegmenterOptions
import kotlinx.coroutines.suspendCancellableCoroutine
import java.io.File
import kotlin.coroutines.resume
import kotlin.math.min
import kotlin.math.roundToInt

/**
 * Dual-engine on-device ML Kit Segmentation bridge for SOLIS Depth Studio (`Type 49`):
 *  1. Primary: Google Play Services ML Kit Subject Segmentation (segments ANY subject:
 *     people, pets, cars, objects, statues). Automatically triggers GMS `ModuleInstall` if not yet cached.
 *  2. Instant Offline Fallback: Bundled ML Kit Selfie/Person Segmentation (`segmentation-selfie`)
 *     so users ALWAYS get an immediate crisp foreground cutout even on the very first run!
 */
class SubjectSegmenterBridge(private val context: Context) {
    companion object {
        private const val TAG = "SolisDepthStudio"
        const val TARGET_W = 240
        const val TARGET_H = 280
        private const val SEG_SCALE = 2
    }

    suspend fun segmentPhoto(imagePath: String): Map<String, Any?> {
        val file = File(imagePath)
        if (!file.exists()) {
            return mapOf("ok" to false, "error" to "Image file not found: $imagePath")
        }

        val sourceBitmap = try {
            loadOrientedBitmap(file)
        } catch (e: Exception) {
            return mapOf("ok" to false, "error" to "Could not decode image: ${e.message}")
        } ?: return mapOf("ok" to false, "error" to "Decoded bitmap was null")

        val segW = TARGET_W * SEG_SCALE
        val segH = TARGET_H * SEG_SCALE
        val croppedHi = centerCropScale(sourceBitmap, segW, segH)
        if (croppedHi !== sourceBitmap) {
            sourceBitmap.recycle()
        }

        val cropped240 = Bitmap.createScaledBitmap(croppedHi, TARGET_W, TARGET_H, true)
        val bgRgba = bitmapToRgba(cropped240)
        cropped240.recycle()

        var maskWarning: String? = null
        var engineUsed = "subject_mlkit"
        var fgMask: ByteArray

        try {
            fgMask = runSubjectSegmentation(croppedHi, segW, segH)
            if (computeCoverage(fgMask) < 0.015) {
                // If Subject Segmentation found nothing, cross-check with bundled person segmenter
                val fallback = runBundledSelfieSegmentation(croppedHi)
                if (computeCoverage(fallback) > computeCoverage(fgMask)) {
                    fgMask = fallback
                    engineUsed = "selfie_offline"
                }
            }
        } catch (e: Exception) {
            Log.w(TAG, "Primary Subject Segmentation unavailable (${e.message}); falling back to bundled offline segmenter")
            requestSubjectModuleInstallAsync()
            fgMask = try {
                engineUsed = "selfie_offline"
                val fb = runBundledSelfieSegmentation(croppedHi)
                if (computeCoverage(fb) < 0.015) {
                    maskWarning = "Genel nesne modeli arka planda indiriliyor (ilk sefer ~10 sn). Portre fotoğrafları şu an anında kesilir; birazdan tekrar dene."
                }
                fb
            } catch (e2: Exception) {
                Log.e(TAG, "Fallback segmenter also failed: ${e2.message}")
                maskWarning = e2.message ?: "Segmentation failed"
                ByteArray(TARGET_W * TARGET_H)
            }
        } finally {
            croppedHi.recycle()
        }

        val coverage = computeCoverage(fgMask)
        Log.i(TAG, "Segmentation completed: engine=$engineUsed coverage=${"%.3f".format(coverage)} warning=$maskWarning")
        return mapOf(
            "ok" to true,
            "width" to TARGET_W,
            "height" to TARGET_H,
            "bgRgba" to bgRgba,
            "fgMask" to fgMask,
            "subjectCoverage" to coverage,
            "engine" to engineUsed,
            "maskWarning" to maskWarning,
        )
    }

    private fun computeCoverage(mask: ByteArray): Double {
        var count = 0
        for (b in mask) {
            if ((b.toInt() and 0xFF) >= 140) count++
        }
        return count.toDouble() / (TARGET_W * TARGET_H).toDouble()
    }

    fun requestSubjectModuleInstallAsync() {
        try {
            val client = SubjectSegmentation.getClient(
                SubjectSegmenterOptions.Builder().enableForegroundConfidenceMask().build(),
            )
            val req = ModuleInstallRequest.newBuilder().addApi(client).build()
            ModuleInstall.getClient(context)
                .installModules(req)
                .addOnSuccessListener { resp ->
                    Log.i(TAG, "GMS Subject Segmentation module status: alreadyInstalled=${resp.areModulesAlreadyInstalled()}")
                }
                .addOnFailureListener { err ->
                    Log.w(TAG, "GMS Subject Segmentation install listener failed: ${err.message}")
                }
        } catch (e: Exception) {
            Log.w(TAG, "Could not request GMS Subject Segmentation install: ${e.message}")
        }
    }

    private suspend fun runSubjectSegmentation(
        bitmap: Bitmap,
        segW: Int,
        segH: Int,
    ): ByteArray = suspendCancellableCoroutine { cont ->
        val options = SubjectSegmenterOptions.Builder()
            .enableForegroundConfidenceMask()
            .build()
        val segmenter = SubjectSegmentation.getClient(options)
        val inputImage = InputImage.fromBitmap(bitmap, 0)

        segmenter.process(inputImage)
            .addOnSuccessListener { result ->
                try {
                    val confBuffer = result.foregroundConfidenceMask
                    val maskOut = ByteArray(TARGET_W * TARGET_H)
                    if (confBuffer != null) {
                        confBuffer.rewind()
                        val hiFloats = FloatArray(segW * segH)
                        val count = min(confBuffer.remaining(), hiFloats.size)
                        confBuffer.get(hiFloats, 0, count)

                        for (y in 0 until TARGET_H) {
                            val sy = y * SEG_SCALE
                            for (x in 0 until TARGET_W) {
                                val sx = x * SEG_SCALE
                                val avg = (
                                    hiFloats[sy * segW + sx] +
                                        hiFloats[sy * segW + sx + 1] +
                                        hiFloats[(sy + 1) * segW + sx] +
                                        hiFloats[(sy + 1) * segW + sx + 1]
                                    ) * 0.25f
                                maskOut[y * TARGET_W + x] = (avg.coerceIn(0f, 1f) * 255f).roundToInt().toByte()
                            }
                        }
                    }
                    segmenter.close()
                    if (cont.isActive) cont.resume(maskOut)
                } catch (e: Exception) {
                    segmenter.close()
                    if (cont.isActive) cont.resumeWith(Result.failure(e))
                }
            }
            .addOnFailureListener { err ->
                segmenter.close()
                if (cont.isActive) cont.resumeWith(Result.failure(err))
            }
    }

    private suspend fun runBundledSelfieSegmentation(
        bitmap: Bitmap,
    ): ByteArray = suspendCancellableCoroutine { cont ->
        val options = SelfieSegmenterOptions.Builder()
            .setDetectorMode(SelfieSegmenterOptions.SINGLE_IMAGE_MODE)
            .build()
        val segmenter = Segmentation.getClient(options)
        val inputImage = InputImage.fromBitmap(bitmap, 0)

        segmenter.process(inputImage)
            .addOnSuccessListener { mask ->
                try {
                    val mw = mask.width
                    val mh = mask.height
                    val buf = mask.buffer
                    buf.rewind()
                    val floats = FloatArray(mw * mh)
                    for (i in floats.indices) {
                        floats[i] = if (buf.remaining() >= 4) buf.float else 0f
                    }
                    val out = ByteArray(TARGET_W * TARGET_H)
                    for (y in 0 until TARGET_H) {
                        val sy = ((y.toFloat() / TARGET_H) * mh).toInt().coerceIn(0, mh - 1)
                        for (x in 0 until TARGET_W) {
                            val sx = ((x.toFloat() / TARGET_W) * mw).toInt().coerceIn(0, mw - 1)
                            val conf = floats[sy * mw + sx].coerceIn(0f, 1f)
                            out[y * TARGET_W + x] = (conf * 255f).roundToInt().toByte()
                        }
                    }
                    segmenter.close()
                    if (cont.isActive) cont.resume(out)
                } catch (e: Exception) {
                    segmenter.close()
                    if (cont.isActive) cont.resumeWith(Result.failure(e))
                }
            }
            .addOnFailureListener { err ->
                segmenter.close()
                if (cont.isActive) cont.resumeWith(Result.failure(err))
            }
    }

    private fun loadOrientedBitmap(file: File): Bitmap? {
        return if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.P) {
            val source = ImageDecoder.createSource(file)
            ImageDecoder.decodeBitmap(source) { decoder, info, _ ->
                decoder.allocator = ImageDecoder.ALLOCATOR_SOFTWARE
                decoder.isMutableRequired = false
                val maxDim = maxOf(info.size.width, info.size.height)
                if (maxDim > 1440) {
                    val scale = 1440f / maxDim.toFloat()
                    decoder.setTargetSize(
                        (info.size.width * scale).roundToInt().coerceAtLeast(1),
                        (info.size.height * scale).roundToInt().coerceAtLeast(1),
                    )
                }
            }
        } else {
            BitmapFactory.decodeFile(file.absolutePath)
        }
    }

    private fun centerCropScale(src: Bitmap, dstW: Int, dstH: Int): Bitmap {
        val targetAspect = dstW.toFloat() / dstH.toFloat()
        val srcAspect = src.width.toFloat() / src.height.toFloat()

        val cropRect = if (srcAspect > targetAspect) {
            val cropW = (src.height * targetAspect).roundToInt().coerceAtMost(src.width)
            val left = (src.width - cropW) / 2
            Rect(left, 0, left + cropW, src.height)
        } else {
            val cropH = (src.width / targetAspect).roundToInt().coerceAtMost(src.height)
            val top = ((src.height - cropH) * 0.38f).roundToInt().coerceIn(0, src.height - cropH)
            Rect(0, top, src.width, top + cropH)
        }

        val out = Bitmap.createBitmap(dstW, dstH, Bitmap.Config.ARGB_8888)
        val canvas = Canvas(out)
        val paint = android.graphics.Paint(android.graphics.Paint.FILTER_BITMAP_FLAG)
        canvas.drawBitmap(src, cropRect, Rect(0, 0, dstW, dstH), paint)
        return out
    }

    private fun bitmapToRgba(bitmap: Bitmap): ByteArray {
        val w = bitmap.width
        val h = bitmap.height
        val pixels = IntArray(w * h)
        bitmap.getPixels(pixels, 0, w, 0, 0, w, h)
        val rgba = ByteArray(w * h * 4)
        for (i in pixels.indices) {
            val argb = pixels[i]
            val o = i * 4
            rgba[o] = ((argb shr 16) and 0xFF).toByte()
            rgba[o + 1] = ((argb shr 8) and 0xFF).toByte()
            rgba[o + 2] = (argb and 0xFF).toByte()
            rgba[o + 3] = 0xFF.toByte()
        }
        return rgba
    }
}
