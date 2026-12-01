# Recent Project Hooks — 2026-09-25

## Scope

This slice wires the already committed `RecentProjectService` into successful folder-project create/open/save flows in the active WPF app. It does not add a recent-project menu, change XAML, or interact with BLE/firmware.

## Changes

- Added `RecentProjectHook`, a best-effort adapter that clones `ProjectMeta`, ignores null/empty paths, and swallows storage errors.
- `MainWindow` owns a hook initialized with an Application Data path under `KadranStudio/recent-projects.json`.
- `RecordRecentProject()` delegates to the hook after successful:
  - new project save,
  - folder-project open,
  - manual save,
  - autosave,
  - window-closing save.
- Binary `.bin` preview paths are intentionally not recorded as recent projects.
- Added hook tests covering metadata cloning, null/empty path handling, and storage-failure best effort.

## Verification

The full C# test suite passes after integration:

```text
Passed: 53
Failed: 0
Skipped: 0
```

The existing four CS0067 `BleService.DeviceLost`/`BleService.RssiUpdated` warnings remain. The clean verification and protected-firmware hash check are required before the separate local commit.

## Deferred

- Recent-project UI/menu.
- ProjectService integration changes.
- Any BLE/firmware work.
