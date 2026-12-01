# Editor State and Deletion Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make element deletion authoritative, event-aware, and undo-safe for both editable WPF projects and legacy binary previews.

**Architecture:** `ProjectService.RemoveElement` remains the authoritative editable-project mutation. A small `ElementDeletion` coordinator chooses the service path or legacy-list fallback. `MainWindow.OnProjectChanged` refreshes UI without resetting undo history; explicit new/open/legacy-load flows still reset history. One shared MainWindow helper handles confirmation, selection/property clearing, UI refresh, status, and post-mutation history.

**Tech Stack:** C#/.NET 8 WPF, existing xUnit project, existing `ProjectHistory` JSON snapshots, no new dependency.

---

## Scope and safety

- Tests first; no production implementation before a failing test.
- No XAML, BLE, watch, OTA, DFU, firmware, or protected-artifact changes.
- Do not modify `ProjectService`; its existing authoritative methods/events are the contract.
- Preserve explicit `ResetHistory` calls for new/open/legacy binary load boundaries.
- Do not use broad regex replacement for MainWindow methods; use exact signatures/line-bounded edits with backups.
- Keep the v4 MainWindow backup until tests and clean verification pass.

## Actual file scope (six files)

- Modify: `kadran-studio-x/KadranStudio/MainWindow.xaml.cs`
- Create: `kadran-studio-x/KadranStudio/Services/ElementDeletion.cs`
- Create: `kadran-studio-x/KadranStudio.Tests/Services/ProjectServiceMutationTests.cs`
- Create: `kadran-studio-x/KadranStudio.Tests/Services/ElementDeletionTests.cs`
- Modify: `docs/superpowers/plans/2026-09-25-editor-state-deletion.md`
- Create after verification: `docs/RE_EDITOR_STATE_DELETION_2026-09-25.md`

`ProjectService.cs` is not in the change set.

## Task 1: Write failing mutation/history tests

**Files:**
- Create: `kadran-studio-x/KadranStudio.Tests/Services/ProjectServiceMutationTests.cs`
- Create: `kadran-studio-x/KadranStudio.Tests/Services/ElementDeletionTests.cs`

- [x] Test `ProjectService.RemoveElement` as the authoritative mutation: element removed, `IsDirty` true, and `ProjectChanged` raised.
- [x] Test unknown-ID removal is a no-op: element remains and no mutation event is raised.
- [x] Seed `ProjectHistory`, remove through `ProjectService`, record the post-mutation snapshot, and assert `Undo()` restores the removed element.
- [x] Test `ElementDeletion.Delete(ProjectService, legacyProject, id)` returns true for editable and legacy removal, false for unknown IDs.
- [x] Test editable deletion raises `ProjectChanged`; legacy fallback does not require a service project.
- [x] Run the tests before production code and confirm failure is caused by missing `ElementDeletion`/coordinator behavior.

## Task 2: Implement the deletion coordinator

**Files:**
- Create: `kadran-studio-x/KadranStudio/Services/ElementDeletion.cs`

- [x] Implement `Delete(ProjectService service, WatchfaceProject? legacyProject, string elementId)` returning `bool`.
- [x] If `service.Project` is non-null, call `service.RemoveElement(elementId)` and return whether the element was found.
- [x] Otherwise remove from `legacyProject.Elements` by ID and return whether an element was found.
- [x] Do not add UI, history, message-box, or file-system logic to the coordinator.
- [x] Keep unknown IDs as deterministic no-ops.

## Task 3: Correct MainWindow history and deletion call sites

**Files:**
- Modify: `kadran-studio-x/KadranStudio/MainWindow.xaml.cs`

- [x] Remove only the unconditional `ResetHistory(project)` from `OnProjectChanged`; retain its canvas/layer/asset refresh and the explicit resets in new/open/`LoadBinToCanvas` flows.
- [x] Keep one `RefreshAfterElementDeletion(project)` helper for selection/property clearing, legacy canvas/layer/asset refresh, and post-mutation `RecordHistory()`.
- [x] Keep one `TryDeleteSelectedElement()` helper for selection/project checks, confirmation, `ElementDeletion.Delete`, refresh, and status.
- [x] Route both `Window_KeyDown` and `DeleteElement_Click` through `TryDeleteSelectedElement()`; no direct `project.Elements.Remove(element)` remains in either handler.
- [x] Ensure `Window_KeyDown` marks the key handled only when deletion succeeds; the click handler does not require key handling.
- [x] Do not change XAML, export, BLE, firmware, or unrelated handlers.

## Task 4: Verify and document

**Files:**
- Create: `docs/RE_EDITOR_STATE_DELETION_2026-09-25.md`

- [x] Document the authoritative service/coordinator split, legacy fallback, history-reset boundary, and restored/refactored MainWindow backup.
- [x] Run `dotnet clean` and the full C# test project; require zero failures and record existing warnings.
- [x] Verify `firmware/firmware_downloaded.bin` remains length `1748504` with SHA-256 `C6A360CD47C1492C30BD38783676A2B4BD41E56482624819E73DC2487912F13D`.
- [x] Inspect `git status`/diff and commit only the six approved files as a separate local feature commit; do not stage unrelated untracked files.

## Verification commands

From `kadran-studio-x/KadranStudio`:

```powershell
& 'C:\Program Files\dotnet\dotnet.exe' clean '..\KadranStudio.Tests\KadranStudio.Tests.csproj' --nologo
& 'C:\Program Files\dotnet\dotnet.exe' test '..\KadranStudio.Tests\KadranStudio.Tests.csproj' --nologo
```

Expected: zero failures. Existing CS0067 `BleService` warnings may remain and must be reported separately.
