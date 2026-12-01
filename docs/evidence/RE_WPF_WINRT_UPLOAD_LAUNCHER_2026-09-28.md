# WPF WinRT Upload Launcher Contract — 2026-09-28

## Added

`KadranStudio/Services/WinRtOnlineDialCommandBuilder.cs` builds the standalone WinRT uploader command:

```text
--benchmark --mac <MAC> --file <path> --depth <1..16>
```

`--confirm` is added only when the request explicitly sets `Confirm = true`. The default is therefore dry-run.

## Safety

This slice does not launch a process, does not change `DeviceScreen`, and does not send BLE. It only makes the future WPF handoff explicit and testable.

## Verification

- New command-builder tests cover dry-run default, explicit confirmation, depth validation, and missing file path.
- Full C# suite: 112 passed, 0 failed, 0 skipped.
- No watch interaction.

The next slice may wire the builder to a real process runner and then to the WPF button, but live upload still requires a separate explicit approval.
