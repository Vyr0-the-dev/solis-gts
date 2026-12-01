using WinRtGattProbe;
using Xunit;

namespace WinRtBle.Tests;

public sealed class WinRtProbeOptionsTests
{
    [Fact]
    public void Parse_ExactMac_ParsesAddress()
    {
        var options = WinRtProbeOptions.Parse(new[]
        {
            "--mac", "78:02:B7:E1:28:10",
            "--timeout-seconds", "5"
        });

        Assert.Equal(0x7802B7E12810UL, options.Address);
        Assert.Equal(TimeSpan.FromSeconds(5), options.Timeout);
        Assert.False(options.ReadIdentity);
    }

    [Fact]
    public void Parse_DefaultTimeout_IsBounded()
    {
        var options = WinRtProbeOptions.Parse(new[] { "--mac", "78:02:B7:E1:28:10" });

        Assert.Equal(TimeSpan.FromSeconds(10), options.Timeout);
    }

    [Fact]
    public void Parse_ReadIdentity_EnablesOnlySafeReads()
    {
        var options = WinRtProbeOptions.Parse(new[]
        {
            "--mac", "78:02:B7:E1:28:10",
            "--read-identity"
        });

        Assert.True(options.ReadIdentity);
    }

    [Fact]
    public void Parse_PreferThroughput_EnablesConnectionParameterProbe()
    {
        var options = WinRtProbeOptions.Parse(new[]
        {
            "--mac", "78:02:B7:E1:28:10",
            "--prefer-throughput"
        });

        Assert.True(options.PreferThroughput);
    }

    [Fact]
    public void Parse_MissingMac_IsRejected()
    {
        var exception = Assert.Throws<ArgumentException>(
            () => WinRtProbeOptions.Parse(Array.Empty<string>()));

        Assert.Contains("--mac", exception.Message, StringComparison.Ordinal);
    }

    [Fact]
    public void Parse_InvalidMac_IsRejected()
    {
        var exception = Assert.Throws<ArgumentException>(
            () => WinRtProbeOptions.Parse(new[] { "--mac", "not-a-mac" }));

        Assert.Contains("Invalid MAC", exception.Message, StringComparison.Ordinal);
    }

    [Fact]
    public void Parse_NonPositiveTimeout_IsRejected()
    {
        var exception = Assert.Throws<ArgumentOutOfRangeException>(
            () => WinRtProbeOptions.Parse(new[]
            {
                "--mac", "78:02:B7:E1:28:10",
                "--timeout-seconds", "0"
            }));

        Assert.Contains("positive", exception.Message, StringComparison.OrdinalIgnoreCase);
    }
}
