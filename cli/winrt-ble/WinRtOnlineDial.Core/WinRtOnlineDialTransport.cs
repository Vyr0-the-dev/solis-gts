namespace WinRtOnlineDial.Core;

public sealed class WinRtOnlineDialException : Exception
{
    public WinRtOnlineDialException(string message)
        : base(message)
    {
    }

    public WinRtOnlineDialException(string message, Exception innerException)
        : base(message, innerException)
    {
    }
}

public interface IWinRtOnlineDialSession : IAsyncDisposable
{
    ValueTask WriteAsync(
        Guid characteristicUuid,
        ReadOnlyMemory<byte> payload,
        WinRtDialWriteMode mode,
        CancellationToken cancellationToken = default);

    ValueTask<ReadOnlyMemory<byte>> WaitForNotificationAsync(
        Guid notifyUuid,
        Func<ReadOnlyMemory<byte>, bool> predicate,
        TimeSpan timeout,
        CancellationToken cancellationToken = default);
}

public sealed class WinRtOnlineDialTransport
{
    private readonly IWinRtOnlineDialSession _session;

    public WinRtOnlineDialTransport(IWinRtOnlineDialSession session)
    {
        ArgumentNullException.ThrowIfNull(session);
        _session = session;
    }

    public ValueTask WriteControlAsync(
        ReadOnlyMemory<byte> payload,
        CancellationToken cancellationToken = default)
        => _session.WriteAsync(
            WinRtDialChannelPolicy.ControlCharacteristicUuid,
            payload,
            WinRtDialChannelPolicy.ControlMode,
            cancellationToken);

    public ValueTask WriteDataAsync(
        ReadOnlyMemory<byte> payload,
        CancellationToken cancellationToken = default)
        => _session.WriteAsync(
            WinRtDialChannelPolicy.DataCharacteristicUuid,
            payload,
            WinRtDialChannelPolicy.DataMode,
            cancellationToken);

    public ValueTask<ReadOnlyMemory<byte>> WaitForNotificationAsync(
        Guid notifyUuid,
        Func<ReadOnlyMemory<byte>, bool> predicate,
        TimeSpan timeout,
        CancellationToken cancellationToken = default)
        => _session.WaitForNotificationAsync(notifyUuid, predicate, timeout, cancellationToken);
}
