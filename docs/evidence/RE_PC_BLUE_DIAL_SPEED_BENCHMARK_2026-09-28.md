# PC Blue Dial Speed Benchmark — 2026-09-28

## Result

The first depth-4 benchmark attempts did not reach a valid data phase. The decisive correction was using the official WinRT transport modes:

- `33F1` control: `GattWriteOption.WriteWithResponse`
- `34F1` data: `GattWriteOption.WriteWithoutResponse`

The control-write response mode was the root cause of the earlier handshake failures.

## Production WinRT success

The standalone production uploader then completed an authorized run with the exact Blue Dial file:

- File: `7534_Blue_Dial.bin`
- Size: 1,017,742 bytes
- SHA-256: `566ADCD58545ADADD4E1021FEC103EAC2DBC1F4A30D9692F4D52C953C0E2A0AE`
- Packets: 4,223
- Queue depth: 4
- ACKs: 248
- Handshake: 1.927 s
- Data: 46.986 s
- Total: 49.430 s
- Throughput: 21.153 KiB/s
- Trigger: sent once
- Finish: sent once
- Retries: 0
- Post-run read-only WinRT reconnect: successful

This is approximately 2.03x faster than the official-app capture baseline of 100.221 s / 9.92 KiB/s.

## Earlier failed attempts

### Lenient v2

Control responses were treated as optional, so the watch never reached a confirmed handshake state. Seventeen packets were attempted, no ACK arrived, and no finish was sent. This was not a throughput measurement.

### Isolated bind matrix

`33 01` and `33 02 01 68 75 19` were sent without `26 02` or data. They produced no response in that session. The subsequent read-only WinRT probe still reached the watch. This isolated the problem to control-write mode, which the later WinRT harness corrected.

### Bleak direct-address attempt

Bleak could not discover `78:02:B7:E1:28:10` and failed before any write. Direct `BluetoothLEDevice.FromBluetoothAddressAsync` is the working Windows path.

## Safety

- The official sequence was used.
- The single `26 02` was part of the explicitly approved benchmark.
- Automatic retry: disabled.
- Post-run read-only WinRT reconnect: successful.
- No firmware/protected artifact was modified.
- The WPF upload button is still not wired to the production transport.
