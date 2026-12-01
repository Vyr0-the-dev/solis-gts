namespace WinRtOnlineDial.Core;

/// <summary>
/// Builds the UTE/Yucheng 0xA3 time-synchronization packet matching
/// <c>WriteCommandToBLE.syncBLETime()</c> (big-endian 2-byte year followed by
/// month, day, hour, minute, second).
/// </summary>
public static class WinRtTimeSync
{
    public static byte[] BuildCommand(DateTime timestamp)
    {
        if (timestamp.Year is < 2000 or > 2099)
            throw new ArgumentOutOfRangeException(nameof(timestamp), "Year must be between 2000 and 2099.");

        return
        [
            0xA3,
            (byte)((timestamp.Year >> 8) & 0xFF),
            (byte)(timestamp.Year & 0xFF),
            (byte)timestamp.Month,
            (byte)timestamp.Day,
            (byte)timestamp.Hour,
            (byte)timestamp.Minute,
            (byte)timestamp.Second
        ];
    }
}
