using System.Runtime.InteropServices.WindowsRuntime;
using System.Threading.Channels;
using Windows.Devices.Bluetooth;
using Windows.Devices.Bluetooth.GenericAttributeProfile;
using Windows.Foundation;
using Windows.Security.Cryptography;
using Windows.Storage.Streams;
using WinRtOnlineDial.Core;

namespace WinRtOnlineDial;

public sealed class WinRtOnlineDialSession : IWinRtOnlineDialSession
{
    private readonly BluetoothLEDevice _device;
    private readonly GattCharacteristic _controlCharacteristic;
    private readonly GattCharacteristic _dataCharacteristic;
    private readonly GattCharacteristic _controlNotifyCharacteristic;
    private readonly GattCharacteristic _dataNotifyCharacteristic;
    private readonly Channel<NotificationFrame> _notifications = Channel.CreateUnbounded<NotificationFrame>(
        new UnboundedChannelOptions { SingleReader = true, SingleWriter = false });

    private WinRtOnlineDialSession(
        BluetoothLEDevice device,
        GattCharacteristic controlCharacteristic,
        GattCharacteristic dataCharacteristic,
        GattCharacteristic controlNotifyCharacteristic,
        GattCharacteristic dataNotifyCharacteristic)
    {
        _device = device;
        _controlCharacteristic = controlCharacteristic;
        _dataCharacteristic = dataCharacteristic;
        _controlNotifyCharacteristic = controlNotifyCharacteristic;
        _dataNotifyCharacteristic = dataNotifyCharacteristic;
        _controlNotifyCharacteristic.ValueChanged += OnControlNotification;
        _dataNotifyCharacteristic.ValueChanged += OnDataNotification;
    }

    public static async Task<WinRtOnlineDialSession> OpenAsync(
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
        if (device is null)
            throw new WinRtOnlineDialException($"BluetoothLEDevice returned null for 0x{address:X12}.");

        try
        {
            var servicesResult = await device
                .GetGattServicesAsync(BluetoothCacheMode.Uncached)
                .AsTask()
                .ConfigureAwait(false);
            if (servicesResult.Status != GattCommunicationStatus.Success)
                throw new WinRtOnlineDialException($"GATT discovery failed: {servicesResult.Status}.");

            var characteristics = new List<GattCharacteristic>();
            foreach (var service in servicesResult.Services)
            {
                var result = await service
                    .GetCharacteristicsAsync(BluetoothCacheMode.Uncached)
                    .AsTask()
                    .ConfigureAwait(false);
                if (result.Status != GattCommunicationStatus.Success)
                    throw new WinRtOnlineDialException($"GATT characteristic discovery failed: {result.Status}.");
                characteristics.AddRange(result.Characteristics);
            }

            var control = FindRequired(characteristics, WinRtDialChannelPolicy.ControlCharacteristicUuid, "33F1 control");
            var data = FindRequired(characteristics, WinRtDialChannelPolicy.DataCharacteristicUuid, "34F1 data");
            var controlNotify = FindRequired(characteristics, WinRtDialChannelPolicy.ControlNotifyUuid, "33F2 notify");
            var dataNotify = FindRequired(characteristics, WinRtDialChannelPolicy.DataNotifyUuid, "34F2 notify");

            await EnableNotificationsAsync(controlNotify).ConfigureAwait(false);
            await EnableNotificationsAsync(dataNotify).ConfigureAwait(false);
            return new WinRtOnlineDialSession(device, control, data, controlNotify, dataNotify);
        }
        catch
        {
            device.Dispose();
            throw;
        }
    }

