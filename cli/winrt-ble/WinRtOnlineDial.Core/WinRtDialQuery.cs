using System.Buffers.Binary;
using System.Text;

namespace WinRtOnlineDial.Core;

public sealed record WinRtDialConfigResponse(
    int DialNumber,
    int Width,
    int Height,
    int ScreenType,
    int MaxDialDataSize,
    int CompatibilityLevel,
    int WatchFaceCount);

public sealed record WinRtBatteryReading(
    byte RawValue,
    int? Percent,
    bool IsReliable)
{
    // Confirmed by the user on 2026-09-29: the watch displayed 14% and A2 returned 14.
    public const bool AlwaysUnreliable = false;
}

public sealed record WinRtDialSlotInfo(
    int Slot,
    int? DialId)
{
    public bool IsEmpty => DialId is null;
}

public sealed record WinRtDialQueryStep(
    string Name,
    byte[] Request,
    Guid CharacteristicUuid,
    Guid ExpectedNotifyUuid,
    WinRtDialWriteMode WriteMode);

public static class WinRtDialQueryPlan
{
    public static IReadOnlyList<WinRtDialQueryStep> Build()
        =>
        [
            new WinRtDialQueryStep(
                "config",
                [0x26, 0x01],
                WinRtDialChannelPolicy.ControlCharacteristicUuid,
                WinRtDialChannelPolicy.ControlNotifyUuid,
                WinRtDialWriteMode.ControlResponse),
            new WinRtDialQueryStep(
                "dial-slot-0",
                [0x26, 0x05, 0x00],
                WinRtDialChannelPolicy.ControlCharacteristicUuid,
                WinRtDialChannelPolicy.ControlNotifyUuid,
                WinRtDialWriteMode.ControlResponse),
            new WinRtDialQueryStep(
                "firmware",
                [0xA1],
                WinRtDialChannelPolicy.ControlCharacteristicUuid,
                WinRtDialChannelPolicy.ControlNotifyUuid,
                WinRtDialWriteMode.ControlResponse),
            new WinRtDialQueryStep(
                "battery-a2",
                [0xA2],
                WinRtDialChannelPolicy.ControlCharacteristicUuid,
                WinRtDialChannelPolicy.ControlNotifyUuid,
                WinRtDialWriteMode.ControlResponse)
        ];
}

public static class WinRtDialQueryDecoder
{
    public static WinRtDialConfigResponse DecodeConfig(ReadOnlySpan<byte> data)
    {
        if (data.Length < 20)
            throw new FormatException($"Dial config response must be at least 20 bytes; got {data.Length}.");
        if (data[0] != 0x26 || data[1] != 0x01)
            throw new FormatException($"Unexpected dial config prefix: {data[0]:X2} {data[1]:X2}.");

        return new WinRtDialConfigResponse(
            DialNumber: (data[2] << 24) | (data[3] << 16) | (data[4] << 8) | data[5],
            Width: (data[6] << 8) | data[7],
            Height: (data[8] << 8) | data[9],
            ScreenType: data[10],
            MaxDialDataSize: (data[11] << 24) | (data[12] << 16) | (data[13] << 8) | data[14],
            CompatibilityLevel: data[15],
            WatchFaceCount: data.Length > 16 ? Math.Max(data[16], (byte)1) : (byte)1);
    }

    public static WinRtDialSlotInfo DecodeDialSlot(ReadOnlySpan<byte> data)
    {
        // 26 05 <slot> <id_BE32>; id == FFFFFFFF means the slot holds no online dial.
        if (data.Length < 7)
            throw new FormatException($"Dial slot response must be at least 7 bytes; got {data.Length}.");
        if (data[0] != 0x26 || data[1] != 0x05)
            throw new FormatException($"Unexpected dial slot prefix: {data[0]:X2} {data[1]:X2}.");
        var slot = data[2];
        var rawId = (data[3] << 24) | (data[4] << 16) | (data[5] << 8) | data[6];
        return new WinRtDialSlotInfo(slot, rawId == unchecked((int)0xFFFFFFFF) ? null : rawId);
    }

    public static string DecodeFirmware(ReadOnlySpan<byte> data)
    {
        if (data.Length < 2 || data[0] != 0xA1)
            throw new FormatException($"Unexpected firmware response prefix: {(data.Length > 0 ? data[0] : 0):X2}.");
        return Encoding.ASCII.GetString(data[1..]).TrimEnd('\0', ' ');
    }

    public static WinRtBatteryReading DecodeBatteryA2(ReadOnlySpan<byte> data)
    {
        if (data.Length < 2 || data[0] != 0xA2)
            throw new FormatException($"Unexpected battery response prefix: {(data.Length > 0 ? data[0] : 0):X2}.");
        // APK DataProcessing.getBleBattery: `Math.min(bArr[1] & 0xFF, 100)`.
        // Live-verified 2026-09-29: watch UI showed 14%, A2 returned 14.
        var raw = data[1];
        var percent = Math.Min(raw, (byte)100);

        // A saturated reading is not evidence of a full battery. A2 returned
        // 100 while the watch UI showed 14%, and 0x2A19 returns 100
        // unconditionally — so a 100 from A2 is indistinguishable from the
        // known-bogus value and must not gate any decision.
        var isReliable = percent < 100;
        return new WinRtBatteryReading(raw, percent, isReliable);
    }
}
