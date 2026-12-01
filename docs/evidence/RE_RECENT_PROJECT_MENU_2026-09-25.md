# Recent Project Menu Evidence Report

**Date:** 2026-09-25

## Scope

This slice adds a small folder-project Recent menu to the active WPF editor. It reuses the already committed `RecentProjectService` and `RecentProjectHook`; it does not change BLE, firmware, watchface binaries, Rust, or the Tauri tree.

## Builder contract

`KadranStudio/Services/RecentProjectMenuItemBuilder.cs` is UI-independent:

- Accepts an optional `RecentProjectService`.
- Returns an immutable `RecentProjectMenuItem(Label, Path)` list.
- Loads through `RecentProjectService.Load()`, which normalizes paths, filters empty paths, deduplicates, sorts newest-first, and caps at ten.
- Uses the project name as the label and falls back to the path when the name is empty.
- A null/empty store yields an empty list.

`RecentProjectMenuItemBuilderTests` covers newest-first mapping, empty-path filtering, missing/empty stores, and the raw camelCase `ProjectMeta` JSON shape expected by `RecentProjectService`.

## WPF integration

`MainWindow.xaml` adds a `BtnGhost` `btnRecent` button immediately after the topbar Open button. Its `recentProjectMenu` context menu is populated by `btnRecent_Click` from the builder.

`MainWindow.xaml.cs`:

- Shares one Application Data `RecentProjectService` with `RecentProjectHook`.
- Clears and repopulates the context menu each time it opens.
- Adds a disabled empty-state item when there are no recent projects.
- Validates that a selected path is an existing folder.
- Opens it through the authoritative `ProjectService.Open` flow and records it through the existing recent hook.
- Does not record or list binary `.bin` preview projects.

## Verification

- Fresh full test run: **56 passed, 0 failed, 0 skipped**.
- Existing CS0067 `BleService.DeviceLost`/`RssiUpdated` warnings may be reported; they are unrelated to this slice.
- Firmware raw artifact verification remains: length `1748504`, SHA-256 `C6A360CD47C1492C30BD38783676A2B4BD41E56482624819E73DC2487912F13D`.
- No BLE writes, OTA, DFU, upload, reset, or protected-artifact changes occurred.

## Deferred work

- Full recent-menu keyboard/accessibility behavior beyond the small button/context menu.
- Recent items for binary preview projects.
- Any watch/live-device behavior.
