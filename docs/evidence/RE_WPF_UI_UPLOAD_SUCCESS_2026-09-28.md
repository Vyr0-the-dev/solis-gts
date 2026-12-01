# WPF Real WinRT UI Upload — 2026-09-28

## Result

The user completed a real upload through the top-bar **Deploy** button. This was the WPF production WinRT process path, not the mock DeviceScreen path.

Uploaded file (as shown in the UI result):

- `watchfaces/qcy_store/WA22GTSA_35572/bin/7495_Colorful_Kite.bin`
- 779,586 bytes
- 3,235 packets
- depth 4
- 190 `26 03 04` ACKs
- trigger sent once
- finish sent once
- no retry

Metrics:

- handshake: 1.746 s
- data: 35.150 s
- total: 37.400 s
- throughput: 21.659 KiB/s

## Safety correction

The screenshot initially showed a fake `Watchface applied successfully` result with 65,536 bytes and 12.5 KB/s from `DeviceScreen`. That was the old mock path and did not reach the watch.

The mock path was then disabled:

- `BleService.UploadWatchfaceAsync` now throws `NotSupportedException`.
- The DeviceScreen mock button is disabled and labeled accordingly.
- The top-bar Deploy button is always enabled and uses the verified WinRT process runner.

## Post-upload verification

A read-only WinRT probe reconnected successfully after the UI upload:

- device: `QCY Watch GTS-2810`
- GATT services/characteristics enumerated
- battery reported 100, explicitly marked unreliable
- no additional writes were sent

## Build/test

- C# suite: 115/115
- WinRT build: 0 errors / 0 warnings
- firmware hash unchanged
