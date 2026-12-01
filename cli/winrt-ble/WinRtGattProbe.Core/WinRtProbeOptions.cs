namespace WinRtGattProbe;

public sealed record WinRtProbeOptions(
    ulong Address,
    TimeSpan Timeout,
    bool ReadIdentity,
    bool PreferThroughput = false)
{
    public static WinRtProbeOptions Parse(IReadOnlyList<string> args)
    {
        ArgumentNullException.ThrowIfNull(args);

        ulong? address = null;
        var timeout = TimeSpan.FromSeconds(10);
        var readIdentity = false;
        var preferThroughput = false;

        for (var index = 0; index < args.Count; index++)
        {
            switch (args[index])
            {
                case "--mac":
                    if (++index >= args.Count)
                        throw new ArgumentException("--mac requires a value.");
                    address = ParseAddress(args[index]);
                    break;
                case "--timeout-seconds":
                    if (++index >= args.Count)
                        throw new ArgumentException("--timeout-seconds requires a value.");
                    if (!int.TryParse(args[index], out var seconds) || seconds <= 0)
                        throw new ArgumentOutOfRangeException(nameof(args), "--timeout-seconds must be a positive integer.");
                    timeout = TimeSpan.FromSeconds(seconds);
                    break;
                case "--read-identity":
                    readIdentity = true;
                    break;
                case "--prefer-throughput":
                    preferThroughput = true;
                    break;
                default:
                    throw new ArgumentException($"Unknown argument: {args[index]}");
            }
        }

        if (address is null)
            throw new ArgumentException("--mac is required.");

        return new WinRtProbeOptions(address.Value, timeout, readIdentity, preferThroughput);
    }

    public static ulong ParseAddress(string value)
    {
        if (string.IsNullOrWhiteSpace(value))
            throw new ArgumentException("MAC address cannot be empty.", nameof(value));

        var parts = value.Split(':', StringSplitOptions.RemoveEmptyEntries);
        if (parts.Length != 6)
            throw new ArgumentException($"Invalid MAC address: {value}", nameof(value));

        ulong result = 0;
        foreach (var part in parts)
        {
            if (!byte.TryParse(part, System.Globalization.NumberStyles.HexNumber, null, out var octet))
                throw new ArgumentException($"Invalid MAC address: {value}", nameof(value));
            result = (result << 8) | octet;
        }

        return result;
    }
}
