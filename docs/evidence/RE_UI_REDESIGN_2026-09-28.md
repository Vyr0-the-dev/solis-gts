# WPF UI Redesign — 2026-09-28

## Scope

- Replaced the zinc-only palette with a dark blue/slate surface system and teal accent.
- Added consistent component styles for ghost/outline/primary buttons, toggles, checkboxes, cards, section labels, and mono labels.
- Moved the theme merge to `App.xaml` so all controls resolve shared resources.
- Redesigned the top bar: consistent spacing, teal Deploy CTA, styled Grid/Snap/Preview controls, cleaner separators.
- Removed the fake Studio Lane card stack from the left panel.
- Rewrote `DeviceScreen` as a real WinRT deploy status card; the mock scan/random-byte path is no longer rendered.
- Status bar now reports `WinRT deploy ready` instead of `No device`.

## Verification

- WPF/platform build: 0 errors (only the existing CS0067 BleService warnings).
- C# suite: 115 passed, 0 failed, 0 skipped.
- Live UI screenshot captured after restart; no watch/BLE command was sent.

## Files

- `KadranStudio/Themes/ModernDark.xaml`
- `KadranStudio/App.xaml`
- `KadranStudio/MainWindow.xaml`
- `KadranStudio/DeviceScreen.xaml`
- `KadranStudio/DeviceScreen.xaml.cs`
