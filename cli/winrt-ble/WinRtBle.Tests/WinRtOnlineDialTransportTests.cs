using WinRtOnlineDial.Core;
using Xunit;

namespace WinRtBle.Tests;

public sealed class WinRtOnlineDialTransportTests
{
    [Fact]
    public async Task WriteControl_Uses33F1ResponseBearingMode()
    {
        var session = new FakeSession();
        var transport = new WinRtOnlineDialTransport(session);

        await transport.WriteControlAsync(new byte[] { 0x33, 0x02 });

        var write = Assert.Single(session.Writes);
        Assert.Equal(WinRtDialChannelPolicy.ControlCharacteristicUuid, write.CharacteristicUuid);
        Assert.Equal(WinRtDialWriteMode.ControlResponse, write.Mode);
        Assert.Equal(new byte[] { 0x33, 0x02 }, write.Payload.ToArray());
    }

    [Fact]
    public async Task WriteData_Uses34F1NoResponseMode()
    {
        var session = new FakeSession();
        var transport = new WinRtOnlineDialTransport(session);

        await transport.WriteDataAsync(new byte[] { 0x27, 0x00, 0x00, 0x01 });

        var write = Assert.Single(session.Writes);
        Assert.Equal(WinRtDialChannelPolicy.DataCharacteristicUuid, write.CharacteristicUuid);
        Assert.Equal(WinRtDialWriteMode.DataNoResponse, write.Mode);
    }

    [Fact]
    public async Task Transport_DoesNotGenerateHandshakeTrigger()
    {
        var session = new FakeSession();
        var transport = new WinRtOnlineDialTransport(session);

        await transport.WriteControlAsync(new byte[] { 0x33, 0x02 });
        await transport.WriteDataAsync(new byte[] { 0x27, 0x00, 0x00, 0x01 });

        Assert.DoesNotContain(session.Writes, write => write.Payload[0] == 0x26);
    }

    [Fact]
    public async Task WaitForNotification_PreservesChannelAndRawFrame()
    {
        var session = new FakeSession
        {
            Notification = new byte[] { 0x26, 0x03, 0x04 }
        };
        var transport = new WinRtOnlineDialTransport(session);

        var response = await transport.WaitForNotificationAsync(
            WinRtDialChannelPolicy.ControlNotifyUuid,
            frame => frame.Length == 3,
            TimeSpan.FromSeconds(1));

        Assert.Equal(WinRtDialChannelPolicy.ControlNotifyUuid, session.WaitedNotifyUuid);
        Assert.Equal(new byte[] { 0x26, 0x03, 0x04 }, response.ToArray());
    }

    [Fact]
    public async Task WriteFailure_IsSurfaced()
    {
        var session = new FakeSession
        {
            WriteException = new IOException("radio unavailable")
        };
        var transport = new WinRtOnlineDialTransport(session);

        await Assert.ThrowsAsync<IOException>(
            async () => await transport.WriteDataAsync(new byte[] { 0x27 }));
    }

    private sealed class FakeSession : IWinRtOnlineDialSession
    {
        public List<WriteCall> Writes { get; } = [];
        public Guid? WaitedNotifyUuid { get; private set; }
        public byte[] Notification { get; init; } = [];
        public Exception? WriteException { get; init; }

        public ValueTask WriteAsync(
            Guid characteristicUuid,
            ReadOnlyMemory<byte> payload,
            WinRtDialWriteMode mode,
            CancellationToken cancellationToken = default)
        {
            if (WriteException is not null)
                return ValueTask.FromException(WriteException);
            Writes.Add(new WriteCall(characteristicUuid, payload.ToArray(), mode));
            return ValueTask.CompletedTask;
        }

        public ValueTask<ReadOnlyMemory<byte>> WaitForNotificationAsync(
            Guid notifyUuid,
            Func<ReadOnlyMemory<byte>, bool> predicate,
            TimeSpan timeout,
            CancellationToken cancellationToken = default)
        {
            WaitedNotifyUuid = notifyUuid;
            return ValueTask.FromResult<ReadOnlyMemory<byte>>(Notification);
        }

        public ValueTask DisposeAsync() => ValueTask.CompletedTask;
    }

    private sealed record WriteCall(
        Guid CharacteristicUuid,
        byte[] Payload,
        WinRtDialWriteMode Mode);
}
