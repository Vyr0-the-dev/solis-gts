# Live Watch Preview Plan — 2026-09-28

## Goal

Make the existing Preview toggle show live time/date/day values without mutating the saved project or requiring BLE.

## Implementation

- `WatchfacePreviewData.GetLiveSample` formats a supplied clock value.
- `WatchfaceCanvas` accepts a preview-only sample resolver.
- MainWindow starts/stops a one-second DispatcherTimer only while preview mode is active.
- Project elements and `SampleText` remain unchanged.

## Verification

- C# suite: 117 passed, 0 failed, 0 skipped.
- No watch/BLE action.
