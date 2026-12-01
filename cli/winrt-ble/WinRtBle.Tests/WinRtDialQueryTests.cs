using WinRtOnlineDial.Core;
using Xunit;

namespace WinRtBle.Tests;

public sealed class WinRtDialQueryTests
{
    [Fact]
    public void Decode_ConfigResponse_ExtractsDialMetadata()
    {
        byte[] response =
        [
            0x26, 0x01,                                     // command echo
            0x00, 0x00, 0x00, 0x00,                         // dialNumber (BE32)
            0x00, 0xF0,                                     // width  = 240
            0x01, 0x18,                                     // height = 280
            0x01,                                           // screenType
            0x00, 0x10, 0x00, 0x00,                         // maxDialDataSize = 0x00100000
            0x02,                                           // compatibleLevel
            0x02,                                           // watchFaceCount
            0x10, 0x00, 0x00                                // trailing payload
        ];

        var config = WinRtDialQueryDecoder.DecodeConfig(response);

        Assert.Equal(0, config.DialNumber);
        Assert.Equal(240, config.Width);
        Assert.Equal(280, config.Height);
        Assert.Equal(1, config.ScreenType);
        Assert.Equal(0x00100000, config.MaxDialDataSize);
        Assert.Equal(2, config.CompatibilityLevel);
        Assert.Equal(2, config.WatchFaceCount);
    }

    [Fact]
    public void Decode_ConfigResponse_RejectsTruncatedFrame()
    {
        Assert.Throws<FormatException>(
            () => WinRtDialQueryDecoder.DecodeConfig([0x26, 0x01, 0x00]));
    }

    [Fact]
    public void Decode_DialSlotResponse_ReadsBigEndianId()
    {
        byte[] response = [0x26, 0x05, 0x00, 0x00, 0x03, 0x11, 0x8D];

        var slot = WinRtDialQueryDecoder.DecodeDialSlot(response);

        Assert.Equal(0, slot.Slot);
        Assert.Equal(201101, slot.DialId);
        Assert.False(slot.IsEmpty);
    }

    [Fact]
    public void Decode_DialSlotResponse_TreatsAllOnesAsEmpty()
    {
        byte[] response = [0x26, 0x05, 0x00, 0xFF, 0xFF, 0xFF, 0xFF];

        var slot = WinRtDialQueryDecoder.DecodeDialSlot(response);

        Assert.Equal(0, slot.Slot);
        Assert.Null(slot.DialId);
        Assert.True(slot.IsEmpty);
    }

    [Fact]
    public void Decode_DialSlotResponse_RejectsTruncatedFrame()
    {
        Assert.Throws<FormatException>(
            () => WinRtDialQueryDecoder.DecodeDialSlot([0x26, 0x05, 0x00, 0x00]));
    }

    [Fact]
    public void Decode_FirmwareResponse_StripsPrefixAndNulls()
    {
        byte[] response = [0xA1, ..System.Text.Encoding.ASCII.GetBytes("RH303LDV002985\0\0\0")];

        var firmware = WinRtDialQueryDecoder.DecodeFirmware(response);

        Assert.Equal("RH303LDV002985", firmware);
    }

    [Fact]
    public void Decode_BatteryA2_LiveFourteenPercentIsReliable()
    {
        var battery = WinRtDialQueryDecoder.DecodeBatteryA2([0xA2, 0x0E]);

        Assert.Equal(14, battery.RawValue);
        Assert.Equal(14, battery.Percent);
        Assert.True(battery.IsReliable);
    }

    [Fact]
    public void Decode_BatteryA2_ClampsAbove100()
    {
        var battery = WinRtDialQueryDecoder.DecodeBatteryA2([0xA2, 0xFF]);

        Assert.Equal(0xFF, battery.RawValue);
        Assert.Equal(100, battery.Percent);
    }

    [Fact]
    public void Decode_BatteryA2_FullChargeIsNotTreatedAsAuthoritative()
    {
        // A2 returned 100 while the watch UI showed 14% in the same window, and
        // 0x2A19 also returns 100 unconditionally. A saturated A2 reading is
        // therefore indistinguishable from the known-bogus 0x2A19 value, so it
        // must not be reported as reliable.
        var battery = WinRtDialQueryDecoder.DecodeBatteryA2([0xA2, 100]);

        Assert.False(battery.IsReliable);
    }

    [Fact]
    public void Decode_BatteryA2_ReportsPercentageClampedTo100()
    {
        var battery = WinRtDialQueryDecoder.DecodeBatteryA2([0xA2, 0x50]);

        Assert.Equal(0x50, battery.RawValue);
        Assert.Equal(80, battery.Percent);
        Assert.True(battery.IsReliable);
    }

    [Fact]
    public void BuildQueryPlan_UsesOnlyProvenReadOnlyCommands()
    {
        var plan = WinRtDialQueryPlan.Build();

        Assert.Equal(
            [
                new byte[] { 0x26, 0x01 },
                new byte[] { 0x26, 0x05, 0x00 },
                new byte[] { 0xA1 },
                new byte[] { 0xA2 }
            ],
            plan.Select(step => step.Request));
        Assert.All(plan, step => Assert.Equal(
            WinRtDialChannelPolicy.ControlCharacteristicUuid,
            step.CharacteristicUuid));
        Assert.All(plan, step => Assert.Equal(
            WinRtDialWriteMode.ControlResponse,
            step.WriteMode));
        Assert.Equal(WinRtDialChannelPolicy.ControlNotifyUuid, plan[0].ExpectedNotifyUuid);
    }

    [Fact]
    public void BuildTimeSyncCommand_UsesBigEndianTwoByteYearMatchingApk()
    {
        var cmd = WinRtTimeSync.BuildCommand(new DateTime(2026, 11, 22, 2, 25, 30));

        Assert.Equal(
            new byte[] { 0xA3, 0x07, 0xEA, 11, 22, 2, 25, 30 },
            cmd);
    }
}
