package com.solis.solis_gts.ble

import android.annotation.SuppressLint
import android.bluetooth.BluetoothAdapter
import android.bluetooth.BluetoothDevice
import android.bluetooth.BluetoothGatt
import android.bluetooth.BluetoothGattCallback
import android.bluetooth.BluetoothGattCharacteristic
import android.bluetooth.BluetoothGattDescriptor
import android.bluetooth.BluetoothManager
import android.bluetooth.BluetoothProfile
import android.bluetooth.BluetoothStatusCodes
import android.bluetooth.le.ScanCallback
import android.bluetooth.le.ScanResult
import android.bluetooth.le.ScanSettings
import android.content.Context
import android.os.Build
import android.os.SystemClock
import android.util.Log
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.coroutines.withTimeout
import java.util.UUID
import java.util.concurrent.CopyOnWriteArrayList
import java.util.concurrent.atomic.AtomicBoolean
import java.util.concurrent.atomic.AtomicInteger
import java.util.concurrent.atomic.AtomicReference
import kotlin.math.min

/**
 * Native Android BLE engine for QCY Watch GTS (WA22GTSA / RH303LDV002985).
 *
 * All GATT operations are strictly serialized via [gattMutex] and every write passes
 * through [GtsSafetyFirewall] before touching Android's [BluetoothGatt].
 */
