using WinRtOnlineDial.Core;

namespace WinRtOnlineDial;

public sealed record WinRtDialQueryResults(
    WinRtDialConfigResponse? Config,
    WinRtDialSlotInfo? DialSlot0,
    string? Firmware,
    WinRtBatteryReading? BatteryA2,
    IReadOnlyList<string> PassiveBatteryE511);

public static class WinRtOnlineDialQueryRunner
{
    public static async Task<WinRtDialQueryResults> RunAsync(
        ulong mac,
        TimeSpan timeout,
        CancellationToken cancellationToken = default)
    {
        await using var session = await WinRtOnlineDialSession
            .OpenAsync(mac, timeout, cancellationToken)
            .ConfigureAwait(false);
        var transport = new WinRtOnlineDialTransport(session);

        static Func<ReadOnlyMemory<byte>, bool> Prefix(params byte[] prefix)
            => frame => frame.Length >= prefix.Length
                && frame.Span[..prefix.Length].SequenceEqual(prefix);

        async Task<ReadOnlyMemory<byte>> QueryAsync(
            byte[] request,
            Func<ReadOnlyMemory<byte>, bool> predicate)
        {
            await transport.WriteControlAsync(request, cancellationToken).ConfigureAwait(false);
            return await transport.WaitForNotificationAsync(
                WinRtDialChannelPolicy.ControlNotifyUuid,
                predicate,
                TimeSpan.FromSeconds(5),
                cancellationToken).ConfigureAwait(false);
        }

        var config = WinRtDialQueryDecoder.DecodeConfig(
            (await QueryAsync(new byte[] { 0x26, 0x01 }, Prefix(0x26, 0x01)).ConfigureAwait(false)).Span);

        var dialSlot0 = WinRtDialQueryDecoder.DecodeDialSlot(
            (await QueryAsync(new byte[] { 0x26, 0x05, 0x00 }, Prefix(0x26, 0x05)).ConfigureAwait(false)).Span);

        var firmware = WinRtDialQueryDecoder.DecodeFirmware(
            (await QueryAsync(new byte[] { 0xA1 }, Prefix(0xA1)).ConfigureAwait(false)).Span);

        var battery = WinRtDialQueryDecoder.DecodeBatteryA2(
            (await QueryAsync(new byte[] { 0xA2 }, Prefix(0xA2)).ConfigureAwait(false)).Span);

        return new WinRtDialQueryResults(config, dialSlot0, firmware, battery, Array.Empty<string>());
    }
}
