# Recent Project Menu Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a small WPF Recent-project menu backed by the already committed `RecentProjectService`, while keeping menu preparation UI-independent and excluding binary preview projects.

**Architecture:** `RecentProjectMenuItemBuilder` is a UI-independent adapter that loads `ProjectMeta` records, filters empty paths, and maps them to `RecentProjectMenuItem(Label, Path)`. `MainWindow` owns one Application Data `RecentProjectService`, populates a `ContextMenu` from the builder, and opens folder projects through the authoritative `ProjectService.Open` flow. No BLE, firmware, watchface binary, or Rust code is touched.

**Tech Stack:** C#/.NET 8 WPF, existing `RecentProjectService`, `System.Text.Json`, xUnit; no new NuGet dependency.

---

## Scope and safety

- Tests first; no production implementation before a failing test.
- The builder and its tests must not construct WPF controls.
- The menu only lists folder projects with non-empty normalized paths.
- Binary `.bin` preview flows are not recorded or listed.
- Opening a recent item uses `ProjectService.Open`, then the existing recent hook.
- No XAML redesign; add one small `BtnGhost` Recent button and a context menu after the topbar Open button.
- No BLE, watch interaction, upload, OTA, DFU, or firmware writes.

## File map (six files)

- Modify: `kadran-studio-x/KadranStudio/MainWindow.xaml` — add `btnRecent` and `recentProjectMenu` after the topbar `btnOpen` button.
- Modify: `kadran-studio-x/KadranStudio/MainWindow.xaml.cs` — initialize/read the shared store, populate the menu, and open selected folder projects.
- Create: `kadran-studio-x/KadranStudio/Services/RecentProjectMenuItemBuilder.cs` — UI-independent `RecentProjectMenuItem` record and `Build(RecentProjectService)` adapter.
- Create: `kadran-studio-x/KadranStudio.Tests/Services/RecentProjectMenuItemBuilderTests.cs` — builder contract tests using temporary raw-array JSON with camelCase properties.
- Create after verification: `docs/RE_RECENT_PROJECT_MENU_2026-09-25.md` — evidence and limitations.
- This plan file is also included in the feature commit.

## Task 1: Write failing builder tests

**Files:**
- Create: `kadran-studio-x/KadranStudio.Tests/Services/RecentProjectMenuItemBuilderTests.cs`

- [x] Add a temporary JSON file containing a raw camelCase `ProjectMeta` array with a valid newest item and an empty-path item, matching `RecentProjectService.Load` and `Normalize` exactly.
- [x] Test newest-first `Label`/`Path` mapping and empty-path filtering.
- [x] Test a missing store returns an empty list.
- [x] Test that the builder does not require WPF types or construct controls.
- [x] Run the tests before the production builder and confirm the intended missing-type failure.

## Task 2: Implement the UI-independent builder

**Files:**
- Create: `kadran-studio-x/KadranStudio/Services/RecentProjectMenuItemBuilder.cs`

- [x] Define an immutable `RecentProjectMenuItem(Label, Path)` record.
- [x] Implement `Build(RecentProjectService? store)`; return empty for a null store, otherwise call `store.Load()`.
- [x] Filter null/empty/whitespace paths and use the project name as `Label`, falling back to the path when the name is empty.
- [x] Preserve the service’s newest-first ordering and avoid any WPF dependency.
- [x] Run the builder tests and confirm they pass.

## Task 3: Add the WPF menu and open flow

**Files:**
- Modify: `kadran-studio-x/KadranStudio/MainWindow.xaml`
- Modify: `kadran-studio-x/KadranStudio/MainWindow.xaml.cs`

- [x] Add a `BtnGhost` `btnRecent` button immediately after the topbar `btnOpen` button, with an empty `recentProjectMenu` context menu.
- [x] Keep the existing `RecentProjectService` Application Data store and `RecentProjectHook` sharing the same path.
- [x] Implement `btnRecent_Click` to clear and populate `recentProjectMenu` from `RecentProjectMenuItemBuilder.Build(_recentProjectStore)`, add a disabled empty-state item when needed, and open the context menu.
- [x] Implement selected-item handling to validate a folder, call `_projectService.Open(path)`, record it through `RecordRecentProject()`, and report missing/error status through `txtStatusMessage`.
- [x] Do not record or list binary `.bin` preview paths; do not modify BLE or firmware code.

## Task 4: Verify and document

**Files:**
- Create: `docs/RE_RECENT_PROJECT_MENU_2026-09-25.md`

- [x] Document the builder contract, topbar XAML insertion, folder-only open behavior, and binary-preview exclusion.
- [x] Run `dotnet clean` and the full test project; require zero failures and record existing warnings.
- [x] Verify `firmware/firmware_downloaded.bin` remains length `1748504` with SHA-256 `C6A360CD47C1492C30BD38783676A2B4BD41E56482624819E73DC2487912F13D`.
- [x] Inspect the diff and stage exactly the six approved files (XAML, code-behind, builder, builder tests, plan, report); do not stage unrelated untracked files.
- [x] Commit the menu slice as a separate local feature commit.

## Verification commands

From `kadran-studio-x/KadranStudio`:

```powershell
& 'C:\Program Files\dotnet\dotnet.exe' clean '..\KadranStudio.Tests\KadranStudio.Tests.csproj' --nologo
& 'C:\Program Files\dotnet\dotnet.exe' test '..\KadranStudio.Tests\KadranStudio.Tests.csproj' --nologo
```

Expected: zero failures. Existing CS0067 `BleService` warnings may remain and must be reported separately.
