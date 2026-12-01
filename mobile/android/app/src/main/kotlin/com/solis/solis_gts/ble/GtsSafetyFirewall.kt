package com.solis.solis_gts.ble

import java.util.UUID
import java.util.concurrent.atomic.AtomicInteger

class GtsSafetyViolationException(message: String) : SecurityException(message)

/**
 * Hardware Safety Firewall enforcing strict write isolation for QCY Watch GTS.
 *
 * Defense-in-depth policy:
 *  1. Explicitly denies every RealSil DFU / Silent-Mode OTA / Vendor service & characteristic
 *     (`D0FF/FFD1`, `6287/6387/6487`, `02FD`), preventing accidental bricking on single-bank OTA.
 *  2. Enforces a strict allowlist: ONLY `55FF/33F1`, `56FF/34F1`, and CCCD `2902` on `33F2`/`34F2`
 *     may ever receive GATT writes.
 *  3. Explicitly blocks destructive command opcodes (`33 01` unbind/reset outside user wipe).
 */
object GtsSafetyFirewall {
    private val blockedAttemptsCounter = AtomicInteger(0)

    private val forbiddenServices: Set<UUID> = setOf(
        GtsProtocolConstants.SERVICE_REALSIL_DFU,
        GtsProtocolConstants.SERVICE_REALSIL_SILENT_DFU,
        GtsProtocolConstants.SERVICE_REALTEK_VENDOR_02FD,
    )

    private val forbiddenCharacteristics: Set<UUID> = setOf(
        GtsProtocolConstants.CHAR_REALSIL_DFU_CTRL,
        GtsProtocolConstants.CHAR_REALSIL_SILENT_6387,
        GtsProtocolConstants.CHAR_REALSIL_SILENT_6487,
    )

    private val allowedWriteCharacteristics: Map<UUID, UUID> = mapOf(
        GtsProtocolConstants.CHAR_UTE_CTRL_WRITE to GtsProtocolConstants.SERVICE_UTE_CTRL,
        GtsProtocolConstants.CHAR_UTE_DATA_WRITE to GtsProtocolConstants.SERVICE_UTE_DATA,
    )

    private val allowedNotifyCharacteristics: Map<UUID, UUID> = mapOf(
        GtsProtocolConstants.CHAR_UTE_CTRL_NOTIFY to GtsProtocolConstants.SERVICE_UTE_CTRL,
        GtsProtocolConstants.CHAR_UTE_DATA_NOTIFY to GtsProtocolConstants.SERVICE_UTE_DATA,
    )

    fun blockedAttemptCount(): Int = blockedAttemptsCounter.get()

    fun assertCharacteristicWriteAllowed(
        serviceUuid: UUID?,
        characteristicUuid: UUID,
        payload: ByteArray,
    ) {
        if (serviceUuid != null && serviceUuid in forbiddenServices) {
            blockedAttemptsCounter.incrementAndGet()
            throw GtsSafetyViolationException(
                "BLOCKED BY DFU FIREWALL: Write to forbidden service $serviceUuid ($characteristicUuid)"
            )
        }
        if (characteristicUuid in forbiddenCharacteristics) {
            blockedAttemptsCounter.incrementAndGet()
            throw GtsSafetyViolationException(
                "BLOCKED BY DFU FIREWALL: Write to forbidden characteristic $characteristicUuid"
            )
        }
        val expectedService = allowedWriteCharacteristics[characteristicUuid]
        if (expectedService == null) {
            blockedAttemptsCounter.incrementAndGet()
            throw GtsSafetyViolationException(
                "BLOCKED BY WRITE ALLOWLIST: Characteristic $characteristicUuid is not approved for writes"
            )
        }
        if (serviceUuid != null && serviceUuid != expectedService) {
            blockedAttemptsCounter.incrementAndGet()
            throw GtsSafetyViolationException(
                "BLOCKED BY WRITE ALLOWLIST: Characteristic $characteristicUuid does not belong to service $serviceUuid"
            )
        }
        if (payload.isEmpty()) {
            blockedAttemptsCounter.incrementAndGet()
            throw GtsSafetyViolationException("BLOCKED: Refusing empty BLE write payload")
        }
        // Guard against accidental unbind/clear-account (`33 01`) on 33F1
        if (characteristicUuid == GtsProtocolConstants.CHAR_UTE_CTRL_WRITE &&
            payload.size >= 2 &&
            payload[0] == 0x33.toByte() &&
            payload[1] == 0x01.toByte()
        ) {
            blockedAttemptsCounter.incrementAndGet()
            throw GtsSafetyViolationException("BLOCKED: Refusing 33 01 account-unbind command")
        }
    }

    fun assertCccdWriteAllowed(
        serviceUuid: UUID?,
        characteristicUuid: UUID,
        descriptorUuid: UUID,
    ) {
        if (serviceUuid != null && serviceUuid in forbiddenServices) {
            blockedAttemptsCounter.incrementAndGet()
            throw GtsSafetyViolationException(
                "BLOCKED BY DFU FIREWALL: Descriptor write on forbidden service $serviceUuid"
            )
        }
        if (descriptorUuid != GtsProtocolConstants.CCCD_UUID) {
            blockedAttemptsCounter.incrementAndGet()
            throw GtsSafetyViolationException(
                "BLOCKED BY ALLOWLIST: Non-CCCD descriptor $descriptorUuid write denied"
            )
        }
        val expectedService = allowedNotifyCharacteristics[characteristicUuid]
        if (expectedService == null || (serviceUuid != null && serviceUuid != expectedService)) {
            blockedAttemptsCounter.incrementAndGet()
            throw GtsSafetyViolationException(
                "BLOCKED BY ALLOWLIST: CCCD write denied for $characteristicUuid ($serviceUuid)"
            )
        }
    }

    fun statusSnapshot(): Map<String, Any> = mapOf(
        "active" to true,
        "blockedServices" to listOf("0000D0FF (RealSil DFU)", "00006287 (Silent DFU)", "000002FD (Vendor)"),
        "blockedCharacteristics" to listOf("FFD1", "6387", "6487"),
        "allowedWriteChannels" to listOf("55FF/33F1", "56FF/34F1"),
        "blockedAttempts" to blockedAttemptsCounter.get(),
    )
}
