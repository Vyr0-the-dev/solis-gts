using System.Security.Cryptography;
using System.Text.Json;
using WinRtOnlineDial.Core;

namespace WinRtOnlineDial;

internal static class Program
{
    public static async Task<int> Main(string[] args)
    {
        try
        {
            if (args.Length > 0 && args[0] == "--benchmark")
                return await RunBenchmarkAsync(args);
            if (args.Length > 0 && args[0] == "--query")
                return await RunQueryAsync(args);
            if (args.Length > 0 && args[0] == "--battery-observe")
                return await RunBatteryObserveAsync(args);
            if (args.Length > 0 && args[0] == "--set-screen-timeout")
                return await RunSetScreenTimeoutAsync(args);
            return await RunProbeAsync(args);
        }
        catch (ArgumentException ex)
        {
            Console.Error.WriteLine($"Argument error: {ex.Message}");
            return 2;
        }
        catch (Exception ex)
        {
            Console.Error.WriteLine($"WinRT online-dial error: {ex.Message}");
            return 3;
        }
    }

    private static async Task<int> RunProbeAsync(string[] args)
    {
        var mac = ParseMac(args);
        await using var session = await WinRtOnlineDialSession.OpenAsync(mac, TimeSpan.FromSeconds(10));
        Console.WriteLine(JsonSerializer.Serialize(new
        {
            mac = mac.ToString("X12"),
            controlCharacteristic = "33F1",
            dataCharacteristic = "34F1",
            notifications = new[] { "33F2", "34F2" },
            connected = true,
            writesPerformed = 0
        }, new JsonSerializerOptions { WriteIndented = true }));
        return 0;
    }

    private static async Task<int> RunSetScreenTimeoutAsync(string[] args)
    {
        var mac = ParseValue(args, "--mac") is { } macText
            ? ParseMacValue(macText)
            : throw new ArgumentException("--mac is required for --set-screen-timeout.");
        var value = ParseOptionalInt(args, "--value", 5);
        if (value is < 1 or > 255)
            throw new ArgumentOutOfRangeException(nameof(args), "--value must be 1..255.");
        var confirmed = args.Contains("--confirm", StringComparer.Ordinal);

        // Sparse device-parameter write: only byte[5] (offScreenTime) is set;
        // every other byte stays 0xFF ("leave unchanged") per the APK SDK.
        var payload = new byte[19];
        payload[0] = 0xA9;
        payload[1] = 0x00;
        Array.Fill(payload, (byte)0xFF, 2, payload.Length - 2);
        payload[5] = (byte)value;
        payload[12] = 0x00;

        if (!confirmed)
        {
            Console.WriteLine(JsonSerializer.Serialize(new
            {
                dryRun = true,
                mac = mac.ToString("X12"),
                commandHex = Convert.ToHexString(payload),
                offScreenTime = value,
                writesPerformed = 0
            }, new JsonSerializerOptions { WriteIndented = true }));
            return 0;
        }

        await using var session = await WinRtOnlineDialSession
            .OpenAsync(mac, TimeSpan.FromSeconds(15))
            .ConfigureAwait(false);
        var transport = new WinRtOnlineDialTransport(session);

        // Bind first (33 02 01 68 75 19), matching the production handshake.
        await transport.WriteControlAsync(new byte[] { 0x33, 0x02, 0x01, 0x68, 0x75, 0x19 }).ConfigureAwait(false);
        await transport.WaitForNotificationAsync(
            WinRtDialChannelPolicy.ControlNotifyUuid,
            f => f.Length == 3 && f.Span[0] == 0x33 && f.Span[1] == 0x04 && f.Span[2] == 0x01,
            TimeSpan.FromSeconds(5)).ConfigureAwait(false);

        await transport.WriteControlAsync(payload).ConfigureAwait(false);
        var ack = await transport.WaitForNotificationAsync(
            WinRtDialChannelPolicy.ControlNotifyUuid,
            f => f.Length >= 1 && f.Span[0] == 0xA9,
            TimeSpan.FromSeconds(5)).ConfigureAwait(false);

        Console.WriteLine(JsonSerializer.Serialize(new
        {
            dryRun = false,
            mac = mac.ToString("X12"),
            commandHex = Convert.ToHexString(payload),
            offScreenTime = value,
            ackHex = Convert.ToHexString(ack.ToArray()),
            writesPerformed = 2
        }, new JsonSerializerOptions { WriteIndented = true }));
        return 0;
    }

    /// <summary>
    /// Reads the "source" field of a battery sample defensively. The samples come
    /// from a deserialized payload, so the property may be absent; a hard
    /// null-forgiving dereference would crash the observation run.
    /// </summary>
    private static string? SourceOf(object sample)
        => sample.GetType().GetProperty("source")?.GetValue(sample) as string;

