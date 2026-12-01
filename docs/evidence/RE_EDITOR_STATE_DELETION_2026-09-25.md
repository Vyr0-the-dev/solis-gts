# Editor State and Deletion — 2026-09-25

## Scope

This slice centralizes watchface element deletion in the active WPF editor. It does not change XAML, BLE, firmware, or the Rust compiler.

## Behavior

- `ProjectService.RemoveElement(string)` remains the authoritative editable-project mutation: it removes by ID, marks the project dirty, and raises `ProjectChanged`.
- `KadranStudio/Services/ElementDeletion.cs` coordinates both project modes:
  - editable projects delegate to `ProjectService.RemoveElement`;
  - legacy binary previews fall back to direct removal from the supplied project;
  - unknown IDs return `false` without mutation.
- `MainWindow.OnProjectChanged` refreshes the canvas/layers/assets but no longer resets undo history for every incremental mutation. Explicit new/open/legacy binary load paths still reset history.
- `MainWindow.RefreshAfterElementDeletion` clears selection/properties, refreshes legacy binary previews, and records the post-mutation history snapshot.
- `MainWindow.TryDeleteSelectedElement` centralizes confirmation, coordinator invocation, refresh, and status. Both `Window_KeyDown` and `DeleteElement_Click` call it.
- Direct `project.Elements.Remove(element)` duplication was removed from the two handlers.

## Tests

The actual test files are:

- `kadran-studio-x/KadranStudio.Tests/Services/ProjectServiceMutationTests.cs`
- `kadran-studio-x/KadranStudio.Tests/Services/ElementDeletionTests.cs`

They cover authoritative service removal, dirty/event behavior, unknown IDs, legacy fallback, and history undo restoring a removed element.

The full C# suite passes:

```text
Passed: 44
Failed: 0
Skipped: 0
```

The existing four CS0067 `BleService.DeviceLost`/`RssiUpdated` warnings remain.

## Files in this slice

- `kadran-studio-x/KadranStudio/MainWindow.xaml.cs`
- `kadran-studio-x/KadranStudio/Services/ElementDeletion.cs`
- `kadran-studio-x/KadranStudio.Tests/Services/ProjectServiceMutationTests.cs`
- `kadran-studio-x/KadranStudio.Tests/Services/ElementDeletionTests.cs`
- `docs/superpowers/plans/2026-09-25-editor-state-deletion.md`
- `docs/RE_EDITOR_STATE_DELETION_2026-09-25.md`

`ProjectService.cs` itself was not modified.

## Safety and limitations

A validated line-based refactor was used after an overly broad regex replacement was detected and fully restored from its pre-change backup. The final handler refactor was checked for preserved intervening methods and a v4 backup remains at:

```text
C:\Users\feaz\AppData\Local\Temp\opencode\MainWindow-before-deletion-refactor-20260925-v4.xaml.cs
```

No BLE, watch upload, OTA, DFU, firmware parse, or protected artifact write occurred. Live device behavior and undo/redo UI integration beyond the tested coordinator remain future validation work.