    public async ValueTask WriteAsync(
        Guid characteristicUuid,
        ReadOnlyMemory<byte> payload,
        WinRtDialWriteMode mode,
        CancellationToken cancellationToken = default)
    {
        var characteristic = characteristicUuid == WinRtDialChannelPolicy.ControlCharacteristicUuid
            ? _controlCharacteristic
            : characteristicUuid == WinRtDialChannelPolicy.DataCharacteristicUuid
                ? _dataCharacteristic
                : throw new WinRtOnlineDialException($"Unsupported write characteristic: {characteristicUuid}.");
        var option = mode switch
        {
            WinRtDialWriteMode.ControlResponse => GattWriteOption.WriteWithResponse,
            WinRtDialWriteMode.DataNoResponse => GattWriteOption.WriteWithoutResponse,
            _ => throw new WinRtOnlineDialException($"Unsupported write mode: {mode}.")
        };

        var buffer = CryptographicBuffer.CreateFromByteArray(payload.ToArray());
        var result = await characteristic
            .WriteValueWithResultAsync(buffer, option)
            .AsTask(cancellationToken)
            .ConfigureAwait(false);
        if (result.Status != GattCommunicationStatus.Success)
            throw new WinRtOnlineDialException($"GATT write failed: {result.Status}, protocol={result.ProtocolError}.");
    }

    public async ValueTask<ReadOnlyMemory<byte>> WaitForNotificationAsync(
        Guid notifyUuid,
        Func<ReadOnlyMemory<byte>, bool> predicate,
        TimeSpan timeout,
        CancellationToken cancellationToken = default)
    {
        using var timeoutSource = CancellationTokenSource.CreateLinkedTokenSource(cancellationToken);
        timeoutSource.CancelAfter(timeout);
        try
        {
            while (true)
            {
                var frame = await _notifications.Reader.ReadAsync(timeoutSource.Token).ConfigureAwait(false);
                if (frame.Uuid == notifyUuid && predicate(frame.Data))
                    return frame.Data;
            }
        }
        catch (OperationCanceledException) when (!cancellationToken.IsCancellationRequested)
        {
            throw new TimeoutException($"Timed out waiting for notification on {notifyUuid}.");
        }
    }

    public ValueTask DisposeAsync()
    {
        _controlNotifyCharacteristic.ValueChanged -= OnControlNotification;
        _dataNotifyCharacteristic.ValueChanged -= OnDataNotification;
        _notifications.Writer.TryComplete();
        _device.Dispose();
        return ValueTask.CompletedTask;
    }

    private static GattCharacteristic FindRequired(
        IEnumerable<GattCharacteristic> characteristics,
        Guid uuid,
        string name)
        => characteristics.FirstOrDefault(characteristic => characteristic.Uuid == uuid)
            ?? throw new WinRtOnlineDialException($"Required characteristic {name} ({uuid}) was not found.");

    private static async Task EnableNotificationsAsync(GattCharacteristic characteristic)
    {
        var method = characteristic.GetType().GetMethod(
            "WriteClientCharacteristicConfigurationDescriptorAsync");
        if (method is null || method.GetParameters().Length == 0)
            throw new WinRtOnlineDialException("GATT CCCD notification API is unavailable.");

        var parameterType = method.GetParameters()[0].ParameterType;
        var notifyValue = Enum.ToObject(parameterType, 1);
        var operation = method.Invoke(characteristic, new[] { notifyValue })
            as IAsyncOperation<GattCommunicationStatus>;
        if (operation is null)
            throw new WinRtOnlineDialException("GATT CCCD notification operation could not be created.");
        var status = await operation.AsTask().ConfigureAwait(false);
        if (status != GattCommunicationStatus.Success)
            throw new WinRtOnlineDialException($"CCCD notification enable failed: {status}.");
    }

    private void OnControlNotification(GattCharacteristic sender, GattValueChangedEventArgs args)
        => _ = EnqueueNotificationAsync(WinRtDialChannelPolicy.ControlNotifyUuid, args);

    private void OnDataNotification(GattCharacteristic sender, GattValueChangedEventArgs args)
        => _ = EnqueueNotificationAsync(WinRtDialChannelPolicy.DataNotifyUuid, args);

    private async Task EnqueueNotificationAsync(Guid uuid, GattValueChangedEventArgs args)
    {
        try
        {
            CryptographicBuffer.CopyToByteArray(args.CharacteristicValue, out var bytes);
            _notifications.Writer.TryWrite(new NotificationFrame(uuid, bytes));
        }
        catch
        {
            // Notification decoding is best-effort; status/write errors are surfaced by callers.
        }
    }

    private sealed record NotificationFrame(Guid Uuid, ReadOnlyMemory<byte> Data);
}
