# Live Watch Preview — 2026-09-28

## Change

Preview mode now resolves `time`, `date`, and `day` from the current clock instead of always using the static `12:45`, `06/09`, and `TUE` samples. A one-second DispatcherTimer refreshes the canvas only while Preview is enabled. The resolver is cleared when returning to design mode, and project element `SampleText` is never mutated.

## Verification

- C# suite: 117 passed, 0 failed, 0 skipped.
- No watch/BLE interaction.
- Existing CS0067 `BleService` warnings remain.
