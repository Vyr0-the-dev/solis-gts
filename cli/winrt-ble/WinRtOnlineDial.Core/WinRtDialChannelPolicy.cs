namespace WinRtOnlineDial.Core;

public enum WinRtDialWriteMode
{
    ControlResponse,
    DataNoResponse
}

public static class WinRtDialChannelPolicy
{
    public static Guid ControlCharacteristicUuid { get; } =
        new("000033f1-0000-1000-8000-00805f9b34fb");

    public static Guid ControlNotifyUuid { get; } =
        new("000033f2-0000-1000-8000-00805f9b34fb");

    public static Guid DataCharacteristicUuid { get; } =
        new("000034f1-0000-1000-8000-00805f9b34fb");

    public static Guid DataNotifyUuid { get; } =
        new("000034f2-0000-1000-8000-00805f9b34fb");

    public static WinRtDialWriteMode ControlMode => WinRtDialWriteMode.ControlResponse;
    public static WinRtDialWriteMode DataMode => WinRtDialWriteMode.DataNoResponse;
}
