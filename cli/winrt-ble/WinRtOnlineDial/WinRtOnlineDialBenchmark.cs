using System.Diagnostics;
using WinRtOnlineDial.Core;

namespace WinRtOnlineDial;

public sealed record WinRtOnlineDialBenchmarkResult(
    int PacketCount,
    int AckCount,
    int QueueDepth,
    double HandshakeSeconds,
    double DataSeconds,
    double TotalSeconds,
    double ThroughputKiBPerSecond,
    bool TriggerSent,
    bool FinishSent);

public static class WinRtOnlineDialBenchmarkRunner
{
    public static async Task<WinRtOnlineDialBenchmarkResult> RunAsync(
        ulong mac,
        TimeSpan timeout,
        ReadOnlyMemory<byte> dialData,
        int maxCommunicationLength,
        int queueDepth,
        bool sendTrigger,
        CancellationToken cancellationToken = default)
    {
        ArgumentOutOfRangeException.ThrowIfLessThan(queueDepth, 1);
        var plan = WinRtOnlineDialPacketPlanner.Build(dialData, maxCommunicationLength);
        await using var session = await WinRtOnlineDialSession
            .OpenAsync(mac, timeout, cancellationToken)
            .ConfigureAwait(false);
        var transport = new WinRtOnlineDialTransport(session);
        var total = Stopwatch.StartNew();
        var handshake = Stopwatch.StartNew();

        await transport.WriteControlAsync(new byte[] { 0x33, 0x02, 0x01, 0x68, 0x75, 0x19 }, cancellationToken);
        await transport.WaitForNotificationAsync(
            WinRtDialChannelPolicy.ControlNotifyUuid,
            frame => frame.Length == 3 && frame.Span[0] == 0x33 && frame.Span[1] == 0x04 && frame.Span[2] == 0x01,
            TimeSpan.FromSeconds(5),
            cancellationToken);

        var now = DateTime.Now;
        await transport.WriteControlAsync(WinRtTimeSync.BuildCommand(now), cancellationToken);
        await transport.WaitForNotificationAsync(
            WinRtDialChannelPolicy.ControlNotifyUuid,
            frame => frame.Length == 8 && frame.Span[0] == 0xA3,
            TimeSpan.FromSeconds(5),
            cancellationToken);

        await transport.WriteControlAsync(new byte[] { 0x26, 0x01 }, cancellationToken);
        await transport.WaitForNotificationAsync(
            WinRtDialChannelPolicy.ControlNotifyUuid,
            frame => frame.Length >= 20 && frame.Span[0] == 0x26 && frame.Span[1] == 0x01,
            TimeSpan.FromSeconds(5),
            cancellationToken);

        for (var index = 0; index < 14; index++)
        {
            await transport.WriteControlAsync(new byte[] { 0xD1, 0x0C, 0x02 }, cancellationToken);
            await transport.WaitForNotificationAsync(
                WinRtDialChannelPolicy.ControlNotifyUuid,
                frame => frame.Length == 3 && frame.Span[0] == 0xD1 && frame.Span[1] == 0x0C && frame.Span[2] == 0x00,
                TimeSpan.FromSeconds(5),
                cancellationToken);
        }

        var triggerSent = false;
        if (sendTrigger)
        {
            await transport.WriteControlAsync(new byte[] { 0x26, 0x02 }, cancellationToken);
            triggerSent = true;
            try
            {
                await transport.WaitForNotificationAsync(
                    WinRtDialChannelPolicy.ControlNotifyUuid,
                    frame => frame.Length == 2 && frame.Span[0] == 0x26 && frame.Span[1] == 0x02,
                    TimeSpan.FromSeconds(2),
                    cancellationToken);
            }
            catch (TimeoutException)
            {
                // The official capture does not require a trigger echo before data.
            }
        }
        handshake.Stop();

        var dataWatch = Stopwatch.StartNew();
        var pending = new Queue<Task>();
        var cumulative = 0L;
        var previousBoundary = 0;
        var ackCount = 0;
        var finishSent = false;
        for (var section = 0; section < plan.DataPackets.Count; section++)
        {
            var packet = plan.DataPackets[section];
            while (pending.Count >= queueDepth)
                await pending.Dequeue();
            pending.Enqueue(transport.WriteDataAsync(packet, cancellationToken).AsTask());
            cumulative += packet.Length - 3;
            var isTrailingPartial = section == plan.DataPackets.Count - 1
                && packet.Length - 3 < plan.PayloadChunkSize;
            var boundary = (int)(cumulative / WinRtOnlineDialPacketPlanner.SectionBoundaryBytes);
            if (WinRtOnlineDialPacketPlanner.ExpectsSectionReady((int)cumulative, previousBoundary, isTrailingPartial))
            {
                while (pending.Count > 0)
                    await pending.Dequeue();
                await transport.WaitForNotificationAsync(
                    WinRtDialChannelPolicy.ControlNotifyUuid,
                    frame => frame.Length == 3 && frame.Span[0] == 0x26 && frame.Span[1] == 0x03 && frame.Span[2] == 0x04,
                    TimeSpan.FromSeconds(10),
                    cancellationToken);
                ackCount++;
            }
            previousBoundary = boundary;
        }
        while (pending.Count > 0)
            await pending.Dequeue();
        dataWatch.Stop();

        await Task.Delay(TimeSpan.FromMilliseconds(500), cancellationToken);
        await transport.WriteDataAsync(plan.FinishPacket, cancellationToken);
        finishSent = true;
        total.Stop();
        return new WinRtOnlineDialBenchmarkResult(
            plan.DataPackets.Count,
            ackCount,
            queueDepth,
            handshake.Elapsed.TotalSeconds,
            dataWatch.Elapsed.TotalSeconds,
            total.Elapsed.TotalSeconds,
            dataWatch.Elapsed.TotalSeconds > 0 ? dialData.Length / dataWatch.Elapsed.TotalSeconds / 1024 : 0,
            triggerSent,
            finishSent);
    }
}
