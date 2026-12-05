package com.solis.solis_gts.ble

import java.util.UUID

/**
 * Authoritative GATT UUIDs and protocol constants for QCY Watch GTS
 * (WA22GTSA / firmware RH303LDV002985).
 */
object GtsProtocolConstants {
    // Advertised discovery UUIDs
    val SERVICE_ADVERTISED_5536: UUID = UUID.fromString("00005536-0000-1000-8000-00805f9b34fb")
    val SERVICE_ADVERTISED_2222: UUID = UUID.fromString("00002222-0000-1000-8000-00805f9b34fb")

    // Standard GATT services & characteristics (read-only)
    val SERVICE_GAP: UUID = UUID.fromString("00001800-0000-1000-8000-00805f9b34fb")
    val CHAR_DEVICE_NAME: UUID = UUID.fromString("00002a00-0000-1000-8000-00805f9b34fb")
    val SERVICE_BATTERY: UUID = UUID.fromString("0000180f-0000-1000-8000-00805f9b34fb")
    val CHAR_FAKE_BATTERY: UUID = UUID.fromString("00002a19-0000-1000-8000-00805f9b34fb")
    val CCCD_UUID: UUID = UUID.fromString("00002902-0000-1000-8000-00805f9b34fb")

    // Verified UTE control & BLE5 bulk data channels
    val SERVICE_UTE_CTRL: UUID = UUID.fromString("000055ff-0000-1000-8000-00805f9b34fb")
    val CHAR_UTE_CTRL_WRITE: UUID = UUID.fromString("000033f1-0000-1000-8000-00805f9b34fb")
    val CHAR_UTE_CTRL_NOTIFY: UUID = UUID.fromString("000033f2-0000-1000-8000-00805f9b34fb")

    val SERVICE_UTE_DATA: UUID = UUID.fromString("000056ff-0000-1000-8000-00805f9b34fb")
    val CHAR_UTE_DATA_WRITE: UUID = UUID.fromString("000034f1-0000-1000-8000-00805f9b34fb")
    val CHAR_UTE_DATA_NOTIFY: UUID = UUID.fromString("000034f2-0000-1000-8000-00805f9b34fb")

    // DANGEROUS RealSil DFU & Vendor services — PERMANENTLY BLOCKED FOR WRITE
    val SERVICE_REALSIL_DFU: UUID = UUID.fromString("0000d0ff-0000-1000-8000-00805f9b34fb")
    val CHAR_REALSIL_DFU_CTRL: UUID = UUID.fromString("0000ffd1-0000-1000-8000-00805f9b34fb")
    val SERVICE_REALSIL_SILENT_DFU: UUID = UUID.fromString("00006287-0000-1000-8000-00805f9b34fb")
    val CHAR_REALSIL_SILENT_6387: UUID = UUID.fromString("00006387-0000-1000-8000-00805f9b34fb")
    val CHAR_REALSIL_SILENT_6487: UUID = UUID.fromString("00006487-0000-1000-8000-00805f9b34fb")
    val SERVICE_REALTEK_VENDOR_02FD: UUID = UUID.fromString("000002fd-3c17-d293-8e48-14fe2e4da212")

    // Safe RealSil read-only info characteristics
    val CHAR_REALSIL_INACTIVE_BANK: UUID = UUID.fromString("0000ffe1-0000-1000-8000-00805f9b34fb")

    const val TARGET_MTU: Int = 247
    const val DEFAULT_MAX_COMM_LEN: Int = 244
    const val MAX_DIAL_BYTES: Int = 1_048_576
    const val COMMAND_SPACING_MS: Long = 280L

    // Verified read-only UTE commands
    val CMD_FIRMWARE: ByteArray = byteArrayOf(0xA1.toByte())
    val CMD_BATTERY_A2: ByteArray = byteArrayOf(0xA2.toByte())
    val CMD_DIAL_CONFIG: ByteArray = byteArrayOf(0x26, 0x01)
    val CMD_DIAL_SLOT_0: ByteArray = byteArrayOf(0x26, 0x05, 0x00)

    // Deep read-only UTE getters
    val CMD_LANGUAGE_QUERY: ByteArray = byteArrayOf(0xAF.toByte(), 0xAA.toByte())
    val CMD_QUICK_SWITCH_SUP: ByteArray = byteArrayOf(0xBE.toByte(), 0x01)
    val CMD_QUICK_SWITCH_STATE: ByteArray = byteArrayOf(0xBE.toByte(), 0x02)
    val CMD_PUSH_MSG_QUERY: ByteArray = byteArrayOf(0xDB.toByte(), 0xAA.toByte())
    val CMD_SPO2_STATUS: ByteArray = byteArrayOf(0x34, 0xAA.toByte())
    val CMD_SOS_COUNT: ByteArray = byteArrayOf(0x37, 0xAA.toByte())
    val CMD_BT_MAC_QUERY: ByteArray = byteArrayOf(0xAE.toByte())
    val CMD_LIVE_STEPS_QUERY: ByteArray = byteArrayOf(0xB1.toByte())
    val CMD_GSENSOR_QUERY: ByteArray = byteArrayOf(0xE7.toByte())
    val CMD_MOOD_ALGO_QUERY: ByteArray = byteArrayOf(0x44, 0x0F)
    val CMD_MOOD_ACTIVE_QUERY: ByteArray = byteArrayOf(0x44, 0x0D)
    val CMD_DEBUG_HARDFAULT: ByteArray = byteArrayOf(0xFE.toByte(), 0x06, 0x01)
    val CMD_DEBUG_SLEEP_LOG: ByteArray = byteArrayOf(0xFE.toByte(), 0x07, 0x01)

    // Official watchface upload handshake packets
    val CMD_BIND_SESSION: ByteArray = byteArrayOf(0x33, 0x02, 0x01, 0x68, 0x75, 0x19)
    val CMD_PRE_DIAL_SYNC: ByteArray = byteArrayOf(0xD1.toByte(), 0x0C, 0x02)
    val CMD_DIAL_UPLOAD_TRIGGER: ByteArray = byteArrayOf(0x26, 0x02)
    val CMD_DIAL_UPLOAD_FINISH: ByteArray = byteArrayOf(0x26, 0x03, 0x00)
}
