# Recent Projects Persistence Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a UI-independent, testable recent-project store that persists project metadata without changing the active project or editor behavior.

**Architecture:** `RecentProjectService` owns a small JSON file and exposes pure file operations: load, record, remove, clear, and bounded list access. It stores normalized project paths plus `ProjectMeta` name/template/timestamps. The service takes an injectable storage path; the default is `%APPDATA%/FaceLab/recent-projects.json`. No WPF, BLE, firmware, or project-format changes belong in this slice.

**Tech Stack:** C#/.NET 8, `System.Text.Json`, existing xUnit test project, no new dependency.

---

## Scope and safety

- Tests first; no production service before a failing test.
- No XAML/MainWindow/ProjectService changes in this slice; UI wiring is a later task.
- No BLE, watch, OTA, DFU, firmware, or protected artifact access.
- Use a temporary directory in every test and delete it in `finally`.
- Cap the list at 10 entries, de-duplicate by normalized full path, and move the most recently opened project to the front.
- Malformed/missing storage returns an empty list instead of crashing startup.
- Commit only the new service, tests, plan, and report as a separate local commit.

## File map

- Create: `kadran-studio-x/KadranStudio/Services/RecentProjectService.cs` — records, JSON persistence, and bounded ordering.
- Create: `kadran-studio-x/KadranStudio.Tests/Services/RecentProjectServiceTests.cs` — temporary-storage behavior tests.
- Create after verification: `docs/RE_RECENT_PROJECTS_2026-09-25.md` — evidence and deferred UI wiring.

## Task 1: Write failing persistence tests

**Files:**
- Create: `kadran-studio-x/KadranStudio.Tests/Services/RecentProjectServiceTests.cs`

- [x] Test that a new service loads an empty list when the file is absent.
- [x] Test that recording a `ProjectMeta` writes name/path/template/timestamps and loads it back.
- [x] Test that recording the same normalized path twice leaves one entry and moves it to the front.
- [x] Test that the maximum list length is 10 and the newest entry is first.
- [x] Test that `Remove(path)` deletes only the matching normalized path.
- [x] Test that `Clear()` removes the persisted file/list.
- [x] Test that malformed JSON returns an empty list without throwing.
- [x] Run the test command and confirm failure is caused by the missing service/types.

## Task 2: Implement the storage service

**Files:**
- Create: `kadran-studio-x/KadranStudio/Services/RecentProjectService.cs`

- [x] Define an immutable `RecentProjectEntry` with name, normalized path, template, created, modified, and last-opened values.
- [x] Implement a constructor accepting an explicit storage path; validate non-empty path and expand relative paths.
- [x] Implement `Load()` with null/missing/malformed-file handling returning an empty list.
- [x] Implement `Record(ProjectMeta)` using the metadata path, name, template, and timestamps; normalize with `Path.GetFullPath` and compare paths ordinally-ignore-case on Windows.
- [x] De-duplicate by normalized path, move the updated entry to index 0, and cap at 10.
- [x] Persist with camelCase JSON and a deterministic list shape; write through a same-directory temporary file and replace the target so a failed write does not corrupt the previous list.
- [x] Implement `Remove(string path)`, `Clear()`, and expose a read-only `Entries` snapshot.
- [x] Do not reference WPF, `ProjectService`, BLE, or firmware types.

## Task 3: Verify and document

**Files:**
- Create: `docs/RE_RECENT_PROJECTS_2026-09-25.md`

- [x] Document the storage path, ordering/dedup/cap rules, malformed-file behavior, and test command.
- [x] Run `dotnet clean` and the full test project; require zero failures and record existing CS0067 warnings.
- [x] Verify raw firmware size/SHA-256 remains `1748504` / `C6A360CD47C1492C30BD38783676A2B4BD41E56482624819E73DC2487912F13D`.
- [x] Inspect diff and commit only the four approved files as a separate local feature commit; do not stage unrelated untracked files.
- [x] Leave MainWindow recent-project menu/UI wiring explicitly deferred to a later slice.
