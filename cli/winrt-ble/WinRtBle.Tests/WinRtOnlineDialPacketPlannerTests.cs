using WinRtOnlineDial.Core;
using Xunit;

namespace WinRtBle.Tests;

public sealed class WinRtOnlineDialPacketPlannerTests
{
    [Fact]
    public void Build_BlueDialSize_ProducesExactSectionsAndFinalPartialPacket()
    {
        var dial = new byte[1_017_742];

        var plan = WinRtOnlineDialPacketPlanner.Build(dial, maxCommunicationLength: 244);

        Assert.Equal(241, plan.PayloadChunkSize);
        Assert.Equal(4_223, plan.DataPackets.Count);
        Assert.Equal(241, plan.DataPackets[0].Length - 3);
        Assert.Equal(240, plan.DataPackets[^1].Length - 3);
        Assert.Equal(0x27, plan.DataPackets[0].Span[0]);
        Assert.Equal(0, plan.DataPackets[0].Span[2]);
        Assert.Equal(4_222, plan.DataPackets[^1].Span[2] | (plan.DataPackets[^1].Span[1] << 8));
        Assert.Equal(new byte[] { 0x26, 0x03, 0x00 }, plan.FinishPacket.ToArray());
        Assert.DoesNotContain(plan.DataPackets, packet => packet.Length == 2 && packet.Span[0] == 0x26);
    }

    [Fact]
    public void Build_LowCommunicationLength_UsesApkFallback()
    {
        var plan = WinRtOnlineDialPacketPlanner.Build(new byte[100], maxCommunicationLength: 20);

        Assert.Equal(97, plan.PayloadChunkSize);
    }

    [Fact]
    public void ExpectsSectionReady_DoesNotWaitForTrailingPartial()
    {
        Assert.False(WinRtOnlineDialPacketPlanner.ExpectsSectionReady(4_097, 0, isTrailingPartial: true));
        Assert.True(WinRtOnlineDialPacketPlanner.ExpectsSectionReady(4_097, 0, isTrailingPartial: false));
        Assert.False(WinRtOnlineDialPacketPlanner.ExpectsSectionReady(4_000, 0, isTrailingPartial: false));
    }
}
