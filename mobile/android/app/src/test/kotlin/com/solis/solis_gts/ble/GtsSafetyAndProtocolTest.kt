package com.solis.solis_gts.ble

import org.junit.Assert.assertArrayEquals
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Assert.fail
import org.junit.Test
import java.util.UUID

class GtsSafetyAndProtocolTest {

    @Test
    fun firewallBlocksRealSilDfuControlAndSilentOta() {
        val forbiddenPairs = listOf(
            GtsProtocolConstants.SERVICE_REALSIL_DFU to GtsProtocolConstants.CHAR_REALSIL_DFU_CTRL,
            GtsProtocolConstants.SERVICE_REALSIL_SILENT_DFU to GtsProtocolConstants.CHAR_REALSIL_SILENT_6387,
            GtsProtocolConstants.SERVICE_REALSIL_SILENT_DFU to GtsProtocolConstants.CHAR_REALSIL_SILENT_6487,
            GtsProtocolConstants.SERVICE_REALTEK_VENDOR_02FD to UUID.fromString("0000fd03-3c17-d293-8e48-14fe2e4da212"),
        )
        for ((service, charUuid) in forbiddenPairs) {
            try {
                GtsSafetyFirewall.assertCharacteristicWriteAllowed(service, charUuid, byteArrayOf(0x02))
                fail("Expected GtsSafetyViolationException for $service / $charUuid")
            } catch (_: GtsSafetyViolationException) {
                // Expected
            }
        }
    }

    @Test
    fun firewallBlocksUnbind3301AndUnknownCharacteristics() {
        try {
            GtsSafetyFirewall.assertCharacteristicWriteAllowed(
                GtsProtocolConstants.SERVICE_UTE_CTRL,
                GtsProtocolConstants.CHAR_UTE_CTRL_WRITE,
                byteArrayOf(0x33, 0x01),
            )
            fail("Expected 33 01 unbind command to be blocked")
        } catch (_: GtsSafetyViolationException) {
            // Expected
        }

        for (dangerousOp in listOf(0xAD, 0xE8, 0xA8, 0xF2)) {
            try {
                GtsSafetyFirewall.assertCharacteristicWriteAllowed(
                    GtsProtocolConstants.SERVICE_UTE_CTRL,
                    GtsProtocolConstants.CHAR_UTE_CTRL_WRITE,
                    byteArrayOf(dangerousOp.toByte(), 0x01),
                )
                fail("Expected dangerous opcode 0x${dangerousOp.toString(16)} to be blocked")
            } catch (_: GtsSafetyViolationException) {
                // Expected
            }
        }

        try {
            GtsSafetyFirewall.assertCharacteristicWriteAllowed(
                GtsProtocolConstants.SERVICE_BATTERY,
                GtsProtocolConstants.CHAR_FAKE_BATTERY,
                byteArrayOf(0x01),
            )
            fail("Expected non-allowlisted characteristic write to be blocked")
        } catch (_: GtsSafetyViolationException) {
            // Expected
        }
    }

    @Test
    fun firewallAllowsVerifiedUteChannels() {
        GtsSafetyFirewall.assertCharacteristicWriteAllowed(
            GtsProtocolConstants.SERVICE_UTE_CTRL,
            GtsProtocolConstants.CHAR_UTE_CTRL_WRITE,
            GtsProtocolConstants.CMD_BATTERY_A2,
        )
        GtsSafetyFirewall.assertCharacteristicWriteAllowed(
            GtsProtocolConstants.SERVICE_UTE_DATA,
            GtsProtocolConstants.CHAR_UTE_DATA_WRITE,
            byteArrayOf(0x27, 0x00, 0x00, 0x01),
        )
        GtsSafetyFirewall.assertCccdWriteAllowed(
            GtsProtocolConstants.SERVICE_UTE_CTRL,
            GtsProtocolConstants.CHAR_UTE_CTRL_NOTIFY,
            GtsProtocolConstants.CCCD_UUID,
        )
        GtsSafetyFirewall.assertCccdWriteAllowed(
            GtsProtocolConstants.SERVICE_UTE_DATA,
            GtsProtocolConstants.CHAR_UTE_DATA_NOTIFY,
            GtsProtocolConstants.CCCD_UUID,
        )
    }

    @Test
    fun timeSyncEncodesTwoByteBigEndianYear() {
        val cmd = GtsTimeSync.buildCommand(
            year = 2026,
            month = 11,
            day = 22,
            hour = 14,
            minute = 35,
            second = 9,
        )
        assertArrayEquals(
            byteArrayOf(0xA3.toByte(), 0x07, 0xEA.toByte(), 11, 22, 14, 35, 9),
            cmd,
        )
    }

    @Test
    fun packetPlannerMatchesVerified241ByteChunkingAnd4KiBAckRules() {
        val dial = ByteArray(8200) { (it and 0xFF).toByte() }
        val plan = GtsPacketPlanner.build(dial, 244)
        assertEquals(241, plan.payloadChunkSize)
        assertEquals(35, plan.dataPackets.size)
        assertEquals(0x27.toByte(), plan.dataPackets[0][0])
        assertEquals(0x00.toByte(), plan.dataPackets[0][1])
        assertEquals(0x00.toByte(), plan.dataPackets[0][2])
        assertEquals(244, plan.dataPackets[0].size)
        assertArrayEquals(byteArrayOf(0x26, 0x03, 0x00), plan.finishPacket)

        // Trailing partial crossing 8192 boundary must NOT expect 26 03 04 ACK
        assertTrue(GtsPacketPlanner.expectsSectionReady(4097, 0, isTrailingPartial = false))
        assertFalse(GtsPacketPlanner.expectsSectionReady(8200, 1, isTrailingPartial = true))
    }
}
