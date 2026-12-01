using System.Runtime.InteropServices.WindowsRuntime;
using Windows.Devices.Bluetooth;
using Windows.Devices.Bluetooth.GenericAttributeProfile;
using WinRtGattProbe;

namespace WinRtGattProbe;

public sealed class WinRtGattSession : IDisposable
{
    private static readonly Guid BatteryServiceUuid = new("0000180f-0000-1000-8000-00805f9b34fb");
    private static readonly Guid BatteryLevelUuid = new("00002a19-0000-1000-8000-00805f9b34fb");
    private static readonly Guid GenericAttributeServiceUuid = new("00001800-0000-1000-8000-00805f9b34fb");
    private static readonly Guid DeviceNameUuid = new("00002a00-0000-1000-8000-00805f9b34fb");
    private static readonly Guid AppearanceUuid = new("00002a01-0000-1000-8000-00805f9b34fb");

    private readonly BluetoothLEDevice _device;
    private IDisposable? _throughputRequest;

    private WinRtGattSession(BluetoothLEDevice device)
    {
        _device = device;
    }

    public string? DeviceName => _device.Name;

    public static async Task<WinRtGattSession> OpenAsync(
        ulong address,
        TimeSpan timeout,
        CancellationToken cancellationToken = default)
    {
        using var timeoutSource = CancellationTokenSource.CreateLinkedTokenSource(cancellationToken);
        timeoutSource.CancelAfter(timeout);
        var device = await BluetoothLEDevice
            .FromBluetoothAddressAsync(address)
            .AsTask(timeoutSource.Token)
            .ConfigureAwait(false);
        return device is null
            ? throw new InvalidOperationException($"BluetoothLEDevice.FromBluetoothAddressAsync returned null for 0x{address:X12}.")
            : new WinRtGattSession(device);
    }

    public async Task<IReadOnlyList<WinRtServiceReport>> ReadServicesAsync()
    {
        var servicesResult = await _device
            .GetGattServicesAsync(BluetoothCacheMode.Uncached)
            .AsTask()
            .ConfigureAwait(false);
        if (servicesResult.Status != GattCommunicationStatus.Success)
            throw new InvalidOperationException($"GATT service discovery failed: {servicesResult.Status}.");

        var services = new List<WinRtServiceReport>();
        foreach (var service in servicesResult.Services)
        {
            var characteristicsResult = await service
                .GetCharacteristicsAsync(BluetoothCacheMode.Uncached)
                .AsTask()
                .ConfigureAwait(false);
            if (characteristicsResult.Status != GattCommunicationStatus.Success)
                throw new InvalidOperationException($"GATT characteristic discovery failed for {service.Uuid}: {characteristicsResult.Status}.");

            var characteristics = new List<WinRtCharacteristicReport>();
            foreach (var characteristic in characteristicsResult.Characteristics)
            {
                var descriptorsResult = await characteristic
                    .GetDescriptorsAsync(BluetoothCacheMode.Uncached)
                    .AsTask()
                    .ConfigureAwait(false);
                var descriptorUuids = descriptorsResult.Status == GattCommunicationStatus.Success
                    ? descriptorsResult.Descriptors.Select(descriptor => descriptor.Uuid).ToArray()
                    : Array.Empty<Guid>();
                characteristics.Add(new WinRtCharacteristicReport(
                    characteristic.AttributeHandle,
                    characteristic.Uuid,
                    characteristic.CharacteristicProperties.ToString(),
                    descriptorUuids));
            }

            services.Add(new WinRtServiceReport(service.Uuid, characteristics));
        }

        return services;
    }

    public async Task<byte[]?> ReadValueAsync(Guid serviceUuid, Guid characteristicUuid)
    {
        var servicesResult = await _device
            .GetGattServicesAsync(BluetoothCacheMode.Uncached)
            .AsTask()
            .ConfigureAwait(false);
        if (servicesResult.Status != GattCommunicationStatus.Success)
            throw new InvalidOperationException($"GATT service discovery failed: {servicesResult.Status}.");

        var service = servicesResult.Services.FirstOrDefault(candidate => candidate.Uuid == serviceUuid);
        if (service is null)
            return null;

        var characteristicsResult = await service
            .GetCharacteristicsAsync(BluetoothCacheMode.Uncached)
            .AsTask()
            .ConfigureAwait(false);
        var characteristic = characteristicsResult.Characteristics
            .FirstOrDefault(candidate => candidate.Uuid == characteristicUuid);
        if (characteristic is null)
            return null;

        var readResult = await characteristic
            .ReadValueAsync(BluetoothCacheMode.Uncached)
            .AsTask()
            .ConfigureAwait(false);
        return readResult.Status == GattCommunicationStatus.Success
            ? readResult.Value?.ToArray()
            : null;
    }

    public async Task<(string? Name, byte? Battery)> ReadIdentityAsync()
    {
        var nameBytes = await ReadValueAsync(GenericAttributeServiceUuid, DeviceNameUuid).ConfigureAwait(false);
        var batteryBytes = await ReadValueAsync(BatteryServiceUuid, BatteryLevelUuid).ConfigureAwait(false);
        var name = nameBytes is null ? null : System.Text.Encoding.UTF8.GetString(nameBytes).TrimEnd('\0');
        if (string.IsNullOrWhiteSpace(name))
            name = DeviceName;
        var battery = batteryBytes is { Length: > 0 } ? batteryBytes[0] : (byte?)null;
        return (name, battery);
    }

    public WinRtConnectionReport RequestThroughputOptimized()
    {
        try
        {
            var deviceType = typeof(BluetoothLEDevice);
            var requestMethod = deviceType.GetMethod(
                "RequestPreferredConnectionParameters",
                System.Reflection.BindingFlags.Instance | System.Reflection.BindingFlags.Public);
            var parameterType = deviceType.Assembly.GetType(
                "Windows.Devices.Bluetooth.BluetoothLEPreferredConnectionParameters");
            var preset = parameterType?.GetProperty(
                "ThroughputOptimized",
                System.Reflection.BindingFlags.Static | System.Reflection.BindingFlags.Public)
                ?.GetValue(null);
            if (requestMethod is null || preset is null)
                return new WinRtConnectionReport(false, "unsupported", null, null, null, null);

            _throughputRequest?.Dispose();
            var request = requestMethod.Invoke(_device, new[] { preset });
            _throughputRequest = request as IDisposable;
            var status = request?.GetType().GetProperty("Status")?.GetValue(request)?.ToString();
            var parameters = deviceType.GetMethod(
                "GetConnectionParameters",
                System.Reflection.BindingFlags.Instance | System.Reflection.BindingFlags.Public)
                ?.Invoke(_device, null);
            var phy = deviceType.GetMethod(
                "GetConnectionPhy",
                System.Reflection.BindingFlags.Instance | System.Reflection.BindingFlags.Public)
                ?.Invoke(_device, null);

            int? ReadInt(string propertyName)
                => parameters?.GetType().GetProperty(propertyName)?.GetValue(parameters) is { } value
                    ? Convert.ToInt32(value)
                    : null;

            return new WinRtConnectionReport(
                true,
                status,
                ReadInt("ConnectionInterval"),
                ReadInt("ConnectionLatency"),
                ReadInt("LinkTimeout"),
                phy?.ToString());
        }
        catch (Exception ex)
        {
            return new WinRtConnectionReport(false, ex.Message, null, null, null, null);
        }
    }

    public void Dispose()
    {
        _throughputRequest?.Dispose();
        _throughputRequest = null;
        _device.Dispose();
    }
}
