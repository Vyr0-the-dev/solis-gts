# Recent Project Hooks Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Persist successful folder-project create/open/save operations to the already committed `RecentProjectService` without adding a recent-project menu or changing XAML.

**Architecture:** MainWindow owns one `RecentProjectService` initialized with an Application Data JSON path. A small private `RecordRecentProject` helper copies `ProjectService.Meta` and is called only after successful `_projectService.Create`, `_projectService.Open`, and `_projectService.SaveProject` flows. Binary preview load paths are excluded. Persistence failures are best-effort and must not break project editing.

**Tech Stack:** C#/.NET 8 WPF, existing `RecentProjectService`, no new package.

---

## Scope

- Modify only `kadran-studio-x/KadranStudio/MainWindow.xaml.cs` and create the evidence report.
- Do not modify XAML, ProjectService, RecentProjectService, BLE, firmware, or deprecated Tauri.
- Do not add a recent-project menu in this slice.
- Do not record `.bin` preview loads.

## Steps

- [x] Read the exact `btnNew_Click`, `btnOpen_Click`, and `btnSave_Click` success paths and verify their metadata state.
- [x] Add a MainWindow `RecentProjectService` field initialized from `%APPDATA%/FaceLab/recent-projects.json` (created lazily on first write).
- [x] Add a private best-effort `RecordRecentProject` helper that clones `_projectService.Meta` when a project exists and swallows only IO/serialization persistence errors.
- [x] Call the helper after successful create, open, and save folder-project operations, never after binary preview loading.
- [x] Run the full C# test suite; the existing RecentProjectService tests and all prior tests must remain green.
- [x] Create `docs/RE_RECENT_PROJECT_HOOKS_2026-09-25.md` documenting call sites, excluded binary paths, and best-effort behavior.
- [x] Run `dotnet clean`/test, verify the firmware hash, inspect the diff, and commit only the approved files as a separate local commit.