@SuppressLint("MissingPermission")
class GtsBleManager(
    private val context: Context,
    private val onEvent: (Map<String, Any?>) -> Unit,
    private val onNotificationTextChanged: (String) -> Unit,
    private val onWatchAction: (String, Map<String, Any?>) -> Unit = { _, _ -> },
) {
    companion object {
        private const val TAG = "SolisBleManager"
    }

    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.IO)
    private val gattMutex = Mutex()
    private val bluetoothManager: BluetoothManager =
        context.getSystemService(Context.BLUETOOTH_SERVICE) as BluetoothManager
    private val bluetoothAdapter: BluetoothAdapter?
        get() = bluetoothManager.adapter

    @Volatile private var gatt: BluetoothGatt? = null
    @Volatile private var connectedMac: String? = null
    @Volatile private var connectedName: String? = null
    @Volatile private var connectionState: String = "disconnected"
    @Volatile private var negotiatedMtu: Int = 23
    @Volatile private var maxCommLen: Int = GtsProtocolConstants.DEFAULT_MAX_COMM_LEN
    @Volatile private var latestRssi: Int? = null
    @Volatile private var latestBatteryA2: Int? = null
    @Volatile private var isUploading: Boolean = false
    @Volatile private var isScanning: Boolean = false
    @Volatile private var isSessionBound: Boolean = false
    @Volatile private var gattBusyWedged: Boolean = false

    private val pendingConnect = AtomicReference<CompletableDeferred<Unit>?>(null)
    private val pendingMtu = AtomicReference<CompletableDeferred<Int>?>(null)
    private val pendingServices = AtomicReference<CompletableDeferred<Boolean>?>(null)
    private val pendingRead = AtomicReference<CompletableDeferred<ByteArray>?>(null)
    private val pendingWrite = AtomicReference<CompletableDeferred<Int>?>(null)
    private val pendingDescriptor = AtomicReference<CompletableDeferred<Int>?>(null)
    private val pendingRssi = AtomicReference<CompletableDeferred<Int>?>(null)

    private data class NotificationWaiter(
        val charUuid: UUID,
        val predicate: (ByteArray) -> Boolean,
        val deferred: CompletableDeferred<ByteArray>,
    )

    private val notificationWaiters = CopyOnWriteArrayList<NotificationWaiter>()
    @Volatile private var healthFrameTap: ((ByteArray) -> Unit)? = null
    private val scanCancelJob = AtomicReference<Job?>(null)
    private val uploadCancelFlag = AtomicBoolean(false)

    private val discoveredDevices = LinkedHashMap<String, Map<String, Any?>>()

    private var activeScanCallback: ScanCallback? = null

    fun currentStatus(): Map<String, Any?> = mapOf(
        "state" to connectionState,
        "mac" to connectedMac,
        "name" to connectedName,
        "mtu" to negotiatedMtu,
        "maxCommLen" to maxCommLen,
        "rssi" to latestRssi,
        "batteryA2" to latestBatteryA2,
        "isUploading" to isUploading,
        "isScanning" to isScanning,
        "firewall" to GtsSafetyFirewall.statusSnapshot(),
    )

    fun startScan(timeoutMs: Long = 12_000L): Map<String, Any?> {
        val adapter = bluetoothAdapter
            ?: return mapOf("ok" to false, "error" to "Bluetooth adapter unavailable")
        if (!adapter.isEnabled) {
            return mapOf("ok" to false, "error" to "Bluetooth is turned off")
        }

        stopScan()
        discoveredDevices.clear()
        isScanning = true
        emitState()

        // 1. Immediately surface already-GATT-connected & bonded devices (vital when watch is bonded to S20 FE)
        try {
            val gattConnected = bluetoothManager.getConnectedDevices(BluetoothProfile.GATT)
            for (device in gattConnected) {
                recordCandidateDevice(device, rssi = -55, source = "connected", advertisedMatch = isLikelyGts(device.name, null))
            }
        } catch (e: Exception) {
            Log.w(TAG, "Unable to query connected GATT devices: ${e.message}")
        }

        try {
            for (device in adapter.bondedDevices.orEmpty()) {
                val likely = isLikelyGts(device.name, null) || device.address.startsWith("78:02:B7", ignoreCase = true)
                if (likely || device.type != BluetoothDevice.DEVICE_TYPE_CLASSIC) {
                    recordCandidateDevice(device, rssi = -60, source = "bonded", advertisedMatch = likely)
                }
            }
        } catch (e: Exception) {
            Log.w(TAG, "Unable to query bonded devices: ${e.message}")
        }

        // 2. Start live BLE scan
        val scanner = adapter.bluetoothLeScanner
        if (scanner == null) {
            isScanning = false
            emitState()
            return mapOf("ok" to false, "error" to "BLE scanner unavailable")
        }

        val callback = object : ScanCallback() {
            override fun onScanResult(callbackType: Int, result: ScanResult) {
                val device = result.device ?: return
                val name = result.scanRecord?.deviceName ?: device.name
                val uuids = result.scanRecord?.serviceUuids?.map { it.uuid }
                val matches = isLikelyGts(name, uuids) ||
                    device.address.startsWith("78:02:B7", ignoreCase = true)
                if (matches || !name.isNullOrBlank()) {
                    recordCandidateDevice(
                        device = device,
                        rssi = result.rssi,
                        source = "scan",
                        advertisedMatch = matches,
                        overrideName = name,
                    )
                }
            }

            override fun onScanFailed(errorCode: Int) {
                Log.e(TAG, "BLE scan failed: code=$errorCode")
                isScanning = false
                emitEvent("scan_error", mapOf("code" to errorCode))
                emitState()
            }
        }

        activeScanCallback = callback
        val settings = ScanSettings.Builder()
            .setScanMode(ScanSettings.SCAN_MODE_LOW_LATENCY)
            .build()
        scanner.startScan(null, settings, callback)

        scanCancelJob.getAndSet(
            scope.launch {
                delay(timeoutMs)
                stopScan()
            }
        )?.cancel()

        return mapOf("ok" to true)
    }

    fun stopScan() {
        scanCancelJob.getAndSet(null)?.cancel()
        val cb = activeScanCallback
        activeScanCallback = null
        if (cb != null) {
            try {
                bluetoothAdapter?.bluetoothLeScanner?.stopScan(cb)
            } catch (e: Exception) {
                Log.w(TAG, "stopScan error: ${e.message}")
            }
        }
        if (isScanning) {
            isScanning = false
            emitState()
        }
    }

    private fun isLikelyGts(name: String?, uuids: List<UUID>?): Boolean {
        val upper = name?.uppercase().orEmpty()
        if (upper.contains("QCY") || upper.contains("GTS") || upper.contains("WA22")) {
            return true
        }
        if (uuids != null) {
            if (uuids.contains(GtsProtocolConstants.SERVICE_ADVERTISED_5536) ||
                uuids.contains(GtsProtocolConstants.SERVICE_ADVERTISED_2222)
            ) {
                return true
            }
        }
        return false
    }

    private fun recordCandidateDevice(
        device: BluetoothDevice,
        rssi: Int,
        source: String,
        advertisedMatch: Boolean,
        overrideName: String? = null,
    ) {
        val mac = device.address ?: return
        val existing = discoveredDevices[mac]
        val resolvedName = overrideName?.takeIf { it.isNotBlank() }
            ?: device.name?.takeIf { it.isNotBlank() }
            ?: (existing?.get("name") as? String)
            ?: "BLE Device"
        val isMatch = advertisedMatch || (existing?.get("isQcyGts") as? Boolean == true)
        val entry = mapOf(
            "mac" to mac,
            "name" to resolvedName,
            "rssi" to rssi,
            "source" to source,
            "bonded" to (device.bondState == BluetoothDevice.BOND_BONDED),
            "isQcyGts" to isMatch,
        )
        discoveredDevices[mac] = entry
        emitEvent("scan_result", entry)
    }

    suspend fun connect(mac: String): Map<String, Any?> = gattMutex.withLock {
        stopScan()
        connectInternalLocked(mac, emitConnectingState = true)
    }

    private suspend fun connectInternalLocked(
        mac: String,
        emitConnectingState: Boolean,
    ): Map<String, Any?> {
        val adapter = bluetoothAdapter
            ?: return mapOf("ok" to false, "error" to "Bluetooth adapter unavailable")
        if (!adapter.isEnabled) {
            return mapOf("ok" to false, "error" to "Bluetooth is turned off")
        }

        // Clean up any existing GATT session first
        closeGattInternal()

        val device = try {
            adapter.getRemoteDevice(mac.uppercase())
        } catch (e: IllegalArgumentException) {
            return mapOf("ok" to false, "error" to "Invalid MAC address: $mac")
        }

        connectedMac = device.address
        connectedName = device.name ?: "QCY Watch GTS"
        if (emitConnectingState) {
            connectionState = "connecting"
            emitState()
            onNotificationTextChanged("SOLIS · Bağlanıyor ($connectedName)…")
        }
        negotiatedMtu = 23
        maxCommLen = GtsProtocolConstants.DEFAULT_MAX_COMM_LEN
        gattBusyWedged = false

        val connectDeferred = CompletableDeferred<Unit>()
        pendingConnect.set(connectDeferred)

        val newGatt = device.connectGatt(
            context,
            false,
            gattCallback,
            BluetoothDevice.TRANSPORT_LE,
        )
        if (newGatt == null) {
            pendingConnect.set(null)
            connectionState = "disconnected"
            emitState()
            return mapOf("ok" to false, "error" to "connectGatt returned null")
        }
        gatt = newGatt

        try {
            withTimeout(15_000L) { connectDeferred.await() }
        } catch (e: Exception) {
            pendingConnect.set(null)
            closeGattInternal()
            return mapOf("ok" to false, "error" to "Connection timed out: ${e.message}")
        }

        if (emitConnectingState) {
            connectionState = "discovering"
            emitState()
        }

        // Let Android 13 deliver any cached MTU callback before initiating GATT operations
        delay(180L)
        newGatt.requestConnectionPriority(BluetoothGatt.CONNECTION_PRIORITY_HIGH)
        delay(120L)

        // Request MTU 247
        val mtuDeferred = CompletableDeferred<Int>()
        pendingMtu.set(mtuDeferred)
        if (newGatt.requestMtu(GtsProtocolConstants.TARGET_MTU)) {
            negotiatedMtu = try {
                withTimeout(4_000L) { mtuDeferred.await() }
            } catch (_: Exception) {
                pendingMtu.set(null)
                23
            }
        } else {
            pendingMtu.set(null)
        }
        delay(120L)

        // Discover services
        val svcDeferred = CompletableDeferred<Boolean>()
        pendingServices.set(svcDeferred)
        if (!newGatt.discoverServices()) {
            pendingServices.set(null)
            closeGattInternal()
            return mapOf("ok" to false, "error" to "discoverServices() failed to start")
        }
        val discovered = try {
            withTimeout(10_000L) { svcDeferred.await() }
        } catch (e: Exception) {
            pendingServices.set(null)
            closeGattInternal()
            return mapOf("ok" to false, "error" to "Service discovery timed out")
        }
        if (!discovered) {
            closeGattInternal()
            return mapOf("ok" to false, "error" to "Service discovery failed")
        }

        // Validate mandatory UTE characteristics exist
        val ctrlWrite = findCharacteristic(newGatt, GtsProtocolConstants.SERVICE_UTE_CTRL, GtsProtocolConstants.CHAR_UTE_CTRL_WRITE)
        val ctrlNotify = findCharacteristic(newGatt, GtsProtocolConstants.SERVICE_UTE_CTRL, GtsProtocolConstants.CHAR_UTE_CTRL_NOTIFY)
        val dataWrite = findCharacteristic(newGatt, GtsProtocolConstants.SERVICE_UTE_DATA, GtsProtocolConstants.CHAR_UTE_DATA_WRITE)
        val dataNotify = findCharacteristic(newGatt, GtsProtocolConstants.SERVICE_UTE_DATA, GtsProtocolConstants.CHAR_UTE_DATA_NOTIFY)
        if (ctrlWrite == null || ctrlNotify == null || dataWrite == null || dataNotify == null) {
            closeGattInternal()
            return mapOf("ok" to false, "error" to "Device does not expose QCY GTS UTE services (55FF/56FF)")
        }

        // Subscribe to 33F2 and 34F2 sequentially (passing through Safety Firewall!)
        enableNotificationsLocked(newGatt, ctrlNotify)
        delay(150L)
        enableNotificationsLocked(newGatt, dataNotify)
        delay(150L)

        // Read 34F1 maxCommunicationLength immediately
        val ble5Bytes = readCharacteristicSafeLocked(newGatt, dataWrite)
        if (ble5Bytes != null && ble5Bytes.size >= 2) {
            val parsed = ((ble5Bytes[0].toInt() and 0xFF) shl 8) or (ble5Bytes[1].toInt() and 0xFF)
            if (parsed in 40..512) {
                maxCommLen = parsed
            }
        }
        delay(100L)

        // Bind companion session (`33 02 01 68 75 19` -> `33 04 01`) matching official snoop L70,
        // required so interactive commands (Find Watch AB, Weather CB, Notifications C5, Camera C4) activate!
        val initialBind = sendControlExpectNotifyLocked(
            newGatt,
            ctrlWrite,
            GtsProtocolConstants.CMD_BIND_SESSION,
            GtsProtocolConstants.CHAR_UTE_CTRL_NOTIFY,
            predicate = { it.size >= 3 && it[0] == 0x33.toByte() && it[1] == 0x04.toByte() },
            timeoutMs = 2_500L,
        )
        isSessionBound = initialBind != null &&
            (initialBind[2] == 0x01.toByte() || initialBind[2] == 0x03.toByte())
        Log.d(TAG, "connect() bind result=${initialBind?.toHex()} isSessionBound=$isSessionBound")
        delay(140L)
        // Enable watch -> phone Find Phone trigger (`D1 0A 01`)
        writeCharacteristicLocked(
            newGatt,
            ctrlWrite,
            GtsSmartPackets.buildEnableFindPhoneModePacket(true),
            BluetoothGattCharacteristic.WRITE_TYPE_DEFAULT,
        )
        delay(120L)

        connectionState = "ready"
        emitState()
        onNotificationTextChanged("SOLIS · $connectedName bağlı")
        return mapOf(
            "ok" to true,
            "mac" to connectedMac,
            "name" to connectedName,
            "mtu" to negotiatedMtu,
            "maxCommLen" to maxCommLen,
        )
    }

    /**
     * Transparently recycles a permanently wedged Android 13 `BluetoothGatt` instance
     * (`status=201 ERROR_GATT_WRITE_REQUEST_BUSY` / stuck internal `mDeviceBusy`).
     * Strictly invoked ONLY before `26 02` (never mid-stream).
     */
    private suspend fun recoverWedgedGattIfNeededLocked(): BluetoothGatt? {
        if (!gattBusyWedged) return gatt
        val mac = connectedMac ?: return gatt
        Log.w(TAG, "Android BluetoothGatt busy-wedged (status=201); recycling GATT session for $mac")
        val res = connectInternalLocked(mac, emitConnectingState = false)
        return if (res["ok"] == true) gatt else null
    }

    suspend fun disconnect(): Map<String, Any?> = gattMutex.withLock {
        uploadCancelFlag.set(true)
        closeGattInternal()
        mapOf("ok" to true)
    }

    /**
     * Strictly read-only diagnostic probe matching `tools/ble/watch_probe.py`.
     * Performs ZERO state mutations.
     */
    suspend fun probeWatch(deep: Boolean): Map<String, Any?> = gattMutex.withLock {
        val activeGatt = gatt
            ?: return@withLock mapOf("ok" to false, "error" to "Watch is not connected")
        if (isUploading) {
            return@withLock mapOf("ok" to false, "error" to "Watchface upload is currently active")
        }

        val ctrlWrite = findCharacteristic(activeGatt, GtsProtocolConstants.SERVICE_UTE_CTRL, GtsProtocolConstants.CHAR_UTE_CTRL_WRITE)
            ?: return@withLock mapOf("ok" to false, "error" to "33F1 unavailable")
        val dataWrite = findCharacteristic(activeGatt, GtsProtocolConstants.SERVICE_UTE_DATA, GtsProtocolConstants.CHAR_UTE_DATA_WRITE)
            ?: return@withLock mapOf("ok" to false, "error" to "34F1 unavailable")

        val rssi = readRssiLocked(activeGatt)
        if (rssi != null) {
            latestRssi = rssi
        }

        val nameChar = findCharacteristic(activeGatt, GtsProtocolConstants.SERVICE_GAP, GtsProtocolConstants.CHAR_DEVICE_NAME)
        val devNameBytes = nameChar?.let { readCharacteristicSafeLocked(activeGatt, it) }
        val devName = devNameBytes?.toString(Charsets.UTF_8)?.trim('\u0000', ' ')
            ?: connectedName
            ?: "QCY Watch GTS"
        connectedName = devName

        val fakeBattChar = findCharacteristic(activeGatt, GtsProtocolConstants.SERVICE_BATTERY, GtsProtocolConstants.CHAR_FAKE_BATTERY)
        val fakeBattBytes = fakeBattChar?.let { readCharacteristicSafeLocked(activeGatt, it) }
        val fakeBattery = fakeBattBytes?.firstOrNull()?.let { it.toInt() and 0xFF }

        val bitmap33F1 = readCharacteristicSafeLocked(activeGatt, ctrlWrite)
        val ble5Info34F1 = readCharacteristicSafeLocked(activeGatt, dataWrite)
        if (ble5Info34F1 != null && ble5Info34F1.size >= 2) {
            val parsed = ((ble5Info34F1[0].toInt() and 0xFF) shl 8) or (ble5Info34F1[1].toInt() and 0xFF)
            if (parsed in 40..512) {
                maxCommLen = parsed
            }
        }

        // Check single-bank OTA status only on explicit deep diagnostics probe (never on quick connect probe)
        val inactiveBankChar = if (deep) {
            findCharacteristic(activeGatt, GtsProtocolConstants.SERVICE_REALSIL_DFU, GtsProtocolConstants.CHAR_REALSIL_INACTIVE_BANK)
        } else {
            null
        }
        val inactiveBankBytes = inactiveBankChar?.let { readCharacteristicSafeLocked(activeGatt, it) }
        val hasSilentDfuService = activeGatt.getService(GtsProtocolConstants.SERVICE_REALSIL_SILENT_DFU) != null
        val hasRealSilDfuService = activeGatt.getService(GtsProtocolConstants.SERVICE_REALSIL_DFU) != null

        // Core read-only UTE getters (no bind needed!)
        val fwFrame = sendControlExpectNotifyLocked(
            activeGatt, ctrlWrite, GtsProtocolConstants.CMD_FIRMWARE,
            GtsProtocolConstants.CHAR_UTE_CTRL_NOTIFY,
            predicate = { it.size >= 2 && it[0] == 0xA1.toByte() },
        )
        delay(GtsProtocolConstants.COMMAND_SPACING_MS)

        val battFrame = sendControlExpectNotifyLocked(
            activeGatt, ctrlWrite, GtsProtocolConstants.CMD_BATTERY_A2,
            GtsProtocolConstants.CHAR_UTE_CTRL_NOTIFY,
            predicate = { it.size >= 2 && it[0] == 0xA2.toByte() },
        )
        delay(GtsProtocolConstants.COMMAND_SPACING_MS)

        val dialConfigFrame = sendControlExpectNotifyLocked(
            activeGatt, ctrlWrite, GtsProtocolConstants.CMD_DIAL_CONFIG,
            GtsProtocolConstants.CHAR_UTE_CTRL_NOTIFY,
            predicate = { it.size >= 17 && it[0] == 0x26.toByte() && it[1] == 0x01.toByte() },
        )
        delay(GtsProtocolConstants.COMMAND_SPACING_MS)

        val slot0Frame = sendControlExpectNotifyLocked(
            activeGatt, ctrlWrite, GtsProtocolConstants.CMD_DIAL_SLOT_0,
            GtsProtocolConstants.CHAR_UTE_CTRL_NOTIFY,
            predicate = { it.size >= 6 && it[0] == 0x26.toByte() && it[1] == 0x05.toByte() },
        )

        val batteryA2 = battFrame?.let { min(it[1].toInt() and 0xFF, 100) }
        if (batteryA2 != null) {
            latestBatteryA2 = batteryA2
            onNotificationTextChanged("SOLIS · $devName bağlı · %$batteryA2")
        }

        val result = LinkedHashMap<String, Any?>()
        result["ok"] = true
        result["mac"] = connectedMac
        result["deviceName"] = devName
        result["rssi"] = rssi
        result["mtu"] = negotiatedMtu
        result["maxCommLen"] = maxCommLen
        result["firmwareHex"] = fwFrame?.toHex()
        result["firmwareVersion"] = fwFrame?.drop(1)?.toByteArray()?.toString(Charsets.US_ASCII)?.trim('\u0000', ' ')
        result["batteryA2"] = batteryA2
        result["batteryGatt2A19"] = fakeBattery
        result["dialConfigHex"] = dialConfigFrame?.toHex()
        result["slot0Hex"] = slot0Frame?.toHex()
        result["featureBitmap33F1Hex"] = bitmap33F1?.toHex()
        result["ble5Info34F1Hex"] = ble5Info34F1?.toHex()
        result["singleBankOta"] = (inactiveBankBytes != null && inactiveBankBytes.isEmpty())
        result["realSilDfuDetected"] = hasRealSilDfuService
        result["silentDfuDetected"] = hasSilentDfuService
        result["firewall"] = GtsSafetyFirewall.statusSnapshot()
        result["timestampMs"] = System.currentTimeMillis()

        if (deep) {
            delay(GtsProtocolConstants.COMMAND_SPACING_MS)
            result["languageHex"] = sendControlExpectNotifyLocked(
                activeGatt, ctrlWrite, GtsProtocolConstants.CMD_LANGUAGE_QUERY,
                GtsProtocolConstants.CHAR_UTE_CTRL_NOTIFY,
                predicate = { it.size >= 3 && it[0] == 0xAF.toByte() && it[1] == 0xAA.toByte() },
            )?.toHex()

            delay(GtsProtocolConstants.COMMAND_SPACING_MS)
            result["quickSwitchSupportedHex"] = sendControlExpectNotifyLocked(
                activeGatt, ctrlWrite, GtsProtocolConstants.CMD_QUICK_SWITCH_SUP,
                GtsProtocolConstants.CHAR_UTE_CTRL_NOTIFY,
                predicate = { it.size >= 3 && it[0] == 0xBE.toByte() && it[1] == 0x01.toByte() },
            )?.toHex()

            delay(GtsProtocolConstants.COMMAND_SPACING_MS)
            result["quickSwitchStatusHex"] = sendControlExpectNotifyLocked(
                activeGatt, ctrlWrite, GtsProtocolConstants.CMD_QUICK_SWITCH_STATE,
                GtsProtocolConstants.CHAR_UTE_CTRL_NOTIFY,
                predicate = { it.size >= 3 && it[0] == 0xBE.toByte() && it[1] == 0x02.toByte() },
            )?.toHex()

            delay(GtsProtocolConstants.COMMAND_SPACING_MS)
            result["pushMsgSettingsHex"] = sendControlExpectNotifyLocked(
                activeGatt, ctrlWrite, GtsProtocolConstants.CMD_PUSH_MSG_QUERY,
                GtsProtocolConstants.CHAR_UTE_CTRL_NOTIFY,
                predicate = { it.size >= 3 && it[0] == 0xDB.toByte() && it[1] == 0xAA.toByte() },
            )?.toHex()

            delay(GtsProtocolConstants.COMMAND_SPACING_MS)
            result["spo2StatusHex"] = sendControlExpectNotifyLocked(
                activeGatt, ctrlWrite, GtsProtocolConstants.CMD_SPO2_STATUS,
                GtsProtocolConstants.CHAR_UTE_CTRL_NOTIFY,
                predicate = { it.size >= 3 && it[0] == 0x34.toByte() && it[1] == 0xAA.toByte() },
            )?.toHex()

            delay(GtsProtocolConstants.COMMAND_SPACING_MS)
            result["sosCountHex"] = sendDataExpectNotifyLocked(
                activeGatt, dataWrite, GtsProtocolConstants.CMD_SOS_COUNT,
                GtsProtocolConstants.CHAR_UTE_CTRL_NOTIFY,
                predicate = { it.size >= 3 && it[0] == 0x37.toByte() && it[1] == 0xAA.toByte() },
            )?.toHex()

            delay(GtsProtocolConstants.COMMAND_SPACING_MS)
            val btMacFrame = sendControlExpectNotifyLocked(
                activeGatt, ctrlWrite, GtsProtocolConstants.CMD_BT_MAC_QUERY,
                GtsProtocolConstants.CHAR_UTE_CTRL_NOTIFY,
                predicate = { it.size >= 7 && it[0] == 0xAE.toByte() },
                timeoutMs = 2_000L,
            )
            result["btMacHex"] = btMacFrame?.toHex()

            delay(GtsProtocolConstants.COMMAND_SPACING_MS)
            val moodAlgoFrame = sendControlExpectNotifyLocked(
                activeGatt, ctrlWrite, GtsProtocolConstants.CMD_MOOD_ALGO_QUERY,
                GtsProtocolConstants.CHAR_UTE_CTRL_NOTIFY,
                predicate = { it.size >= 3 && it[0] == 0x44.toByte() && it[1] == 0x0F.toByte() },
                timeoutMs = 2_000L,
            )
            result["moodAlgoHex"] = moodAlgoFrame?.toHex()
            result["moodAlgoName"] = moodAlgoFrame?.let { f ->
                if (f.size >= 7) {
                    val strBytes = f.copyOfRange(6, f.size)
                    String(strBytes, Charsets.US_ASCII).trim('\u0000', ' ')
                } else null
            }

            delay(GtsProtocolConstants.COMMAND_SPACING_MS)
            result["moodActiveHex"] = sendControlExpectNotifyLocked(
                activeGatt, ctrlWrite, GtsProtocolConstants.CMD_MOOD_ACTIVE_QUERY,
                GtsProtocolConstants.CHAR_UTE_CTRL_NOTIFY,
                predicate = { it.size >= 3 && it[0] == 0x44.toByte() && it[1] == 0x0D.toByte() },
                timeoutMs = 2_000L,
            )?.toHex()
        }

        emitState()
        result
    }

    /**
     * Sends verified 2-byte Big-Endian year `0xA3` time synchronization command.
     */
    suspend fun syncTime(): Map<String, Any?> = gattMutex.withLock {
        if (isUploading) {
            return@withLock mapOf("ok" to false, "error" to "Watchface upload is currently active")
        }
        var activeGatt = recoverWedgedGattIfNeededLocked()
            ?: return@withLock mapOf("ok" to false, "error" to "Watch is not connected")
        var ctrlWrite = findCharacteristic(activeGatt, GtsProtocolConstants.SERVICE_UTE_CTRL, GtsProtocolConstants.CHAR_UTE_CTRL_WRITE)
            ?: return@withLock mapOf("ok" to false, "error" to "33F1 unavailable")

        val cmd = GtsTimeSync.buildNowCommand()
        var ack = sendControlExpectNotifyLocked(
            activeGatt, ctrlWrite, cmd,
            GtsProtocolConstants.CHAR_UTE_CTRL_NOTIFY,
            predicate = { it.size == 8 && it[0] == 0xA3.toByte() },
            timeoutMs = 5_000L,
        )
        if (ack == null && gattBusyWedged) {
            val recovered = recoverWedgedGattIfNeededLocked()
            if (recovered != null) {
                activeGatt = recovered
                ctrlWrite = findCharacteristic(activeGatt, GtsProtocolConstants.SERVICE_UTE_CTRL, GtsProtocolConstants.CHAR_UTE_CTRL_WRITE)
                    ?: return@withLock mapOf("ok" to false, "error" to "33F1 unavailable")
                ack = sendControlExpectNotifyLocked(
                    activeGatt, ctrlWrite, cmd,
                    GtsProtocolConstants.CHAR_UTE_CTRL_NOTIFY,
                    predicate = { it.size == 8 && it[0] == 0xA3.toByte() },
                    timeoutMs = 5_000L,
                )
            }
        }
        mapOf(
            "ok" to (ack != null),
            "sentHex" to cmd.toHex(),
            "ackHex" to ack?.toHex(),
            "error" to if (ack == null) "Zaman eşitleme yanıt vermedi (0xA3)" else null,
        )
    }

    /**
     * Uploads a validated QCY Watch GTS watchface binary using the verified split-channel
     * protocol (`33F1` handshake -> `34F1` 0x27 bulk + 4 KiB `26 03 04` ACKs -> `26 03 00` finish).
     *
     * Strictly zero automatic retries on `26 02` / `26 03 00`.
     */
    suspend fun uploadWatchface(dialData: ByteArray): Map<String, Any?> = gattMutex.withLock {
        if (isUploading) {
            return@withLock mapOf("ok" to false, "error" to "Another upload is already in progress")
        }
        if (dialData.size < 26 || dialData.size > GtsProtocolConstants.MAX_DIAL_BYTES) {
            return@withLock mapOf("ok" to false, "error" to "Invalid dial size: ${dialData.size} B")
        }
        var activeGatt = recoverWedgedGattIfNeededLocked()
            ?: return@withLock mapOf("ok" to false, "error" to "Watch is not connected")

        var ctrlWrite = findCharacteristic(activeGatt, GtsProtocolConstants.SERVICE_UTE_CTRL, GtsProtocolConstants.CHAR_UTE_CTRL_WRITE)
            ?: return@withLock mapOf("ok" to false, "error" to "33F1 unavailable")
        var dataWrite = findCharacteristic(activeGatt, GtsProtocolConstants.SERVICE_UTE_DATA, GtsProtocolConstants.CHAR_UTE_DATA_WRITE)
            ?: return@withLock mapOf("ok" to false, "error" to "34F1 unavailable")

        isUploading = true
        uploadCancelFlag.set(false)
        connectionState = "uploading"
        emitState()
        onNotificationTextChanged("SOLIS · Kadran yükleniyor…")

        val totalStartMs = SystemClock.elapsedRealtime()
        try {
            activeGatt.requestConnectionPriority(BluetoothGatt.CONNECTION_PRIORITY_HIGH)
            // Let Samsung/Android 13 finish the LL connection-interval update cleanly before writing 33F1.
            delay(180L)

            emitUploadProgress(
                phase = "handshake",
                bytesSent = 0,
                totalBytes = dialData.size,
                speedKiBs = 0.0,
                etaSeconds = 0.0,
                ackCount = 0,
            )

            val ctrlNotify = findCharacteristic(
                activeGatt,
                GtsProtocolConstants.SERVICE_UTE_CTRL,
                GtsProtocolConstants.CHAR_UTE_CTRL_NOTIFY,
            )
            val dataNotify = findCharacteristic(
                activeGatt,
                GtsProtocolConstants.SERVICE_UTE_DATA,
                GtsProtocolConstants.CHAR_UTE_DATA_NOTIFY,
            )

            // Step 1: Bind session `33 02 01 68 75 19` -> `33 04 XX`.
            // Note: Watch may silently skip echoing a duplicate `33 04 01` if already bound during `connect()`
            // or reply `33 04 03` (already valid ID). Do NOT abort prematurely here — Steps 2/3/4 strictly verify
            // live UTE control responsiveness (`0xA3`, `26 01`, `14x D1 0C 02`) BEFORE `26 02` is ever sent.
            var bindAck = sendControlExpectNotifyLocked(
                activeGatt, ctrlWrite, GtsProtocolConstants.CMD_BIND_SESSION,
                GtsProtocolConstants.CHAR_UTE_CTRL_NOTIFY,
                predicate = { it.size >= 3 && it[0] == 0x33.toByte() && it[1] == 0x04.toByte() },
                timeoutMs = if (isSessionBound) 2_200L else 4_000L,
            )
            if (bindAck == null && !isSessionBound) {
                Log.w(TAG, "Bind (33 02) timed out; refreshing 33F2/34F2 CCCD and retrying once before 0xA3")
                if (ctrlNotify != null) enableNotificationsLocked(activeGatt, ctrlNotify)
                if (dataNotify != null) enableNotificationsLocked(activeGatt, dataNotify)
                delay(150L)
                bindAck = sendControlExpectNotifyLocked(
                    activeGatt, ctrlWrite, GtsProtocolConstants.CMD_BIND_SESSION,
                    GtsProtocolConstants.CHAR_UTE_CTRL_NOTIFY,
                    predicate = { it.size >= 3 && it[0] == 0x33.toByte() && it[1] == 0x04.toByte() },
                    timeoutMs = 3_000L,
                )
            }
            if (bindAck != null && (bindAck[2] == 0x01.toByte() || bindAck[2] == 0x03.toByte())) {
                isSessionBound = true
            }
            Log.d(TAG, "uploadWatchface() bindAck=${bindAck?.toHex()} isSessionBound=$isSessionBound")

            // Step 2: Time sync `0xA3` (2-byte BE year) -> 8-byte `0xA3` (strict live-link proof)
            var timeAck = sendControlExpectNotifyLocked(
                activeGatt, ctrlWrite, GtsTimeSync.buildNowCommand(),
                GtsProtocolConstants.CHAR_UTE_CTRL_NOTIFY,
                predicate = { it.size == 8 && it[0] == 0xA3.toByte() },
                timeoutMs = 4_500L,
            )
            if (timeAck == null) {
                if (gattBusyWedged) {
                    Log.w(TAG, "Time sync hit Android GATT busy lock (201) before 26 02; recycling GATT session once")
                    val recovered = recoverWedgedGattIfNeededLocked()
                    if (recovered != null) {
                        activeGatt = recovered
                        ctrlWrite = findCharacteristic(activeGatt, GtsProtocolConstants.SERVICE_UTE_CTRL, GtsProtocolConstants.CHAR_UTE_CTRL_WRITE)
                            ?: return@withLock failUpload("33F1 unavailable after reconnect")
                        dataWrite = findCharacteristic(activeGatt, GtsProtocolConstants.SERVICE_UTE_DATA, GtsProtocolConstants.CHAR_UTE_DATA_WRITE)
                            ?: return@withLock failUpload("34F1 unavailable after reconnect")
                        connectionState = "uploading"
                        emitState()
                        timeAck = sendControlExpectNotifyLocked(
                            activeGatt, ctrlWrite, GtsTimeSync.buildNowCommand(),
                            GtsProtocolConstants.CHAR_UTE_CTRL_NOTIFY,
                            predicate = { it.size == 8 && it[0] == 0xA3.toByte() },
                            timeoutMs = 4_500L,
                        )
                    }
                } else {
                    Log.w(TAG, "Time sync (0xA3) missed; refreshing 33F2/34F2 CCCD and retrying once")
                    if (ctrlNotify != null) enableNotificationsLocked(activeGatt, ctrlNotify)
                    if (dataNotify != null) enableNotificationsLocked(activeGatt, dataNotify)
                    delay(150L)
                    timeAck = sendControlExpectNotifyLocked(
                        activeGatt, ctrlWrite, GtsTimeSync.buildNowCommand(),
                        GtsProtocolConstants.CHAR_UTE_CTRL_NOTIFY,
                        predicate = { it.size == 8 && it[0] == 0xA3.toByte() },
                        timeoutMs = 4_500L,
                    )
                }
            }
            if (timeAck == null) {
                return@withLock failUpload("Saat kontrol kanalı yanıt vermiyor (0xA3). Bağlantıyı kesip yeniden bağlan.")
            }

            // Step 3: Dial config `26 01` -> >=20 bytes
            val cfgAck = sendControlExpectNotifyLocked(
                activeGatt, ctrlWrite, GtsProtocolConstants.CMD_DIAL_CONFIG,
                GtsProtocolConstants.CHAR_UTE_CTRL_NOTIFY,
                predicate = { it.size >= 20 && it[0] == 0x26.toByte() && it[1] == 0x01.toByte() },
                timeoutMs = 5_000L,
            ) ?: return@withLock failUpload("Dial config (26 01) did not respond")

            // Step 4: 14x `D1 0C 02` -> `D1 0C 00`
            for (index in 0 until 14) {
                if (uploadCancelFlag.get()) {
                    return@withLock failUpload("Upload cancelled during handshake")
                }
                val preAck = sendControlExpectNotifyLocked(
                    activeGatt, ctrlWrite, GtsProtocolConstants.CMD_PRE_DIAL_SYNC,
                    GtsProtocolConstants.CHAR_UTE_CTRL_NOTIFY,
                    predicate = { it.size == 3 && it[0] == 0xD1.toByte() && it[1] == 0x0C.toByte() && it[2] == 0x00.toByte() },
                    timeoutMs = 5_000L,
                ) ?: return@withLock failUpload("Pre-dial sync step ${index + 1}/14 timed out")
            }

            // Step 5: Single `26 02` online-dial upload trigger (soft 2s echo wait, ZERO retries)
            sendControlExpectNotifyLocked(
                activeGatt, ctrlWrite, GtsProtocolConstants.CMD_DIAL_UPLOAD_TRIGGER,
                GtsProtocolConstants.CHAR_UTE_CTRL_NOTIFY,
                predicate = { it.size == 2 && it[0] == 0x26.toByte() && it[1] == 0x02.toByte() },
                timeoutMs = 2_000L,
            )

            // Step 6: Stream `0x27` chunks on 34F1 with 4 KiB `26 03 04` ACK sync on 33F2
            val plan = GtsPacketPlanner.build(dialData, maxCommLen)
            val dataStartMs = SystemClock.elapsedRealtime()
            var cumulative = 0
            var previousBoundary = 0
            var ackCount = 0
            var lastProgressEmitMs = 0L

            for (section in plan.dataPackets.indices) {
                if (uploadCancelFlag.get()) {
                    return@withLock failUpload("Upload cancelled by user")
                }
                val packet = plan.dataPackets[section]
                val payloadLen = packet.size - 3
                val nextCumulative = cumulative + payloadLen
                val isTrailingPartial = (section == plan.dataPackets.lastIndex) && (payloadLen < plan.payloadChunkSize)
                val expectsAck = GtsPacketPlanner.expectsSectionReady(
                    cumulativePayloadBytes = nextCumulative,
                    previousBoundary = previousBoundary,
                    isTrailingPartial = isTrailingPartial,
                )

                val ackWaiter = if (expectsAck) {
                    registerNotificationWaiter(GtsProtocolConstants.CHAR_UTE_CTRL_NOTIFY) { frame ->
                        frame.size == 3 &&
                            frame[0] == 0x26.toByte() &&
                            frame[1] == 0x03.toByte() &&
                            frame[2] == 0x04.toByte()
                    }
                } else {
                    null
                }

                val writeStatus = writeCharacteristicLocked(
                    activeGatt,
                    dataWrite,
                    packet,
                    BluetoothGattCharacteristic.WRITE_TYPE_NO_RESPONSE,
                )
                if (writeStatus != BluetoothGatt.GATT_SUCCESS) {
                    ackWaiter?.let { notificationWaiters.remove(it) }
                    return@withLock failUpload("Bulk write failed at section $section (status=$writeStatus)")
                }

                cumulative = nextCumulative
                if (ackWaiter != null) {
                    try {
                        withTimeout(10_000L) { ackWaiter.deferred.await() }
                    } catch (_: Exception) {
                        notificationWaiters.remove(ackWaiter)
                        return@withLock failUpload("4 KiB ACK (26 03 04) timed out at $cumulative/${dialData.size} B")
                    }
                    ackCount++
                }
                previousBoundary = cumulative / GtsPacketPlanner.SECTION_BOUNDARY_BYTES

                val nowMs = SystemClock.elapsedRealtime()
                if (nowMs - lastProgressEmitMs >= 120L || section == plan.dataPackets.lastIndex) {
                    lastProgressEmitMs = nowMs
                    val elapsedSec = ((nowMs - dataStartMs).coerceAtLeast(1L)) / 1000.0
                    val speedKiBs = (cumulative / 1024.0) / elapsedSec
                    val remainingBytes = (dialData.size - cumulative).coerceAtLeast(0)
                    val etaSec = if (speedKiBs > 0.05) (remainingBytes / 1024.0) / speedKiBs else 0.0
                    emitUploadProgress(
                        phase = "transfer",
                        bytesSent = cumulative,
                        totalBytes = dialData.size,
                        speedKiBs = speedKiBs,
                        etaSeconds = etaSec,
                        ackCount = ackCount,
                    )
                }
            }

            val dataElapsedSec = ((SystemClock.elapsedRealtime() - dataStartMs).coerceAtLeast(1L)) / 1000.0
            val avgSpeedKiBs = (dialData.size / 1024.0) / dataElapsedSec

            // Step 7: 500 ms settle + single `26 03 00` finish packet on 34F1 (ZERO retries)
            emitUploadProgress(
                phase = "finalizing",
                bytesSent = dialData.size,
                totalBytes = dialData.size,
                speedKiBs = avgSpeedKiBs,
                etaSeconds = 0.0,
                ackCount = ackCount,
            )
            delay(500L)

            val finishStatus = writeCharacteristicLocked(
                activeGatt,
                dataWrite,
                plan.finishPacket,
                BluetoothGattCharacteristic.WRITE_TYPE_NO_RESPONSE,
            )
            if (finishStatus != BluetoothGatt.GATT_SUCCESS) {
                return@withLock failUpload("Finish packet (26 03 00) failed (status=$finishStatus)")
            }

            val totalElapsedSec = ((SystemClock.elapsedRealtime() - totalStartMs).coerceAtLeast(1L)) / 1000.0
            emitUploadProgress(
                phase = "verifying",
                bytesSent = dialData.size,
                totalBytes = dialData.size,
                speedKiBs = avgSpeedKiBs,
                etaSeconds = 0.0,
                ackCount = ackCount,
            )

            // Wait briefly for watch to commit the dial, then run read-only `26 01` verification
            delay(1_800L)
            var verifiedDialConfigHex: String? = null
            if (gatt != null && connectionState != "disconnected") {
                verifiedDialConfigHex = sendControlExpectNotifyLocked(
                    activeGatt, ctrlWrite, GtsProtocolConstants.CMD_DIAL_CONFIG,
                    GtsProtocolConstants.CHAR_UTE_CTRL_NOTIFY,
                    predicate = { it.size >= 17 && it[0] == 0x26.toByte() && it[1] == 0x01.toByte() },
                    timeoutMs = 3_500L,
                )?.toHex()
            }

            isUploading = false
            connectionState = if (gatt != null) "ready" else "disconnected"
            emitState()
            emitUploadProgress(
                phase = "complete",
                bytesSent = dialData.size,
                totalBytes = dialData.size,
                speedKiBs = avgSpeedKiBs,
                etaSeconds = 0.0,
                ackCount = ackCount,
            )
            onNotificationTextChanged(
                "SOLIS · ${connectedName ?: "QCY Watch GTS"} bağlı" +
                    (latestBatteryA2?.let { " · %$it" } ?: "")
            )

            mapOf(
                "ok" to true,
                "packetCount" to plan.dataPackets.size,
                "ackCount" to ackCount,
                "dataSeconds" to dataElapsedSec,
                "totalSeconds" to totalElapsedSec,
                "speedKiBs" to avgSpeedKiBs,
                "verifiedDialConfigHex" to verifiedDialConfigHex,
                "bindAckHex" to (bindAck?.toHex() ?: (if (isSessionBound) "already_bound" else "skipped")),
                "timeAckHex" to timeAck.toHex(),
                "preCfgHex" to cfgAck.toHex(),
            )
        } catch (e: GtsSafetyViolationException) {
            failUpload("FIREWALL BLOCKED: ${e.message}")
        } catch (e: Exception) {
            failUpload("Upload error: ${e.message}")
        }
    }

    fun cancelUpload() {
        uploadCancelFlag.set(true)
    }

    // --- Phase 3: Verified Smart Daily Features (Notifications, Weather, Media, Camera, Contacts, SOS, SMS) ---

    suspend fun sendNotificationText(text: String, messageType: Int): Map<String, Any?> = gattMutex.withLock {
        val activeGatt = gatt
            ?: return@withLock mapOf("ok" to false, "error" to "Watch is not connected")
        if (isUploading) return@withLock mapOf("ok" to false, "error" to "Upload active")
        val ctrlWrite = findCharacteristic(activeGatt, GtsProtocolConstants.SERVICE_UTE_CTRL, GtsProtocolConstants.CHAR_UTE_CTRL_WRITE)
            ?: return@withLock mapOf("ok" to false, "error" to "33F1 unavailable")

        val chunks = GtsSmartPackets.buildNotificationPackets(text, messageType)
        if (chunks.isEmpty()) return@withLock mapOf("ok" to false, "error" to "Empty notification text")

        for (i in chunks.indices) {
            val pkt = chunks[i]
            val isLast = i == chunks.lastIndex
            if (!isLast) {
                val secByte = pkt[1]
                sendControlExpectNotifyLocked(
                    activeGatt,
                    ctrlWrite,
                    pkt,
                    GtsProtocolConstants.CHAR_UTE_CTRL_NOTIFY,
                    predicate = { it.size >= 2 && it[0] == 0xC5.toByte() && it[1] == secByte },
                    timeoutMs = 1_400L,
                )
            } else {
                writeCharacteristicLocked(activeGatt, ctrlWrite, pkt, BluetoothGattCharacteristic.WRITE_TYPE_DEFAULT)
            }
            delay(45L)
        }
        mapOf("ok" to true, "chunks" to chunks.size)
    }

    suspend fun syncSevenDayWeather(
        cityName: String,
        currentTemp: Int,
        humidity: Int,
        uvIndex: Int,
        days: List<GtsWeatherDay>,
    ): Map<String, Any?> = gattMutex.withLock {
        var activeGatt = gatt
            ?: return@withLock mapOf("ok" to false, "error" to "Watch is not connected")
        if (isUploading) return@withLock mapOf("ok" to false, "error" to "Upload active")
        if (gattBusyWedged) {
            val recovered = recoverWedgedGattIfNeededLocked()
            if (recovered != null) activeGatt = recovered
        }

        val ctrlWrite = findCharacteristic(activeGatt, GtsProtocolConstants.SERVICE_UTE_CTRL, GtsProtocolConstants.CHAR_UTE_CTRL_WRITE)
        val ctrlNotify = findCharacteristic(activeGatt, GtsProtocolConstants.SERVICE_UTE_CTRL, GtsProtocolConstants.CHAR_UTE_CTRL_NOTIFY)
        val dataWrite = findCharacteristic(activeGatt, GtsProtocolConstants.SERVICE_UTE_DATA, GtsProtocolConstants.CHAR_UTE_DATA_WRITE)
        if (dataWrite == null && ctrlWrite == null) {
            return@withLock mapOf("ok" to false, "error" to "34F1/33F1 unavailable")
        }

        // Wake BLE link from idle interval=252 (315ms) before lock-step CB 01->02->03 handshake
        activeGatt.requestConnectionPriority(BluetoothGatt.CONNECTION_PRIORITY_HIGH)
        delay(120L)

        val allPackets = GtsSmartPackets.buildSevenDayWeatherPackets(
            cityName = cityName,
            currentTemp = currentTemp,
            humidity = humidity,
            uvIndex = uvIndex,
            days = days,
        )
        // Firmware 0x020B5BE6 processes CB 01 (day 1), CB 02 (days 2..5), CB 03 (days 6..7 + syncDay stamp)
        // and echoes 2-byte [0xCB, sub] ACK on 33F2 after each section. Send core CB 01..03 strictly in order.
        val corePackets = allPackets.filter { it.size >= 2 && it[0] == 0xCB.toByte() && (it[1].toInt() and 0xFF) in 1..3 }
        val cityPacket = allPackets.firstOrNull { it.size >= 2 && it[0] == 0xCB.toByte() && it[1] == 0xFF.toByte() }

        val ackHexes = ArrayList<String>(corePackets.size)
        var usedChannel = "34F1"
        var cccdRefreshed = false

        for (pkt in corePackets) {
            val sub = pkt[1]
            val ackPredicate: (ByteArray) -> Boolean = { it.size >= 2 && it[0] == 0xCB.toByte() && it[1] == sub }
            var ack: ByteArray? = null

            // Primary path: 34F1 (BLE5 write-without-response) with 33F2 ACK wait, matching WriteCommandToBLE.writeCharaBle5
            if (dataWrite != null && negotiatedMtu >= pkt.size + 3) {
                ack = sendDataExpectNotifyLocked(
                    activeGatt,
                    dataWrite,
                    pkt,
                    GtsProtocolConstants.CHAR_UTE_CTRL_NOTIFY,
                    predicate = ackPredicate,
                    timeoutMs = 2_500L,
                )
            }

            // Refresh 33F2 CCCD once and retry on 34F1 if first ACK missed
            if (ack == null && !cccdRefreshed && ctrlNotify != null) {
                cccdRefreshed = true
                Log.w(TAG, "Weather CB %02x ACK missed on 34F1 (mtu=$negotiatedMtu); refreshing 33F2 CCCD".format(sub))
                enableNotificationsLocked(activeGatt, ctrlNotify)
                delay(120L)
                if (dataWrite != null && negotiatedMtu >= pkt.size + 3) {
                    ack = sendDataExpectNotifyLocked(
                        activeGatt,
                        dataWrite,
                        pkt,
                        GtsProtocolConstants.CHAR_UTE_CTRL_NOTIFY,
                        predicate = ackPredicate,
                        timeoutMs = 2_500L,
                    )
                }
            }

            // Fallback path: 33F1 (WRITE_TYPE_DEFAULT confirmed write); firmware 0x020B5BE6 serves CB identically on 33F1
            if (ack == null && ctrlWrite != null) {
                val ctrlPayload = if (sub == 0x01.toByte() && negotiatedMtu < 24 && pkt.size > 19) {
                    pkt.copyOf(19)
                } else {
                    pkt
                }
                Log.w(TAG, "Weather CB %02x falling back to 33F1 confirmed write (${ctrlPayload.size}B)".format(sub))
                ack = sendControlExpectNotifyLocked(
                    activeGatt,
                    ctrlWrite,
                    ctrlPayload,
                    GtsProtocolConstants.CHAR_UTE_CTRL_NOTIFY,
                    predicate = ackPredicate,
                    timeoutMs = 3_000L,
                )
                if (ack != null) {
                    usedChannel = "33F1"
                }
            }

            if (ack == null) {
                Log.w(TAG, "Weather sync failed: no 33F2 ACK for CB %02x (pkt=${pkt.toHex()}, mtu=$negotiatedMtu)".format(sub))
                return@withLock mapOf(
                    "ok" to false,
                    "error" to "Saat hava durumu paketini onaylamadı (CB %02X)".format(sub),
                )
            }
            ackHexes.add(ack.toHex())
            Log.i(TAG, "Weather CB %02x ACK=${ack.toHex()} via $usedChannel (${pkt.size}B, hex=${pkt.toHex()}, city=$cityName, cur=${currentTemp}C)".format(sub))
            delay(80L)
        }

        // Best-effort city packet after core CB 01..03 is stamped (ignored on RH303LDV002985, used on newer UTE models)
        if (cityPacket != null && dataWrite != null && negotiatedMtu >= cityPacket.size + 3) {
            writeCharacteristicLocked(activeGatt, dataWrite, cityPacket, BluetoothGattCharacteristic.WRITE_TYPE_NO_RESPONSE)
            delay(60L)
        }

        mapOf(
            "ok" to true,
            "packetCount" to corePackets.size,
            "channel" to usedChannel,
            "acks" to ackHexes,
        )
    }

    suspend fun pushMusicMetadata(
        titleAndArtist: String,
        isPlaying: Boolean,
        volumePercent: Int,
    ): Map<String, Any?> = gattMutex.withLock {
        val activeGatt = gatt
            ?: return@withLock mapOf("ok" to false, "error" to "Watch is not connected")
        if (isUploading) return@withLock mapOf("ok" to false, "error" to "Upload active")
        val ctrlWrite = findCharacteristic(activeGatt, GtsProtocolConstants.SERVICE_UTE_CTRL, GtsProtocolConstants.CHAR_UTE_CTRL_WRITE)
        val dataWrite = findCharacteristic(activeGatt, GtsProtocolConstants.SERVICE_UTE_DATA, GtsProtocolConstants.CHAR_UTE_DATA_WRITE)
            ?: return@withLock mapOf("ok" to false, "error" to "34F1 unavailable")

        if (ctrlWrite != null) {
            writeCharacteristicLocked(
                activeGatt,
                ctrlWrite,
                GtsSmartPackets.buildMusicControlStatePacket(isPlaying),
                BluetoothGattCharacteristic.WRITE_TYPE_DEFAULT,
            )
            delay(55L)
            // Sync current & max volume scale to watch music UI (`D1 0E` max=100, `D1 0D` level)
            writeCharacteristicLocked(
                activeGatt,
                ctrlWrite,
                GtsSmartPackets.buildMusicVolumeMaxPacketD1(100),
                BluetoothGattCharacteristic.WRITE_TYPE_DEFAULT,
            )
            delay(45L)
            writeCharacteristicLocked(
                activeGatt,
                ctrlWrite,
                GtsSmartPackets.buildMusicVolumeLevelPacketD1(volumePercent),
                BluetoothGattCharacteristic.WRITE_TYPE_DEFAULT,
            )
            delay(55L)
        }
        val packets = GtsSmartPackets.buildMusicMetadataPackets(
            titleAndArtist = titleAndArtist,
            isPlaying = isPlaying,
            volumePercent = volumePercent,
        )
        for (pkt in packets) {
            writeCharacteristicLocked(activeGatt, dataWrite, pkt, BluetoothGattCharacteristic.WRITE_TYPE_NO_RESPONSE)
            delay(90L)
        }
        mapOf("ok" to true)
    }

    suspend fun pushMusicVolume(currentVolume: Int, maxVolume: Int = 100): Map<String, Any?> = gattMutex.withLock {
        val activeGatt = gatt
            ?: return@withLock mapOf("ok" to false, "error" to "Watch is not connected")
        if (isUploading) return@withLock mapOf("ok" to false, "error" to "Upload active")
        val ctrlWrite = findCharacteristic(activeGatt, GtsProtocolConstants.SERVICE_UTE_CTRL, GtsProtocolConstants.CHAR_UTE_CTRL_WRITE)
            ?: return@withLock mapOf("ok" to false, "error" to "33F1 unavailable")
        writeCharacteristicLocked(
            activeGatt,
            ctrlWrite,
            GtsSmartPackets.buildMusicVolumeMaxPacketD1(maxVolume),
            BluetoothGattCharacteristic.WRITE_TYPE_DEFAULT,
        )
        delay(45L)
        val st = writeCharacteristicLocked(
            activeGatt,
            ctrlWrite,
            GtsSmartPackets.buildMusicVolumeLevelPacketD1(currentVolume),
            BluetoothGattCharacteristic.WRITE_TYPE_DEFAULT,
        )
        mapOf("ok" to (st == BluetoothGatt.GATT_SUCCESS), "volume" to currentVolume, "maxVolume" to maxVolume)
    }

    suspend fun setCameraMode(open: Boolean): Map<String, Any?> = gattMutex.withLock {
        val activeGatt = gatt
            ?: return@withLock mapOf("ok" to false, "error" to "Watch is not connected")
        if (isUploading) return@withLock mapOf("ok" to false, "error" to "Upload active")
        val ctrlWrite = findCharacteristic(activeGatt, GtsProtocolConstants.SERVICE_UTE_CTRL, GtsProtocolConstants.CHAR_UTE_CTRL_WRITE)
            ?: return@withLock mapOf("ok" to false, "error" to "33F1 unavailable")

        val st = writeCharacteristicLocked(
            activeGatt,
            ctrlWrite,
            GtsSmartPackets.buildCameraModePacket(open),
            BluetoothGattCharacteristic.WRITE_TYPE_DEFAULT,
        )
        mapOf("ok" to (st == BluetoothGatt.GATT_SUCCESS))
    }

    suspend fun findWatch(vibrate: Boolean = true): Map<String, Any?> = gattMutex.withLock {
        val activeGatt = gatt
            ?: return@withLock mapOf("ok" to false, "error" to "Watch is not connected")
        if (isUploading) return@withLock mapOf("ok" to false, "error" to "Upload active")
        val ctrlWrite = findCharacteristic(activeGatt, GtsProtocolConstants.SERVICE_UTE_CTRL, GtsProtocolConstants.CHAR_UTE_CTRL_WRITE)
            ?: return@withLock mapOf("ok" to false, "error" to "33F1 unavailable")

        val pkt = GtsSmartPackets.buildFindWatchPacket(vibrate)
        val st = writeCharacteristicLocked(
            activeGatt,
            ctrlWrite,
            pkt,
            BluetoothGattCharacteristic.WRITE_TYPE_DEFAULT,
        )
        // Repeat once after 450ms for clearly felt double-pulse when locating watch
        if (vibrate && st == BluetoothGatt.GATT_SUCCESS) {
            delay(450L)
            writeCharacteristicLocked(
                activeGatt,
                ctrlWrite,
                pkt,
                BluetoothGattCharacteristic.WRITE_TYPE_DEFAULT,
            )
        }
        mapOf("ok" to (st == BluetoothGatt.GATT_SUCCESS), "sentHex" to pkt.toHex())
    }

    suspend fun syncContacts(contacts: List<GtsContactEntry>): Map<String, Any?> = gattMutex.withLock {
        val activeGatt = gatt
            ?: return@withLock mapOf("ok" to false, "error" to "Watch is not connected")
        if (isUploading) return@withLock mapOf("ok" to false, "error" to "Upload active")
        val dataWrite = findCharacteristic(activeGatt, GtsProtocolConstants.SERVICE_UTE_DATA, GtsProtocolConstants.CHAR_UTE_DATA_WRITE)
            ?: return@withLock mapOf("ok" to false, "error" to "34F1 unavailable")

        val packets = GtsSmartPackets.buildContactsPackets(contacts, maxCommLen)
        for (pkt in packets) {
            val st = writeCharacteristicLocked(activeGatt, dataWrite, pkt, BluetoothGattCharacteristic.WRITE_TYPE_NO_RESPONSE)
            if (st != BluetoothGatt.GATT_SUCCESS) {
                return@withLock mapOf("ok" to false, "error" to "Contacts write failed (status=$st)")
            }
            delay(180L)
        }
        mapOf("ok" to true, "count" to min(contacts.size, 99), "packets" to packets.size)
    }

    suspend fun syncSosContacts(contacts: List<GtsContactEntry>): Map<String, Any?> = gattMutex.withLock {
        val activeGatt = gatt
            ?: return@withLock mapOf("ok" to false, "error" to "Watch is not connected")
        if (isUploading) return@withLock mapOf("ok" to false, "error" to "Upload active")
        val dataWrite = findCharacteristic(activeGatt, GtsProtocolConstants.SERVICE_UTE_DATA, GtsProtocolConstants.CHAR_UTE_DATA_WRITE)
            ?: return@withLock mapOf("ok" to false, "error" to "34F1 unavailable")

        val packets = GtsSmartPackets.buildSosContactsPackets(contacts, maxCommLen)
        for (pkt in packets) {
            val st = writeCharacteristicLocked(activeGatt, dataWrite, pkt, BluetoothGattCharacteristic.WRITE_TYPE_NO_RESPONSE)
            if (st != BluetoothGatt.GATT_SUCCESS) {
                return@withLock mapOf("ok" to false, "error" to "SOS write failed (status=$st)")
            }
            delay(180L)
        }
        mapOf("ok" to true, "count" to min(contacts.size, 5))
    }

    suspend fun syncQuickSmsReplies(templates: List<String>): Map<String, Any?> = gattMutex.withLock {
        val activeGatt = gatt
            ?: return@withLock mapOf("ok" to false, "error" to "Watch is not connected")
        if (isUploading) return@withLock mapOf("ok" to false, "error" to "Upload active")
        val dataWrite = findCharacteristic(activeGatt, GtsProtocolConstants.SERVICE_UTE_DATA, GtsProtocolConstants.CHAR_UTE_DATA_WRITE)
            ?: return@withLock mapOf("ok" to false, "error" to "34F1 unavailable")

        val packets = GtsSmartPackets.buildQuickSmsPackets(templates)
        for (pkt in packets) {
            val st = writeCharacteristicLocked(activeGatt, dataWrite, pkt, BluetoothGattCharacteristic.WRITE_TYPE_NO_RESPONSE)
            if (st != BluetoothGatt.GATT_SUCCESS) {
                return@withLock mapOf("ok" to false, "error" to "Quick SMS write failed (status=$st)")
            }
            delay(160L)
        }
        mapOf("ok" to true, "count" to min(templates.size, 5))
    }

    suspend fun pushIncomingCall(phoneNumber: String, displayName: String): Map<String, Any?> = gattMutex.withLock {
        val activeGatt = gatt
            ?: return@withLock mapOf("ok" to false, "error" to "Watch is not connected")
        if (isUploading) return@withLock mapOf("ok" to false, "error" to "Upload active")
        val ctrlWrite = findCharacteristic(activeGatt, GtsProtocolConstants.SERVICE_UTE_CTRL, GtsProtocolConstants.CHAR_UTE_CTRL_WRITE)
            ?: return@withLock mapOf("ok" to false, "error" to "33F1 unavailable")
        val dataWrite = findCharacteristic(activeGatt, GtsProtocolConstants.SERVICE_UTE_DATA, GtsProtocolConstants.CHAR_UTE_DATA_WRITE)

        // 1. 45 FA <asciiPhone> on 34F1 (enables watch quick-SMS reply with exact caller number)
        if (phoneNumber.isNotBlank() && dataWrite != null) {
            val pkt45 = GtsSmartPackets.buildCallerPhoneNumberPacket45(phoneNumber)
            writeCharacteristicLocked(activeGatt, dataWrite, pkt45, BluetoothGattCharacteristic.WRITE_TYPE_NO_RESPONSE)
            delay(100L)
        }
        // 2. C5 caller name (MSG_TYPE_CALL = 0) on 33F1
        val label = GtsTextCleaner.cleanForWatch(displayName.ifBlank { phoneNumber }, enableCleaner = true, asciiFoldTurkish = true, maxChars = 48)
        if (label.isNotEmpty()) {
            val chunks = GtsSmartPackets.buildNotificationPackets(label, GtsSmartPackets.MSG_TYPE_CALL)
            for (pkt in chunks) {
                writeCharacteristicLocked(activeGatt, ctrlWrite, pkt, BluetoothGattCharacteristic.WRITE_TYPE_DEFAULT)
                delay(70L)
            }
        }
        // 3. AB incoming call vibrate on 33F1
        val vib = GtsSmartPackets.buildIncomingCallVibratePacketAB(5)
        val st = writeCharacteristicLocked(activeGatt, ctrlWrite, vib, BluetoothGattCharacteristic.WRITE_TYPE_DEFAULT)
        mapOf("ok" to (st == BluetoothGatt.GATT_SUCCESS))
    }

    suspend fun pushCallEnded(): Map<String, Any?> = gattMutex.withLock {
        val activeGatt = gatt
            ?: return@withLock mapOf("ok" to false, "error" to "Watch is not connected")
        if (isUploading) return@withLock mapOf("ok" to false, "error" to "Upload active")
        val ctrlWrite = findCharacteristic(activeGatt, GtsProtocolConstants.SERVICE_UTE_CTRL, GtsProtocolConstants.CHAR_UTE_CTRL_WRITE)
            ?: return@withLock mapOf("ok" to false, "error" to "33F1 unavailable")
        val st = writeCharacteristicLocked(activeGatt, ctrlWrite, GtsSmartPackets.buildOffHookCommandC1(), BluetoothGattCharacteristic.WRITE_TYPE_DEFAULT)
        mapOf("ok" to (st == BluetoothGatt.GATT_SUCCESS))
    }

    suspend fun pushSmsReplyResult(success: Boolean): Map<String, Any?> = gattMutex.withLock {
        val activeGatt = gatt
            ?: return@withLock mapOf("ok" to false, "error" to "Watch is not connected")
        if (isUploading) return@withLock mapOf("ok" to false, "error" to "Upload active")
        val ctrlWrite = findCharacteristic(activeGatt, GtsProtocolConstants.SERVICE_UTE_CTRL, GtsProtocolConstants.CHAR_UTE_CTRL_WRITE)
            ?: return@withLock mapOf("ok" to false, "error" to "33F1 unavailable")
        val st = writeCharacteristicLocked(activeGatt, ctrlWrite, GtsSmartPackets.buildSmsReplyResult52(success), BluetoothGattCharacteristic.WRITE_TYPE_DEFAULT)
        mapOf("ok" to (st == BluetoothGatt.GATT_SUCCESS))
    }

    suspend fun queryBt3State(): Map<String, Any?> = gattMutex.withLock {
        val activeGatt = gatt
            ?: return@withLock mapOf("ok" to false, "error" to "Watch is not connected")
        if (isUploading) return@withLock mapOf("ok" to false, "error" to "Upload active")
        val dataWrite = findCharacteristic(activeGatt, GtsProtocolConstants.SERVICE_UTE_DATA, GtsProtocolConstants.CHAR_UTE_DATA_WRITE)
            ?: return@withLock mapOf("ok" to false, "error" to "34F1 unavailable")
        val pkt = GtsSettingsPackets.buildQueryBt3State38()
        val resp = sendDataExpectNotifyLocked(
            activeGatt, dataWrite, pkt,
            GtsProtocolConstants.CHAR_UTE_DATA_NOTIFY,
            predicate = { it.size >= 3 && it[0] == 0x38.toByte() && it[1] == 0x01.toByte() },
            timeoutMs = 3_500L,
        )
        if (resp == null) {
            return@withLock mapOf("ok" to false, "error" to "BT 3.0 state query timed out (0x38)")
        }
        var btName = connectedName ?: "QCY Watch GTS"
        var btMac = connectedMac ?: ""
        var switchState = 0
        var pairState = 0
        if (resp.size >= 31) {
            btName = String(resp, 2, 20, Charsets.US_ASCII).trim('\u0000', ' ')
            btMac = (22..27).joinToString(":") { "%02X".format(resp[it].toInt() and 0xFF) }
            switchState = resp[28].toInt() and 0xFF
            pairState = resp[29].toInt() and 0xFF
        }
        mapOf(
            "ok" to true,
            "name" to btName,
            "mac" to btMac,
            "bt3Enabled" to (switchState == 1),
            "bt3Paired" to (pairState == 1),
            "rawHex" to resp.toHex(),
        )
    }

    suspend fun setBt3Enabled(enabled: Boolean): Map<String, Any?> = gattMutex.withLock {
        val activeGatt = gatt
            ?: return@withLock mapOf("ok" to false, "error" to "Watch is not connected")
        if (isUploading) return@withLock mapOf("ok" to false, "error" to "Upload active")
        val dataWrite = findCharacteristic(activeGatt, GtsProtocolConstants.SERVICE_UTE_DATA, GtsProtocolConstants.CHAR_UTE_DATA_WRITE)
            ?: return@withLock mapOf("ok" to false, "error" to "34F1 unavailable")
        val st = writeCharacteristicLocked(activeGatt, dataWrite, GtsSettingsPackets.buildSetBt3Enabled38(enabled), BluetoothGattCharacteristic.WRITE_TYPE_NO_RESPONSE)
        if (st == BluetoothGatt.GATT_SUCCESS) {
            mapOf("ok" to true, "enabled" to enabled)
        } else {
            mapOf("ok" to false, "error" to "BT 3.0 toggle failed (status=$st)")
        }
    }

    suspend fun querySupportedSports(): Map<String, Any?> = gattMutex.withLock {
        val activeGatt = gatt
            ?: return@withLock mapOf("ok" to false, "error" to "Watch is not connected")
        if (isUploading) return@withLock mapOf("ok" to false, "error" to "Upload active")
        val ctrlWrite = findCharacteristic(activeGatt, GtsProtocolConstants.SERVICE_UTE_CTRL, GtsProtocolConstants.CHAR_UTE_CTRL_WRITE)
            ?: return@withLock mapOf("ok" to false, "error" to "33F1 unavailable")
        val resp = sendControlExpectNotifyLocked(
            activeGatt, ctrlWrite, GtsHealthPackets.buildQuerySupportedSports(),
            GtsProtocolConstants.CHAR_UTE_CTRL_NOTIFY,
            predicate = { it.size >= 4 && it[0] == 0xFD.toByte() && it[1] == 0x66.toByte() },
            timeoutMs = 3_000L,
        ) ?: return@withLock mapOf("ok" to false, "error" to "Supported sports query timed out (FD 66 AA)")
        mapOf(
            "ok" to true,
            "sportIds" to GtsHealthPackets.parseSupportedSportsFd66(resp),
            "rawHex" to resp.toHex(),
        )
    }

    suspend fun setActiveWatchFace(slotIndex: Int): Map<String, Any?> = gattMutex.withLock {
        val activeGatt = gatt
            ?: return@withLock mapOf("ok" to false, "error" to "Watch is not connected")
        if (isUploading) return@withLock mapOf("ok" to false, "error" to "Upload active")
        val ctrlWrite = findCharacteristic(activeGatt, GtsProtocolConstants.SERVICE_UTE_CTRL, GtsProtocolConstants.CHAR_UTE_CTRL_WRITE)
            ?: return@withLock mapOf("ok" to false, "error" to "33F1 unavailable")
        val pkt = GtsSettingsPackets.buildSetActiveWatchFace26(slotIndex)
        val st = writeCharacteristicLocked(activeGatt, ctrlWrite, pkt, BluetoothGattCharacteristic.WRITE_TYPE_DEFAULT)
        mapOf("ok" to (st == BluetoothGatt.GATT_SUCCESS), "slotIndex" to slotIndex)
    }

    suspend fun queryCurrentSport(): Map<String, Any?> = gattMutex.withLock {
        val activeGatt = gatt
            ?: return@withLock mapOf("ok" to false, "error" to "Watch is not connected")
        if (isUploading) return@withLock mapOf("ok" to false, "error" to "Upload active")
        val ctrlWrite = findCharacteristic(activeGatt, GtsProtocolConstants.SERVICE_UTE_CTRL, GtsProtocolConstants.CHAR_UTE_CTRL_WRITE)
            ?: return@withLock mapOf("ok" to false, "error" to "33F1 unavailable")
        val resp = sendControlExpectNotifyLocked(
            activeGatt, ctrlWrite, GtsHealthPackets.buildQueryActiveSport(),
            GtsProtocolConstants.CHAR_UTE_CTRL_NOTIFY,
            predicate = { it.size >= 3 && it[0] == 0xFD.toByte() && it[1] == 0xAA.toByte() },
            timeoutMs = 2_800L,
        ) ?: return@withLock mapOf("ok" to false, "error" to "Active sport query timed out (FD AA)")
        val parsed = GtsHealthPackets.parseCurrentSportFdAA(resp) ?: (false to 0)
        mapOf("ok" to true, "isActive" to parsed.first, "sportId" to parsed.second, "rawHex" to resp.toHex())
    }

    suspend fun queryDisplaySports(): Map<String, Any?> = gattMutex.withLock {
        val activeGatt = gatt
            ?: return@withLock mapOf("ok" to false, "error" to "Watch is not connected")
        if (isUploading) return@withLock mapOf("ok" to false, "error" to "Upload active")
        val ctrlWrite = findCharacteristic(activeGatt, GtsProtocolConstants.SERVICE_UTE_CTRL, GtsProtocolConstants.CHAR_UTE_CTRL_WRITE)
            ?: return@withLock mapOf("ok" to false, "error" to "33F1 unavailable")
        val collected = ArrayList<Int>()
        val doneFlag = AtomicBoolean(false)
        var lastRxMs = SystemClock.elapsedRealtime()
        healthFrameTap = { frame ->
            if (frame.size >= 3 && frame[0] == 0xFD.toByte() && frame[1] == 0x77.toByte()) {
                lastRxMs = SystemClock.elapsedRealtime()
                val (isDone, ids) = GtsHealthPackets.parseDisplaySportsFd77Frame(frame)
                collected.addAll(ids)
                if (isDone) doneFlag.set(true)
            }
        }
        try {
            val st = writeCharacteristicLocked(activeGatt, ctrlWrite, GtsHealthPackets.buildQueryDisplaySportsFd77(), BluetoothGattCharacteristic.WRITE_TYPE_DEFAULT)
            if (st != BluetoothGatt.GATT_SUCCESS) {
                return@withLock mapOf("ok" to false, "error" to "FD 77 AA write failed (status=$st)")
            }
            val startMs = SystemClock.elapsedRealtime()
            while (!doneFlag.get()) {
                delay(50L)
                val now = SystemClock.elapsedRealtime()
                if (now - startMs >= 4_500L || now - lastRxMs >= 1_400L) break
            }
        } finally {
            healthFrameTap = null
        }
        mapOf("ok" to true, "sportIds" to collected.distinct())
    }

    suspend fun setDisplaySports(sportIds: List<Int>): Map<String, Any?> = gattMutex.withLock {
        val activeGatt = gatt
            ?: return@withLock mapOf("ok" to false, "error" to "Watch is not connected")
        if (isUploading) return@withLock mapOf("ok" to false, "error" to "Upload active")
        val ctrlWrite = findCharacteristic(activeGatt, GtsProtocolConstants.SERVICE_UTE_CTRL, GtsProtocolConstants.CHAR_UTE_CTRL_WRITE)
            ?: return@withLock mapOf("ok" to false, "error" to "33F1 unavailable")
        val packets = GtsHealthPackets.buildDisplaySportsWritePacketsFd55(sportIds)
        if (packets.isEmpty()) return@withLock mapOf("ok" to false, "error" to "Sport list cannot be empty")
        for (pkt in packets) {
            val st = writeCharacteristicLocked(activeGatt, ctrlWrite, pkt, BluetoothGattCharacteristic.WRITE_TYPE_DEFAULT)
            if (st != BluetoothGatt.GATT_SUCCESS) {
                return@withLock mapOf("ok" to false, "error" to "FD 55 write failed (status=$st)")
            }
            delay(110L)
        }
        mapOf("ok" to true, "count" to sportIds.size)
    }

    suspend fun deleteWatchStressHistory(): Map<String, Any?> = gattMutex.withLock {
        val activeGatt = gatt
            ?: return@withLock mapOf("ok" to false, "error" to "Watch is not connected")
        if (isUploading) return@withLock mapOf("ok" to false, "error" to "Upload active")
        val dataWrite = findCharacteristic(activeGatt, GtsProtocolConstants.SERVICE_UTE_DATA, GtsProtocolConstants.CHAR_UTE_DATA_WRITE)
            ?: findCharacteristic(activeGatt, GtsProtocolConstants.SERVICE_UTE_CTRL, GtsProtocolConstants.CHAR_UTE_CTRL_WRITE)
            ?: return@withLock mapOf("ok" to false, "error" to "34F1/33F1 unavailable")
        val writeType = if (dataWrite.uuid == GtsProtocolConstants.CHAR_UTE_DATA_WRITE) {
            BluetoothGattCharacteristic.WRITE_TYPE_NO_RESPONSE
        } else {
            BluetoothGattCharacteristic.WRITE_TYPE_DEFAULT
        }
        val st = writeCharacteristicLocked(activeGatt, dataWrite, GtsHealthPackets.buildDeleteMoodStressData44(), writeType)
        mapOf("ok" to (st == BluetoothGatt.GATT_SUCCESS))
    }

    suspend fun runLabDiagnostic(kind: String): Map<String, Any?> = gattMutex.withLock {
        val activeGatt = gatt
            ?: return@withLock mapOf("ok" to false, "error" to "Watch is not connected")
        if (isUploading) return@withLock mapOf("ok" to false, "error" to "Upload active")
        val ctrlWrite = findCharacteristic(activeGatt, GtsProtocolConstants.SERVICE_UTE_CTRL, GtsProtocolConstants.CHAR_UTE_CTRL_WRITE)
            ?: return@withLock mapOf("ok" to false, "error" to "33F1 unavailable")

        when (kind) {
            "bt_mac" -> {
                val resp = sendControlExpectNotifyLocked(
                    activeGatt, ctrlWrite, GtsProtocolConstants.CMD_BT_MAC_QUERY,
                    GtsProtocolConstants.CHAR_UTE_CTRL_NOTIFY,
                    predicate = { it.size >= 7 && it[0] == 0xAE.toByte() },
                    timeoutMs = 3_000L,
                ) ?: return@withLock mapOf("ok" to false, "error" to "0xAE timeout")
                val mac = (1..6).joinToString(":") { "%02X".format(resp[it].toInt() and 0xFF) }
                mapOf("ok" to true, "kind" to kind, "summary" to "BT MAC: $mac", "rawHex" to resp.toHex())
            }
            "live_steps" -> {
                val resp = sendControlExpectNotifyLocked(
                    activeGatt, ctrlWrite, GtsProtocolConstants.CMD_LIVE_STEPS_QUERY,
                    GtsProtocolConstants.CHAR_UTE_CTRL_NOTIFY,
                    predicate = { it.size >= 4 && it[0] == 0xB1.toByte() },
                    timeoutMs = 3_000L,
                ) ?: return@withLock mapOf("ok" to false, "error" to "0xB1 timeout")
                val steps = if (resp.size >= 5) {
                    ((resp[1].toInt() and 0xFF) shl 24) or ((resp[2].toInt() and 0xFF) shl 16) or
                        ((resp[3].toInt() and 0xFF) shl 8) or (resp[4].toInt() and 0xFF)
                } else 0
                mapOf("ok" to true, "kind" to kind, "summary" to "Canlı adım (0xB1): $steps", "rawHex" to resp.toHex())
            }
            "gsensor" -> {
                val resp = sendControlExpectNotifyLocked(
                    activeGatt, ctrlWrite, GtsProtocolConstants.CMD_GSENSOR_QUERY,
                    GtsProtocolConstants.CHAR_UTE_CTRL_NOTIFY,
                    predicate = { it.size >= 2 && it[0] == 0xE7.toByte() },
                    timeoutMs = 3_000L,
                ) ?: return@withLock mapOf("ok" to false, "error" to "0xE7 G-sensor timeout")
                val summary = if (resp.size >= 7) {
                    val x = ((resp[1].toInt() shl 8) or (resp[2].toInt() and 0xFF)).toShort().toInt()
                    val y = ((resp[3].toInt() shl 8) or (resp[4].toInt() and 0xFF)).toShort().toInt()
                    val z = ((resp[5].toInt() shl 8) or (resp[6].toInt() and 0xFF)).toShort().toInt()
                    "STK8321 X=$x Y=$y Z=$z"
                } else {
                    "G-Sensor HEX: ${resp.toHex()}"
                }
                mapOf("ok" to true, "kind" to kind, "summary" to summary, "rawHex" to resp.toHex())
            }
            "hardfault_log", "sleep_log" -> {
                val cmd = if (kind == "hardfault_log") GtsProtocolConstants.CMD_DEBUG_HARDFAULT else GtsProtocolConstants.CMD_DEBUG_SLEEP_LOG
                val frames = ArrayList<String>()
                var lastRx = SystemClock.elapsedRealtime()
                healthFrameTap = { frame ->
                    if (frame.isNotEmpty() && (frame[0].toInt() and 0xFF) == 0xFE) {
                        lastRx = SystemClock.elapsedRealtime()
                        if (frames.size < 40) frames.add(frame.toHex())
                    }
                }
                try {
                    val st = writeCharacteristicLocked(activeGatt, ctrlWrite, cmd, BluetoothGattCharacteristic.WRITE_TYPE_DEFAULT)
                    if (st != BluetoothGatt.GATT_SUCCESS) {
                        return@withLock mapOf("ok" to false, "error" to "0xFE write failed ($st)")
                    }
                    val start = SystemClock.elapsedRealtime()
                    while (SystemClock.elapsedRealtime() - start < 3_500L && SystemClock.elapsedRealtime() - lastRx < 1_000L) {
                        delay(80L)
                    }
                } finally {
                    healthFrameTap = null
                }
                mapOf(
                    "ok" to true,
                    "kind" to kind,
                    "summary" to "${frames.size} paket alındı (${if (kind == "hardfault_log") "FE 06 01" else "FE 07 01"})",
                    "rawHex" to frames.take(8).joinToString("\n"),
                )
            }
            else -> mapOf("ok" to false, "error" to "Unknown diagnostic kind: $kind")
        }
    }

    // ── Phase 4: Health Biometrics & Multi-Sports Sync / Live Control ───────────

    /**
     * Sequentially syncs real health telemetry from QCY Watch GTS over `55FF/33F1` -> `33F2` + `34F2`:
     *   1. Hourly Steps (`B2 FA [ts]` -> `B2 FD`)
     *   2. 24h Continuous Heart Rate (`F7 FA [ts]` -> `F7 FD`)
     *   3. Sleep + REM (`31 01 [ts]` -> `32..` on `34F2` -> `31 02`)
     *   4. SpO2 Blood Oxygen (`34 FA [ts]` -> `34 FA FD`)
     *   5. Stress / Mood / Fatigue (`44 FA [ts]` -> `34F2` -> `44 FA FD`)
     *   6. Blood Pressure (`C8 FA [ts]` -> `C8 FD`)
     *   7. Breathe Rate (`3B FA [ts]` -> `3B FA FD`)
     *   8. Multi-Sport Workout History (`FD FA [ts]` -> `FD FD`)
     */
    suspend fun syncAllHealthData(
        heightCm: Int = 172,
        weightKg: Double = 70.0,
        sinceTimestamp: String? = null,
    ): Map<String, Any?> = gattMutex.withLock {
        val activeGatt = gatt
            ?: return@withLock mapOf("ok" to false, "error" to "Watch is not connected")
        if (isUploading) {
            return@withLock mapOf("ok" to false, "error" to "Watchface upload in progress")
        }
        val ctrlWrite = findCharacteristic(
            activeGatt,
            GtsProtocolConstants.SERVICE_UTE_CTRL,
            GtsProtocolConstants.CHAR_UTE_CTRL_WRITE,
        ) ?: return@withLock mapOf("ok" to false, "error" to "33F1 control characteristic unavailable")

        val stepsOut = LinkedHashMap<String, GtsStepHourly>()
        val hrOut = LinkedHashMap<String, GtsHrSample>()
        val sleepAcc = GtsHealthPackets.SleepRemAccumulator()
        val spo2Out = LinkedHashMap<String, GtsSpo2Sample>()
        val stressOut = LinkedHashMap<String, GtsStressSample>()
        val bpOut = LinkedHashMap<String, GtsBpSample>()
        val breatheOut = LinkedHashMap<String, GtsBreatheSample>()
        val standingOut = LinkedHashMap<String, GtsStandingSample>()
        val workoutAcc = GtsHealthPackets.WorkoutFdAccumulator()

        suspend fun collectStream(
            stepIndex: Int,
            stepKey: String,
            txPayload: ByteArray,
            idleTimeoutMs: Long = 1800L,
            maxDurationMs: Long = 9000L,
            onFrame: (ByteArray) -> Boolean, // returns true when stream is complete
        ) {
            emitEvent(
                "health_sync_progress",
                mapOf(
                    "step" to stepKey,
                    "percent" to ((stepIndex * 100) / 9).coerceIn(0, 99),
                )
            )
            var lastRxMs = SystemClock.elapsedRealtime()
            val doneFlag = AtomicBoolean(false)
            healthFrameTap = { frame ->
                lastRxMs = SystemClock.elapsedRealtime()
                if (onFrame(frame)) {
                    doneFlag.set(true)
                }
            }
            try {
                val st = writeCharacteristicLocked(
                    activeGatt,
                    ctrlWrite,
                    txPayload,
                    BluetoothGattCharacteristic.WRITE_TYPE_DEFAULT,
                )
                if (st != BluetoothGatt.GATT_SUCCESS) {
                    Log.w(TAG, "Health sync TX failed for $stepKey (status=$st)")
                    return
                }
                val startedMs = SystemClock.elapsedRealtime()
                while (!doneFlag.get()) {
                    delay(60L)
                    val now = SystemClock.elapsedRealtime()
                    if (now - startedMs >= maxDurationMs) break
                    if (now - lastRxMs >= idleTimeoutMs) break
                }
            } finally {
                healthFrameTap = null
            }
            delay(120L)
        }

        // 1. Steps (B2 FA [ts])
        collectStream(0, "steps", GtsHealthPackets.buildSyncSteps(sinceTimestamp)) { frame ->
            if (GtsHealthPackets.isStepSyncDone(frame)) return@collectStream true
            GtsHealthPackets.parseStepHourly(frame, heightCm, weightKg)?.let { rec ->
                stepsOut["${rec.dateKey}_${rec.hour}"] = rec
            }
            false
        }

        // 2. 24h Heart Rate (F7 FA [ts])
        collectStream(1, "heart_rate", GtsHealthPackets.buildSync24hHeartRate(sinceTimestamp)) { frame ->
            if (GtsHealthPackets.isHr24hSyncDone(frame)) return@collectStream true
            for (sample in GtsHealthPackets.parseHr24hOffline(frame)) {
                hrOut["${sample.dateKey}_${sample.minuteOfDay}"] = sample
            }
            false
        }

        // 3. Sleep + REM (31 01 [ts] -> 32.. on 34F2 -> 31 02)
        collectStream(2, "sleep", GtsHealthPackets.buildSyncSleepRem(sinceTimestamp), idleTimeoutMs = 2200L) { frame ->
            sleepAcc.feed(frame)
            sleepAcc.isComplete
        }

        // 4. SpO2 (34 FA [ts])
        collectStream(3, "spo2", GtsHealthPackets.buildSyncSpo2(sinceTimestamp)) { frame ->
            if (GtsHealthPackets.isSpo2SyncDone(frame)) return@collectStream true
            for (sample in GtsHealthPackets.parseSpo2Offline(frame)) {
                spo2Out["${sample.dateKey}_${sample.minuteOfDay}"] = sample
            }
            false
        }

        // 5. Stress / Mood / Fatigue (44 FA [ts] -> 34F2)
        collectStream(4, "stress", GtsHealthPackets.buildSyncStressMood(sinceTimestamp)) { frame ->
            if (GtsHealthPackets.isStressSyncDone(frame)) return@collectStream true
            for (sample in GtsHealthPackets.parseStressOffline(frame)) {
                stressOut["${sample.dateKey}_${sample.minuteOfDay}"] = sample
            }
            false
        }

        // 6. Blood Pressure (C8 FA [ts])
        collectStream(5, "blood_pressure", GtsHealthPackets.buildSyncBp(sinceTimestamp), idleTimeoutMs = 1200L) { frame ->
            if (GtsHealthPackets.isBpSyncDone(frame)) return@collectStream true
            GtsHealthPackets.parseBpOfflineC8(frame)?.let { rec ->
                bpOut["${rec.dateKey}_${rec.minuteOfDay}"] = rec
            }
            false
        }

        // 7. Breathe Rate (3B FA [ts])
        collectStream(6, "breathe", GtsHealthPackets.buildSyncBreathe(sinceTimestamp), idleTimeoutMs = 1200L) { frame ->
            if (GtsHealthPackets.isBreatheSyncDone(frame)) return@collectStream true
            for (sample in GtsHealthPackets.parseBreatheOffline3B(frame)) {
                breatheOut["${sample.dateKey}_${sample.minuteOfDay}"] = sample
            }
            false
        }

        // 8. Standing Hours History (3F 01 02 -> 3F 01 FA)
        collectStream(7, "standing", GtsHealthPackets.buildSyncStandingTime3F(), idleTimeoutMs = 1200L) { frame ->
            if (GtsHealthPackets.isStandingSyncDone3F(frame)) return@collectStream true
            for (sample in GtsHealthPackets.parseStandingOffline3F(frame)) {
                standingOut["${sample.dateKey}_${sample.startMinute}"] = sample
            }
            false
        }

        // 9. Multi-Sport Workouts (FD FA [ts])
        collectStream(8, "workouts", GtsHealthPackets.buildSyncWorkouts(sinceTimestamp), idleTimeoutMs = 2200L, maxDurationMs = 12_000L) { frame ->
            workoutAcc.feed(frame)
            workoutAcc.isAllDone()
        }

        emitEvent("health_sync_progress", mapOf("step" to "complete", "percent" to 100))

        val sleepNights = sleepAcc.results()
        val workouts = workoutAcc.results()
        Log.i(
            TAG,
            "Health sync complete: steps=${stepsOut.size} hr=${hrOut.size} sleep=${sleepNights.size} spo2=${spo2Out.size} stress=${stressOut.size} bp=${bpOut.size} breathe=${breatheOut.size} standing=${standingOut.size} workouts=${workouts.size}",
        )
        mapOf(
            "ok" to true,
            "stepsHourly" to stepsOut.values.map { it.toMap() },
            "hrSamples" to hrOut.values.map { it.toMap() },
            "sleepNights" to sleepNights.map { it.toMap() },
            "spo2Samples" to spo2Out.values.map { it.toMap() },
            "stressSamples" to stressOut.values.map { it.toMap() },
            "bpSamples" to bpOut.values.map { it.toMap() },
            "breatheSamples" to breatheOut.values.map { it.toMap() },
            "standingSamples" to standingOut.values.map { it.toMap() },
            "workouts" to workouts.map { it.toMap() },
        )
    }

    suspend fun sendHealthControlPacket(payload: ByteArray, label: String): Map<String, Any?> = gattMutex.withLock {
        val activeGatt = gatt
            ?: return@withLock mapOf("ok" to false, "error" to "Watch is not connected")
        if (isUploading) return@withLock mapOf("ok" to false, "error" to "Upload active")
        val ctrlWrite = findCharacteristic(
            activeGatt,
            GtsProtocolConstants.SERVICE_UTE_CTRL,
            GtsProtocolConstants.CHAR_UTE_CTRL_WRITE,
        ) ?: return@withLock mapOf("ok" to false, "error" to "33F1 unavailable")
        val st = writeCharacteristicLocked(activeGatt, ctrlWrite, payload, BluetoothGattCharacteristic.WRITE_TYPE_DEFAULT)
        if (st == BluetoothGatt.GATT_SUCCESS) {
            mapOf("ok" to true, "label" to label)
        } else {
            mapOf("ok" to false, "error" to "$label write failed (status=$st)")
        }
    }

    /**
     * Syncs up to 5 alarms using verified RH303LDV002985 `0xAB` 9-byte alarm packets (`0x020B576E`) on `33F1`.
     * Unused slots (up to 5) are explicitly disabled so deleted alarms clear on the watch.
     */
    suspend fun syncLabelAlarms(alarms: List<GtsWatchAlarm>): Map<String, Any?> = gattMutex.withLock {
        val activeGatt = gatt
            ?: return@withLock mapOf("ok" to false, "error" to "Watch is not connected")
        if (isUploading) return@withLock mapOf("ok" to false, "error" to "Upload active")
        val ctrlWrite = findCharacteristic(
            activeGatt,
            GtsProtocolConstants.SERVICE_UTE_CTRL,
            GtsProtocolConstants.CHAR_UTE_CTRL_WRITE,
        ) ?: return@withLock mapOf("ok" to false, "error" to "33F1 unavailable")

        val bySlot = LinkedHashMap<Int, GtsWatchAlarm>()
        alarms.take(5).forEachIndexed { idx, a ->
            val slot = (idx + 1).coerceIn(1, 5)
            bySlot[slot] = a.copy(id = slot)
        }
        for (slot in 1..5) {
            val item = bySlot[slot] ?: GtsWatchAlarm(
                id = slot,
                enabled = false,
                hour = 7,
                minute = 0,
                daysMask = 0x7F,
                label = "",
            )
            val pkt = GtsSettingsPackets.buildClassicAlarmPacketAB(item)
            val st = writeCharacteristicLocked(
                activeGatt,
                ctrlWrite,
                pkt,
                BluetoothGattCharacteristic.WRITE_TYPE_DEFAULT,
            )
            if (st != BluetoothGatt.GATT_SUCCESS) {
                return@withLock mapOf("ok" to false, "error" to "Alarm slot $slot write failed (status=$st)")
            }
            delay(140L)
        }
        mapOf("ok" to true, "count" to min(alarms.size, 5))
    }

    private fun failUpload(reason: String): Map<String, Any?> {
        Log.e(TAG, "Watchface upload failed: $reason")
        isUploading = false
        connectionState = if (gatt != null) "ready" else "disconnected"
        emitState()
        emitEvent("upload_progress", mapOf(
            "phase" to "error",
            "error" to reason,
        ))
        onNotificationTextChanged("SOLIS · ${connectedName ?: "QCY Watch GTS"}")
        return mapOf("ok" to false, "error" to reason)
    }

    private fun emitUploadProgress(
        phase: String,
        bytesSent: Int,
        totalBytes: Int,
        speedKiBs: Double,
        etaSeconds: Double,
        ackCount: Int,
    ) {
        val percent = if (totalBytes > 0) ((bytesSent * 100.0) / totalBytes).coerceIn(0.0, 100.0) else 0.0
        emitEvent("upload_progress", mapOf(
            "phase" to phase,
            "bytesSent" to bytesSent,
            "totalBytes" to totalBytes,
            "percent" to percent,
            "speedKiBs" to speedKiBs,
            "etaSeconds" to etaSeconds,
            "ackCount" to ackCount,
        ))
    }

    private suspend fun sendControlExpectNotifyLocked(
        activeGatt: BluetoothGatt,
        characteristic: BluetoothGattCharacteristic,
        command: ByteArray,
        notifyCharUuid: UUID,
        predicate: (ByteArray) -> Boolean,
        timeoutMs: Long = 3_500L,
    ): ByteArray? {
        val waiter = registerNotificationWaiter(notifyCharUuid, predicate)
        val status = writeCharacteristicLocked(
            activeGatt,
            characteristic,
            command,
            BluetoothGattCharacteristic.WRITE_TYPE_DEFAULT,
        )
        if (status != BluetoothGatt.GATT_SUCCESS) {
            notificationWaiters.remove(waiter)
            return null
        }
        return try {
            withTimeout(timeoutMs) { waiter.deferred.await() }
        } catch (_: Exception) {
            notificationWaiters.remove(waiter)
            null
        }
    }

    private suspend fun sendDataExpectNotifyLocked(
        activeGatt: BluetoothGatt,
        characteristic: BluetoothGattCharacteristic,
        command: ByteArray,
        notifyCharUuid: UUID,
        predicate: (ByteArray) -> Boolean,
        timeoutMs: Long = 3_500L,
    ): ByteArray? {
        val waiter = registerNotificationWaiter(notifyCharUuid, predicate)
        val status = writeCharacteristicLocked(
            activeGatt,
            characteristic,
            command,
            BluetoothGattCharacteristic.WRITE_TYPE_NO_RESPONSE,
        )
        if (status != BluetoothGatt.GATT_SUCCESS) {
            notificationWaiters.remove(waiter)
            return null
        }
        return try {
            withTimeout(timeoutMs) { waiter.deferred.await() }
        } catch (_: Exception) {
            notificationWaiters.remove(waiter)
            null
        }
    }

    private fun registerNotificationWaiter(
        charUuid: UUID,
        predicate: (ByteArray) -> Boolean,
    ): NotificationWaiter {
        val waiter = NotificationWaiter(charUuid, predicate, CompletableDeferred())
        notificationWaiters.add(waiter)
        return waiter
    }

    private suspend fun enableNotificationsLocked(
        activeGatt: BluetoothGatt,
        characteristic: BluetoothGattCharacteristic,
    ) {
        val cccd = characteristic.getDescriptor(GtsProtocolConstants.CCCD_UUID) ?: return
        GtsSafetyFirewall.assertCccdWriteAllowed(
            serviceUuid = characteristic.service?.uuid,
            characteristicUuid = characteristic.uuid,
            descriptorUuid = cccd.uuid,
        )
        activeGatt.setCharacteristicNotification(characteristic, true)

        val deferred = CompletableDeferred<Int>()
        pendingDescriptor.set(deferred)
        val started = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
            activeGatt.writeDescriptor(cccd, BluetoothGattDescriptor.ENABLE_NOTIFICATION_VALUE) ==
                BluetoothStatusCodes.SUCCESS
        } else {
            @Suppress("DEPRECATION")
            cccd.value = BluetoothGattDescriptor.ENABLE_NOTIFICATION_VALUE
            @Suppress("DEPRECATION")
            activeGatt.writeDescriptor(cccd)
        }
        if (!started) {
            pendingDescriptor.set(null)
            return
        }
        try {
            withTimeout(4_000L) { deferred.await() }
        } catch (_: Exception) {
            pendingDescriptor.set(null)
        }
    }

    private suspend fun readCharacteristicSafeLocked(
        activeGatt: BluetoothGatt,
        characteristic: BluetoothGattCharacteristic,
    ): ByteArray? {
        val deferred = CompletableDeferred<ByteArray>()
        pendingRead.set(deferred)
        if (!activeGatt.readCharacteristic(characteristic)) {
            pendingRead.set(null)
            return null
        }
        return try {
            withTimeout(4_000L) { deferred.await() }
        } catch (_: Exception) {
            pendingRead.set(null)
            null
        }
    }

    private suspend fun writeCharacteristicLocked(
        activeGatt: BluetoothGatt,
        characteristic: BluetoothGattCharacteristic,
        payload: ByteArray,
        writeType: Int,
    ): Int {
        // Mandatory hardware DFU firewall check on EVERY SINGLE BLE WRITE
        GtsSafetyFirewall.assertCharacteristicWriteAllowed(
            serviceUuid = characteristic.service?.uuid,
            characteristicUuid = characteristic.uuid,
            payload = payload,
        )

        val deferred = CompletableDeferred<Int>()
        pendingWrite.set(deferred)
        var started = false
        for (attempt in 0 until 4) {
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
                val res = activeGatt.writeCharacteristic(characteristic, payload, writeType)
                if (res == BluetoothStatusCodes.SUCCESS) {
                    gattBusyWedged = false
                    started = true
                    break
                }
                if (res == BluetoothStatusCodes.ERROR_GATT_WRITE_REQUEST_BUSY) {
                    if (attempt < 3) {
                        delay(60L * (attempt + 1))
                        continue
                    }
                    gattBusyWedged = true
                }
                Log.w(TAG, "writeCharacteristic API33 failed status=$res uuid=${characteristic.uuid}")
                break
            } else {
                characteristic.writeType = writeType
                @Suppress("DEPRECATION")
                characteristic.value = payload
                @Suppress("DEPRECATION")
                if (activeGatt.writeCharacteristic(characteristic)) {
                    started = true
                    break
                }
                if (attempt < 3) {
                    delay(60L * (attempt + 1))
                    continue
                }
                break
            }
        }
        if (!started) {
            pendingWrite.set(null)
            return BluetoothGatt.GATT_FAILURE
        }
        return try {
            withTimeout(5_000L) { deferred.await() }
        } catch (_: Exception) {
            pendingWrite.set(null)
            BluetoothGatt.GATT_FAILURE
        }
    }

    private suspend fun readRssiLocked(activeGatt: BluetoothGatt): Int? {
        val deferred = CompletableDeferred<Int>()
        pendingRssi.set(deferred)
        if (!activeGatt.readRemoteRssi()) {
            pendingRssi.set(null)
            return null
        }
        return try {
            withTimeout(3_000L) { deferred.await() }
        } catch (_: Exception) {
            pendingRssi.set(null)
            null
        }
    }

    private fun findCharacteristic(
        activeGatt: BluetoothGatt,
        serviceUuid: UUID,
        charUuid: UUID,
    ): BluetoothGattCharacteristic? = activeGatt.getService(serviceUuid)?.getCharacteristic(charUuid)

    private fun closeGattInternal() {
        val current = gatt
        gatt = null
        try {
            current?.disconnect()
            current?.close()
        } catch (e: Exception) {
            Log.w(TAG, "closeGatt error: ${e.message}")
        }
        failAllPending("Disconnected")
        isUploading = false
        isSessionBound = false
        gattBusyWedged = false
        connectionState = "disconnected"
        emitState()
        onNotificationTextChanged("SOLIS · Saat bağlı değil")
    }

    private fun failAllPending(reason: String) {
        val ex = IllegalStateException(reason)
        pendingConnect.getAndSet(null)?.completeExceptionally(ex)
        pendingMtu.getAndSet(null)?.completeExceptionally(ex)
        pendingServices.getAndSet(null)?.completeExceptionally(ex)
        pendingRead.getAndSet(null)?.completeExceptionally(ex)
        pendingWrite.getAndSet(null)?.completeExceptionally(ex)
        pendingDescriptor.getAndSet(null)?.completeExceptionally(ex)
        pendingRssi.getAndSet(null)?.completeExceptionally(ex)
        for (waiter in notificationWaiters) {
            waiter.deferred.completeExceptionally(ex)
        }
        notificationWaiters.clear()
    }

    private fun handleCharacteristicNotification(charUuid: UUID, value: ByteArray) {
        // CRITICAL: Sleep blocks (`0x32..`) and Mood/Stress (`0x44 FA`) arrive on `34F2` (`CHAR_UTE_DATA_NOTIFY`)!
        if (charUuid == GtsProtocolConstants.CHAR_UTE_CTRL_NOTIFY ||
            charUuid == GtsProtocolConstants.CHAR_UTE_DATA_NOTIFY
        ) {
            healthFrameTap?.invoke(value)
        }
        for (waiter in notificationWaiters) {
            if (waiter.charUuid == charUuid && waiter.predicate(value)) {
                if (notificationWaiters.remove(waiter)) {
                    waiter.deferred.complete(value)
                }
            }
        }
        dispatchWatchInitiatedAction(value)
        dispatchLiveHealthNotification(value)
        emitEvent("ble_notify", mapOf(
            "characteristic" to charUuid.toString(),
            "hex" to value.toHex(),
        ))
    }

    private fun dispatchLiveHealthNotification(frame: ByteArray) {
        if (frame.size < 2 || healthFrameTap != null) return
        val op = frame[0].toInt() and 0xFF
        when (op) {
            0xE5 -> {
                GtsHealthPackets.parseLiveHrE5(frame)?.let { (bpm, isFinal) ->
                    emitEvent("live_hr", mapOf("bpm" to bpm, "isFinal" to isFinal))
                }
            }
            0xF7 -> {
                GtsHealthPackets.parseHr24hRealtime(frame)?.let { sample ->
                    emitEvent(
                        "live_hr",
                        mapOf(
                            "bpm" to sample.bpm,
                            "isFinal" to true,
                            "dateKey" to sample.dateKey,
                            "minuteOfDay" to sample.minuteOfDay,
                        )
                    )
                }
            }
            0x34 -> {
                GtsHealthPackets.parseLiveSpo2(frame)?.let { (spo2, isFinal) ->
                    emitEvent("live_spo2", mapOf("spo2" to spo2, "isFinal" to isFinal))
                }
            }
            0x44 -> {
                GtsHealthPackets.parseLiveStress44(frame)?.let { map ->
                    val out = LinkedHashMap<String, Any?>()
                    out["type"] = "live_stress"
                    out.putAll(map)
                    emitEvent("live_stress", out)
                }
            }
            0xC7 -> {
                GtsHealthPackets.parseLiveBpC7(frame)?.let { (sys, dia, isFinal) ->
                    emitEvent("live_bp", mapOf("systolic" to sys, "diastolic" to dia, "isFinal" to isFinal))
                }
            }
            0x3B -> {
                GtsHealthPackets.parseLiveBreathe3B(frame)?.let { (bpm, isFinal) ->
                    emitEvent("live_breathe", mapOf("breathsPerMin" to bpm, "isFinal" to isFinal))
                }
            }
            0xFD -> {
                GtsHealthPackets.parseLiveWorkoutFd(frame)?.let { sample ->
                    emitEvent("live_workout", sample.toMap())
                }
            }
        }
    }

    /**
     * Decodes verified Watch -> Phone interactive button events from `33F2` / `34F2`
     * (`BluetoothLeService.java` L1815..1965 & L4574): Camera Shutter, Music Control, Find Phone,
     * Call Reject/Mute, and Watch Quick SMS Reply (`0x52`).
     */
    private fun dispatchWatchInitiatedAction(frame: ByteArray) {
        if (frame.size < 2) return
        val op = frame[0].toInt() and 0xFF
        val sub = frame[1].toInt() and 0xFF
        when (op) {
            0x52 -> {
                GtsSmartPackets.parseWatchQuickSmsReply52(frame)?.let { (phone, msg) ->
                    onWatchAction("quick_sms_reply", mapOf("phone" to phone, "message" to msg))
                }
            }
            0xC4 -> {
                if (sub == 0x02) {
                    onWatchAction("camera_shutter", mapOf("trigger" to "shake"))
                }
            }
            0xD1 -> when (sub) {
                0x02 -> onWatchAction("call_reject", emptyMap())
                0x03 -> onWatchAction("camera_shutter", mapOf("trigger" to "button"))
                0x07 -> onWatchAction("media_play_pause", emptyMap())
                0x08 -> onWatchAction("media_next", emptyMap())
                0x09 -> onWatchAction("media_previous", emptyMap())
                0x0A -> {
                    if (frame.size == 2) {
                        onWatchAction("find_phone_start", emptyMap())
                    } else if (frame.size >= 4 && (frame[3].toInt() and 0xFF) == 0) {
                        onWatchAction("find_phone_stop", emptyMap())
                    }
                }
                0x0D -> onWatchAction("media_volume_up", emptyMap())
                0x0E -> onWatchAction("media_volume_down", emptyMap())
                0x12 -> {
                    if (frame.size >= 3 && (frame[2].toInt() and 0xFF) == 0x02) {
                        onWatchAction("call_mute", emptyMap())
                    }
                }
            }
        }
    }

    private val gattCallback = object : BluetoothGattCallback() {
        override fun onConnectionStateChange(gatt: BluetoothGatt, status: Int, newState: Int) {
            Log.i(TAG, "onConnectionStateChange: status=$status newState=$newState")
            if (newState == BluetoothProfile.STATE_CONNECTED && status == BluetoothGatt.GATT_SUCCESS) {
                pendingConnect.getAndSet(null)?.complete(Unit)
            } else if (newState == BluetoothProfile.STATE_DISCONNECTED) {
                if (this@GtsBleManager.gatt === gatt) {
                    this@GtsBleManager.gatt = null
                    try {
                        gatt.close()
                    } catch (_: Exception) {
                    }
                    failAllPending("GATT disconnected (status=$status)")
                    isUploading = false
                    isSessionBound = false
                    connectionState = "disconnected"
                    emitState()
                    onNotificationTextChanged("SOLIS · Bağlantı kesildi")
                }
            }
        }

        override fun onMtuChanged(gatt: BluetoothGatt, mtu: Int, status: Int) {
            Log.i(TAG, "onMtuChanged: mtu=$mtu status=$status")
            pendingMtu.getAndSet(null)?.complete(if (status == BluetoothGatt.GATT_SUCCESS) mtu else 23)
        }

        override fun onServicesDiscovered(gatt: BluetoothGatt, status: Int) {
            Log.i(TAG, "onServicesDiscovered: status=$status count=${gatt.services.size}")
            pendingServices.getAndSet(null)?.complete(status == BluetoothGatt.GATT_SUCCESS)
        }

        // API 33+ callback
        override fun onCharacteristicRead(
            gatt: BluetoothGatt,
            characteristic: BluetoothGattCharacteristic,
            value: ByteArray,
            status: Int,
        ) {
            val deferred = pendingRead.getAndSet(null) ?: return
            if (status == BluetoothGatt.GATT_SUCCESS) {
                deferred.complete(value.copyOf())
            } else {
                deferred.completeExceptionally(IllegalStateException("Read failed: $status"))
            }
        }

        // API 26-32 fallback
        @Deprecated("Deprecated in API 33")
        @Suppress("DEPRECATION")
        override fun onCharacteristicRead(
            gatt: BluetoothGatt,
            characteristic: BluetoothGattCharacteristic,
            status: Int,
        ) {
            val deferred = pendingRead.getAndSet(null) ?: return
            if (status == BluetoothGatt.GATT_SUCCESS) {
                deferred.complete(characteristic.value?.copyOf() ?: ByteArray(0))
            } else {
                deferred.completeExceptionally(IllegalStateException("Read failed: $status"))
            }
        }

        override fun onCharacteristicWrite(
            gatt: BluetoothGatt,
            characteristic: BluetoothGattCharacteristic,
            status: Int,
        ) {
            pendingWrite.getAndSet(null)?.complete(status)
        }

        override fun onDescriptorWrite(
            gatt: BluetoothGatt,
            descriptor: BluetoothGattDescriptor,
            status: Int,
        ) {
            pendingDescriptor.getAndSet(null)?.complete(status)
        }

        // API 33+ callback
        override fun onCharacteristicChanged(
            gatt: BluetoothGatt,
            characteristic: BluetoothGattCharacteristic,
            value: ByteArray,
        ) {
            handleCharacteristicNotification(characteristic.uuid, value.copyOf())
        }

        // API 26-32 fallback
        @Deprecated("Deprecated in API 33")
        @Suppress("DEPRECATION")
        override fun onCharacteristicChanged(
            gatt: BluetoothGatt,
            characteristic: BluetoothGattCharacteristic,
        ) {
            handleCharacteristicNotification(
                characteristic.uuid,
                characteristic.value?.copyOf() ?: ByteArray(0),
            )
        }

        override fun onReadRemoteRssi(gatt: BluetoothGatt, rssi: Int, status: Int) {
            val deferred = pendingRssi.getAndSet(null) ?: return
            if (status == BluetoothGatt.GATT_SUCCESS) {
                deferred.complete(rssi)
            } else {
                deferred.completeExceptionally(IllegalStateException("RSSI read failed: $status"))
            }
        }
    }

    private fun emitState() {
        emitEvent("state", currentStatus())
    }

    private fun emitEvent(type: String, payload: Map<String, Any?>) {
        val wrapped = LinkedHashMap<String, Any?>()
        wrapped["type"] = type
        wrapped.putAll(payload)
        onEvent(wrapped)
    }

    private fun ByteArray.toHex(): String = joinToString("") { "%02x".format(it) }
}
