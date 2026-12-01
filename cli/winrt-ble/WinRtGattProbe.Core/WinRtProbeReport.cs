namespace WinRtGattProbe;

public sealed record WinRtCharacteristicReport(
    int Handle,
    Guid Uuid,
    string Properties,
    IReadOnlyList<Guid> DescriptorUuids);

public sealed record WinRtServiceReport(
    Guid Uuid,
    IReadOnlyList<WinRtCharacteristicReport> Characteristics);

public sealed record WinRtConnectionReport(
    bool Supported,
    string? RequestStatus,
    int? ConnectionInterval,
    int? ConnectionLatency,
    int? LinkTimeout,
    string? Phy);

public sealed record WinRtProbeReport(
    ulong Address,
    string? DeviceName,
    IReadOnlyList<WinRtServiceReport> Services,
    string? IdentityName,
    byte? BatteryLevel,
    WinRtConnectionReport? Connection,
    string? Error)
{
    public bool IsBatteryReliable => false;
}
