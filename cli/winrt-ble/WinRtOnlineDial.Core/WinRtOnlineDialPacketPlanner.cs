namespace WinRtOnlineDial.Core;

public sealed record WinRtOnlineDialPacketPlan(
    int PayloadChunkSize,
    IReadOnlyList<ReadOnlyMemory<byte>> DataPackets,
    ReadOnlyMemory<byte> FinishPacket);

public static class WinRtOnlineDialPacketPlanner
{
    public const int SectionBoundaryBytes = 4096;

    public static WinRtOnlineDialPacketPlan Build(
        ReadOnlyMemory<byte> dialData,
        int maxCommunicationLength)
    {
        ArgumentOutOfRangeException.ThrowIfNegative(maxCommunicationLength);
        var communicationLength = maxCommunicationLength < 40 ? 100 : maxCommunicationLength;
        var chunkSize = communicationLength - 3;
        if (chunkSize < 1)
            chunkSize = 240;

        var packets = new List<ReadOnlyMemory<byte>>();
        var offset = 0;
        var section = 0;
        while (offset < dialData.Length)
        {
            var length = Math.Min(chunkSize, dialData.Length - offset);
            var packet = new byte[3 + length];
            packet[0] = 0x27;
            packet[1] = (byte)(section >> 8);
            packet[2] = (byte)section;
            dialData.Span.Slice(offset, length).CopyTo(packet.AsSpan(3));
            packets.Add(packet);
            offset += length;
            section++;
        }

        return new WinRtOnlineDialPacketPlan(
            chunkSize,
            packets,
            new byte[] { 0x26, 0x03, 0x00 });
    }

    public static bool ExpectsSectionReady(
        int cumulativePayloadBytes,
        int previousBoundary,
        bool isTrailingPartial)
    {
        if (isTrailingPartial)
            return false;
        return cumulativePayloadBytes / SectionBoundaryBytes > previousBoundary;
    }
}
