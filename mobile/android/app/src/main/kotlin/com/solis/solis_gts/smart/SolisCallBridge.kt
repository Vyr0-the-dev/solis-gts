package com.solis.solis_gts.smart

import android.Manifest
import android.annotation.SuppressLint
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Build
import android.provider.ContactsContract
import android.telecom.TelecomManager
import android.telephony.SmsManager
import android.telephony.TelephonyManager
import android.util.Log
import androidx.core.content.ContextCompat

/**
 * Native Android Incoming Call + Watch Call Reject / Silence + Quick SMS Reply bridge.
 *
 * Matches official QCY App WA22GTSA live snoop captures (`btsnoop_full.txt`):
 *  - Incoming ringing -> push `45 FA <phone>`, `C5` caller name (type=0), `AB` ring vibrate
 *  - Answered / Ended -> push `C1 04` off-hook
 *  - Watch `D1 02`    -> `TelecomManager.endCall()`
 *  - Watch `D1 12 02` -> `TelecomManager.silenceRinger()`
 *  - Watch `0x52`     -> `SmsManager.sendTextMessage(...)` + report `52 FE` / `52 FF`
 */
class SolisCallBridge(
    private val context: Context,
    private val onIncomingCall: (phoneNumber: String, displayName: String) -> Unit,
    private val onCallEnded: () -> Unit,
) {
    companion object {
        private const val TAG = "SolisCallBridge"
    }

    private var registered = false
    @Volatile var lastIncomingNumber: String = ""
        private set
    @Volatile private var isRingingNow = false

    private val phoneStateReceiver = object : BroadcastReceiver() {
        override fun onReceive(ctx: Context?, intent: Intent?) {
            if (intent?.action != TelephonyManager.ACTION_PHONE_STATE_CHANGED) return
            val prefs = context.getSharedPreferences("solis_smart_prefs", Context.MODE_PRIVATE)
            if (!prefs.getBoolean("call_alerts_enabled", true)) return

            val stateStr = intent.getStringExtra(TelephonyManager.EXTRA_STATE) ?: return
            when (stateStr) {
                TelephonyManager.EXTRA_STATE_RINGING -> {
                    @Suppress("DEPRECATION")
                    val rawNum = intent.getStringExtra(TelephonyManager.EXTRA_INCOMING_NUMBER)?.trim().orEmpty()
                    if (rawNum.isNotEmpty()) {
                        lastIncomingNumber = rawNum
                    }
                    if (!isRingingNow || rawNum.isNotEmpty()) {
                        isRingingNow = true
                        val number = if (rawNum.isNotEmpty()) rawNum else lastIncomingNumber
                        val name = resolveContactName(number) ?: number.ifEmpty { "Gelen Arama" }
                        onIncomingCall(number, name)
                    }
                }
                TelephonyManager.EXTRA_STATE_OFFHOOK,
                TelephonyManager.EXTRA_STATE_IDLE -> {
                    if (isRingingNow) {
                        isRingingNow = false
                        onCallEnded()
                    }
                }
            }
        }
    }

    fun start() {
        if (registered) return
        try {
            val filter = IntentFilter(TelephonyManager.ACTION_PHONE_STATE_CHANGED)
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
                context.registerReceiver(phoneStateReceiver, filter, Context.RECEIVER_EXPORTED)
            } else {
                context.registerReceiver(phoneStateReceiver, filter)
            }
            registered = true
        } catch (e: Exception) {
            Log.w(TAG, "Unable to register phone state receiver: ${e.message}")
        }
    }

    fun stop() {
        if (!registered) return
        try {
            context.unregisterReceiver(phoneStateReceiver)
        } catch (_: Exception) {
        }
        registered = false
    }

    @SuppressLint("MissingPermission")
    fun rejectIncomingCall(): Boolean {
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.P) return false
        if (ContextCompat.checkSelfPermission(context, Manifest.permission.ANSWER_PHONE_CALLS)
            != PackageManager.PERMISSION_GRANTED
        ) {
            Log.w(TAG, "ANSWER_PHONE_CALLS permission not granted; cannot reject call")
            return false
        }
        return try {
            val tm = context.getSystemService(Context.TELECOM_SERVICE) as? TelecomManager ?: return false
            @Suppress("DEPRECATION")
            val ok = tm.endCall()
            if (ok) isRingingNow = false
            ok
        } catch (e: Exception) {
            Log.w(TAG, "TelecomManager.endCall failed: ${e.message}")
            false
        }
    }

    @SuppressLint("MissingPermission")
    fun silenceRinger(): Boolean {
        if (ContextCompat.checkSelfPermission(context, Manifest.permission.ANSWER_PHONE_CALLS)
            != PackageManager.PERMISSION_GRANTED
        ) {
            return false
        }
        return try {
            val tm = context.getSystemService(Context.TELECOM_SERVICE) as? TelecomManager ?: return false
            @Suppress("DEPRECATION")
            tm.silenceRinger()
            true
        } catch (e: Exception) {
            Log.w(TAG, "TelecomManager.silenceRinger failed: ${e.message}")
            false
        }
    }

    fun sendQuickReplySms(phoneNumber: String, message: String): Boolean {
        val prefs = context.getSharedPreferences("solis_smart_prefs", Context.MODE_PRIVATE)
        if (!prefs.getBoolean("quick_sms_reply_enabled", true)) {
            Log.i(TAG, "Quick SMS reply disabled in prefs")
            return false
        }
        if (ContextCompat.checkSelfPermission(context, Manifest.permission.SEND_SMS)
            != PackageManager.PERMISSION_GRANTED
        ) {
            Log.w(TAG, "SEND_SMS permission not granted")
            return false
        }
        val target = phoneNumber.ifBlank { lastIncomingNumber }.trim()
        if (target.isEmpty() || message.isBlank()) return false
        return try {
            val smsManager = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
                context.getSystemService(SmsManager::class.java)
            } else {
                @Suppress("DEPRECATION")
                SmsManager.getDefault()
            } ?: return false
            val parts = smsManager.divideMessage(message)
            if (parts.size > 1) {
                smsManager.sendMultipartTextMessage(target, null, parts, null, null)
            } else {
                smsManager.sendTextMessage(target, null, message, null, null)
            }
            Log.i(TAG, "Quick SMS reply sent to $target")
            true
        } catch (e: Exception) {
            Log.e(TAG, "Failed to send quick SMS reply: ${e.message}")
            false
        }
    }

    private fun resolveContactName(phoneNumber: String): String? {
        if (phoneNumber.isBlank()) return null
        if (ContextCompat.checkSelfPermission(context, Manifest.permission.READ_CONTACTS)
            != PackageManager.PERMISSION_GRANTED
        ) {
            return null
        }
        return try {
            val uri = Uri.withAppendedPath(
                ContactsContract.PhoneLookup.CONTENT_FILTER_URI,
                Uri.encode(phoneNumber),
            )
            context.contentResolver.query(
                uri,
                arrayOf(ContactsContract.PhoneLookup.DISPLAY_NAME),
                null,
                null,
                null,
            )?.use { cursor ->
                if (cursor.moveToFirst()) cursor.getString(0)?.trim()?.takeIf { it.isNotEmpty() } else null
            }
        } catch (_: Exception) {
            null
        }
    }
}