    private static async Task<int> RunBatteryObserveAsync(string[] args)
    {
        var mac = ParseValue(args, "--mac") is { } macText
            ? ParseMacValue(macText)
            : throw new ArgumentException("--mac is required for --battery-observe.");
        var seconds = ParseOptionalInt(args, "--seconds", 300);
        if (seconds is < 5 or > 7200)
            throw new ArgumentOutOfRangeException(nameof(args), "--seconds must be 5..7200.");

        await using var session = await WinRtOnlineDialSession
            .OpenAsync(mac, TimeSpan.FromSeconds(15))
            .ConfigureAwait(false);
        var transport = new WinRtOnlineDialTransport(session);
        var samples = new List<object>();
        var started = DateTimeOffset.Now;
        var deadline = started.AddSeconds(seconds);

        // One A2 getter at the start for cross-channel comparison.
        byte? a2 = null;
        try
        {
            await transport.WriteControlAsync(new byte[] { 0xA2 }).ConfigureAwait(false);
            var frame = await transport.WaitForNotificationAsync(
                WinRtDialChannelPolicy.ControlNotifyUuid,
                f => f.Length >= 2 && f.Span[0] == 0xA2,
                TimeSpan.FromSeconds(5)).ConfigureAwait(false);
            a2 = frame.Span[1];
            samples.Add(new { at = 0, source = "A2", raw = (int)a2 });
        }
        catch (TimeoutException)
        {
            samples.Add(new { at = 0, source = "A2", raw = (int?)null, note = "timeout" });
        }

        // Passive E5 11 00 XX observation + optional A1 keep-alive.
        // A1 (firmware read) is a benign interaction that resets the watch idle
        // timer, so the screen stays on without changing persistent settings.
        var keepAlive = ParseOptionalInt(args, "--keep-alive-seconds", 0);
        if (keepAlive is < 0 or > 120)
            throw new ArgumentOutOfRangeException(nameof(args), "--keep-alive-seconds must be 0..120.");
        var nextKeepAlive = DateTimeOffset.Now.AddSeconds(keepAlive > 0 ? keepAlive / 2 : 1);

        while (DateTimeOffset.Now < deadline)
        {
            if (keepAlive > 0 && DateTimeOffset.Now >= nextKeepAlive)
            {
                try
                {
                    await transport.WriteControlAsync(new byte[] { 0xA1 }).ConfigureAwait(false);
                    await transport.WaitForNotificationAsync(
                        WinRtDialChannelPolicy.ControlNotifyUuid,
                        f => f.Length > 1 && f.Span[0] == 0xA1,
                        TimeSpan.FromSeconds(5)).ConfigureAwait(false);
                }
                catch (TimeoutException)
                {
                    // keep-alive is best effort; keep observing regardless
                }
                nextKeepAlive = DateTimeOffset.Now.AddSeconds(keepAlive);
            }

            try
            {
                var frame = await transport.WaitForNotificationAsync(
                    WinRtDialChannelPolicy.ControlNotifyUuid,
                    f => f.Length >= 3 && f.Span[0] == 0xE5 && f.Span[1] == 0x11,
                    TimeSpan.FromSeconds(5)).ConfigureAwait(false);
                samples.Add(new
                {
                    at = (int)(DateTimeOffset.Now - started).TotalSeconds,
                    source = "E511",
                    raw = Convert.ToHexString(frame.ToArray()),
                    percentCandidate = frame.Length >= 4 ? (int?)frame.Span[3] : null
                });
            }
            catch (TimeoutException)
            {
                // no frame in this window; keep observing
            }
        }

        Console.WriteLine(JsonSerializer.Serialize(new
        {
            mac = mac.ToString("X12"),
            observedSeconds = seconds,
            a2AtStart = a2,
            e511Count = samples.Count(s => SourceOf(s) == "E511"),
            samples,
            note = "E511 values are candidates, not confirmed percentages. A2 is not a percentage."
        }, new JsonSerializerOptions { WriteIndented = true }));
        return 0;
    }

