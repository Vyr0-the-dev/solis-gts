# WinRT Handshake Test — 2026-09-28

## Result

A temporary WinRT harness (outside the repository) connected directly to `78:02:B7:E1:28:10` and validated the control path before any production transport code was added.

- Direct `BluetoothLEDevice.FromBluetoothAddressAsync` connection: success
- GATT service/characteristic discovery: success
- CCCD notification setup on `33F2` and `34F2`: success
- Control characteristic `33F1` writes with `GattWriteOption.WriteWithResponse`: success
- Bind `33 02 01 68 75 19` → `33 04 01`: success
- Time sync echo: success
- `26 01` capability response: success
- 14× `d1 0c 02` → `d1 0c 00`: success

The test stopped before `26 02`. No data packet, finish command, OTA trigger, or factory-reset command was sent.

## Design conclusion

The correct Windows transport split is now confirmed:

- `33F1` control: Write Request / response-bearing
- `34F1` data: Write Without Response
- `33F2`/`34F2`: notifications

This validates the seam for a future production `WinRtOnlineDialTransport`; it does not yet claim a throughput result.
