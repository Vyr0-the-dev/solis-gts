package com.solis.solis_gts.ble

import java.util.Calendar
import kotlin.math.min

data class GtsOnlineDialPacketPlan(
    val payloadChunkSize: Int,
    val dataPackets: List<ByteArray>,
    val finishPacket: ByteArray,
)

/**
 * Exact Kotlin port of verified `WinRtOnlineDialPacketPlanner` (27/27 tests PASS +
 * live-proven across 13 custom RLE watchfaces on RH303LDV002985).
 */
object GtsPacketPlanner {
    const val SECTION_BOUNDARY_BYTES: Int = 4096

    fun build(dialData: ByteArray, maxCommunicationLength: Int): GtsOnlineDialPacketPlan {
        require(dialData.isNotEmpty()) { "Watchface binary cannot be empty" }
        require(dialData.size <= GtsProtocolConstants.MAX_DIAL_BYTES) {
            "Watchface binary (${dialData.size} B) exceeds 1 MiB hardware limit"
        }
        require(maxCommunicationLength >= 0) { "maxCommunicationLength cannot be negative" }

        val commLen = if (maxCommunicationLength < 40) 100 else maxCommunicationLength
        var chunkSize = commLen - 3
        if (chunkSize < 1) {
            chunkSize = 240
        }

        val packets = ArrayList<ByteArray>((dialData.size + chunkSize - 1) / chunkSize)
        var offset = 0
        var section = 0
        while (offset < dialData.size) {
            val length = min(chunkSize, dialData.size - offset)
            val packet = ByteArray(3 + length)
            packet[0] = 0x27
            packet[1] = ((section shr 8) and 0xFF).toByte()
            packet[2] = (section and 0xFF).toByte()
            System.arraycopy(dialData, offset, packet, 3, length)
            packets.add(packet)
            offset += length
            section++
        }

        return GtsOnlineDialPacketPlan(
            payloadChunkSize = chunkSize,
            dataPackets = packets,
            finishPacket = GtsProtocolConstants.CMD_DIAL_UPLOAD_FINISH.copyOf(),
        )
    }

    fun expectsSectionReady(
        cumulativePayloadBytes: Int,
        previousBoundary: Int,
        isTrailingPartial: Boolean,
    ): Boolean {
        if (isTrailingPartial) {
            return false
        }
        return (cumulativePayloadBytes / SECTION_BOUNDARY_BYTES) > previousBoundary
    }
}

/**
 * Builds the verified UTE `0xA3` time-sync command matching `WriteCommandToBLE.syncBLETime()`
 * (2-byte Big-Endian year followed by month, day, hour, minute, second).
 */
object GtsTimeSync {
    fun buildCommand(
        year: Int,
        month: Int,
        day: Int,
        hour: Int,
        minute: Int,
        second: Int,
    ): ByteArray {
        require(year in 2000..2099) { "Year must be between 2000 and 2099, got $year" }
        require(month in 1..12) { "Month must be 1..12, got $month" }
        require(day in 1..31) { "Day must be 1..31, got $day" }
        require(hour in 0..23) { "Hour must be 0..23, got $hour" }
        require(minute in 0..59) { "Minute must be 0..59, got $minute" }
        require(second in 0..59) { "Second must be 0..59, got $second" }

        return byteArrayOf(
            0xA3.toByte(),
            ((year shr 8) and 0xFF).toByte(),
            (year and 0xFF).toByte(),
            month.toByte(),
            day.toByte(),
            hour.toByte(),
            minute.toByte(),
            second.toByte(),
        )
    }

    fun buildNowCommand(): ByteArray {
        val cal = Calendar.getInstance()
        return buildCommand(
            year = cal.get(Calendar.YEAR),
            month = cal.get(Calendar.MONTH) + 1,
            day = cal.get(Calendar.DAY_OF_MONTH),
            hour = cal.get(Calendar.HOUR_OF_DAY),
            minute = cal.get(Calendar.MINUTE),
            second = cal.get(Calendar.SECOND),
        )
    }
}
