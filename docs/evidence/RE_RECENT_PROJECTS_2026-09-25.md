# Recent Projects Evidence — 2026-09-25

## Scope

Added a UI-independent recent-project persistence service. No MainWindow menu wiring, BLE, firmware, watchface, or XAML changes are included.

## Implementation

- `kadran-studio-x/KadranStudio/Services/RecentProjectService.cs`
- `kadran-studio-x/KadranStudio.Tests/Services/RecentProjectServiceTests.cs`

The service accepts an injectable JSON storage path and persists `ProjectMeta` records with:

- normalized full-path keys and case-insensitive deduplication;
- newest-first ordering by `Modified`;
- a maximum of ten entries;
- safe empty results for missing or malformed files;
- removal and clear operations;
- atomic temporary-file replacement (`<path>.tmp` then move);
- parent-directory creation for injected storage paths.

`ProjectService` and MainWindow were not modified. The recent-project UI remains deferred.

## Verification

The initial red test confirmed the missing service. After implementation, the full test project passed:

```text
Passed: 50
Failed: 0
Skipped: 0
```

The existing CS0067 `BleService.DeviceLost`/`RssiUpdated` warnings remain unrelated. The test host copies `facelab_core.dll` as required by the existing test project.

The raw firmware artifact was not read or written by this slice and remains protected. Final clean build, hash comparison, checklist update, and a separate local commit are still required.