    private static async Task<int> RunQueryAsync(string[] args)
    {
        var macText = ParseValue(args, "--mac")
            ?? throw new ArgumentException("--mac is required for --query.");
        var mac = ParseMacValue(macText);
        var confirmed = args.Contains("--confirm", StringComparer.Ordinal);
        var plan = WinRtDialQueryPlan.Build();

        if (!confirmed)
        {
            Console.WriteLine(JsonSerializer.Serialize(new
            {
                dryRun = true,
                mac = mac.ToString("X12"),
                queries = plan.Select(step => new
                {
                    step.Name,
                    requestHex = Convert.ToHexString(step.Request),
                    characteristic = step.CharacteristicUuid.ToString("D"),
                    notify = step.ExpectedNotifyUuid.ToString("D"),
                    writeMode = step.WriteMode.ToString()
                }),
                writesPerformed = 0
            }, new JsonSerializerOptions { WriteIndented = true }));
            return 0;
        }

        var result = await WinRtOnlineDialQueryRunner.RunAsync(
            mac,
            TimeSpan.FromSeconds(15));
        Console.WriteLine(JsonSerializer.Serialize(new
        {
            dryRun = false,
            mac = mac.ToString("X12"),
            config = result.Config is null ? null : new
            {
                result.Config.DialNumber,
                result.Config.Width,
                result.Config.Height,
                screenType = result.Config.ScreenType,
                maxDialDataSize = result.Config.MaxDialDataSize,
                compatibilityLevel = result.Config.CompatibilityLevel,
                watchFaceCount = result.Config.WatchFaceCount
            },
            dialSlot0 = result.DialSlot0 is null ? null : new
            {
                slot = result.DialSlot0.Slot,
                dialId = result.DialSlot0.DialId,
                isEmpty = result.DialSlot0.IsEmpty
            },
            firmware = result.Firmware,
            batteryA2 = result.BatteryA2 is null ? null : new
            {
                rawValue = result.BatteryA2.RawValue,
                percent = result.BatteryA2.Percent,
                isReliable = result.BatteryA2.IsReliable
            },
            passiveBatteryE511 = result.PassiveBatteryE511
        }, new JsonSerializerOptions { WriteIndented = true }));
        return 0;
    }

    private static async Task<int> RunBenchmarkAsync(string[] args)
    {
        var mac = ParseValue(args, "--mac") is { } macText
            ? ParseMacValue(macText)
            : throw new ArgumentException("--mac is required.");
        var fileText = ParseValue(args, "--file")
            ?? throw new ArgumentException("--file is required for --benchmark.");
        var filePath = Path.GetFullPath(fileText);
        if (!File.Exists(filePath))
            throw new FileNotFoundException("Benchmark file not found.", filePath);
        var depth = ParseOptionalInt(args, "--depth", 4);
        if (depth < 1 || depth > 16)
            throw new ArgumentOutOfRangeException(nameof(depth), "--depth must be 1..16.");
        var confirmed = args.Contains("--confirm", StringComparer.Ordinal);
        var data = await File.ReadAllBytesAsync(filePath);
        var digest = Convert.ToHexString(SHA256.HashData(data));
        var plan = WinRtOnlineDialPacketPlanner.Build(data, 244);

        if (!confirmed)
        {
            Console.WriteLine(JsonSerializer.Serialize(new
            {
                dryRun = true,
                mac = mac.ToString("X12"),
                file = filePath,
                size = data.Length,
                sha256 = digest,
                packetCount = plan.DataPackets.Count,
                chunkSize = plan.PayloadChunkSize,
                queueDepth = depth,
                writesPerformed = 0
            }, new JsonSerializerOptions { WriteIndented = true }));
            return 0;
        }

        var result = await WinRtOnlineDialBenchmarkRunner.RunAsync(
            mac,
            TimeSpan.FromSeconds(15),
            data,
            maxCommunicationLength: 244,
            queueDepth: depth,
            sendTrigger: true);
        Console.WriteLine(JsonSerializer.Serialize(new
        {
            dryRun = false,
            mac = mac.ToString("X12"),
            file = filePath,
            size = data.Length,
            sha256 = digest,
            packetCount = result.PacketCount,
            ackCount = result.AckCount,
            queueDepth = result.QueueDepth,
            handshakeSeconds = result.HandshakeSeconds,
            dataSeconds = result.DataSeconds,
            totalSeconds = result.TotalSeconds,
            throughputKiBPerSecond = result.ThroughputKiBPerSecond,
            triggerSent = result.TriggerSent,
            finishSent = result.FinishSent
        }, new JsonSerializerOptions { WriteIndented = true }));
        return 0;
    }

    private static string? ParseValue(IReadOnlyList<string> args, string name)
    {
        for (var index = 0; index < args.Count; index++)
        {
            if (args[index] == name)
            {
                if (index + 1 >= args.Count)
                    throw new ArgumentException($"{name} requires a value.");
                return args[index + 1];
            }
        }
        return null;
    }

    private static int ParseOptionalInt(IReadOnlyList<string> args, string name, int fallback)
    {
        var text = ParseValue(args, name);
        return text is null ? fallback : int.Parse(text);
    }

    private static ulong ParseMac(IReadOnlyList<string> args)
    {
        var value = ParseValue(args, "--mac") ?? throw new ArgumentException("--mac is required.");
        return ParseMacValue(value);
    }

    private static ulong ParseMacValue(string value)
    {
        var parts = value.Split(':', StringSplitOptions.RemoveEmptyEntries);
        if (parts.Length != 6)
            throw new ArgumentException("Invalid MAC address.");
        ulong result = 0;
        foreach (var part in parts)
        {
            if (!byte.TryParse(part, System.Globalization.NumberStyles.HexNumber, null, out var octet))
                throw new ArgumentException("Invalid MAC address.");
            result = (result << 8) | octet;
        }
        return result;
    }
}
