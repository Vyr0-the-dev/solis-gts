using System.Text.Json;
using WinRtGattProbe;

try
{
    var options = WinRtProbeOptions.Parse(args);
    using var session = await WinRtGattSession.OpenAsync(options.Address, options.Timeout);
    var services = await session.ReadServicesAsync();
    string? identityName = null;
    byte? battery = null;
    if (options.ReadIdentity)
    {
        var identity = await session.ReadIdentityAsync();
        identityName = identity.Name;
        battery = identity.Battery;
    }

    var connection = options.PreferThroughput
        ? session.RequestThroughputOptimized()
        : null;
    var report = new WinRtProbeReport(
        options.Address,
        session.DeviceName,
        services,
        identityName,
        battery,
        connection,
        Error: null);
    Console.WriteLine(JsonSerializer.Serialize(report, new JsonSerializerOptions
    {
        WriteIndented = true,
        PropertyNamingPolicy = JsonNamingPolicy.CamelCase
    }));
    return 0;
}
catch (ArgumentException ex)
{
    Console.Error.WriteLine($"Argument error: {ex.Message}");
    return 2;
}
catch (Exception ex)
{
    Console.Error.WriteLine($"Probe error: {ex.Message}");
    return 3;
}
