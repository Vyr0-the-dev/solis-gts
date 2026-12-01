# WPF Export Integration Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Wire the committed canonical C# `CompileInput` adapter into the active WPF export path through a safe project-root PNG provider.

**Architecture:** Add a UI-independent `FileWatchfaceFrameProvider` implementing the existing `IWatchfaceFrameProvider` seam. Add an `ExportService` overload that accepts the provider, builds canonical JSON, calls the existing Rust FFI, and returns the existing `ExportResult`. Update only the MainWindow export call to pass a provider rooted at the current project directory. Keep the old overload for compatibility; do not redesign the editor, UI, BLE, or firmware paths.

**Tech Stack:** C#/.NET 8 WPF, `System.Text.Json`, existing xUnit test project, existing `facelab_core.dll` FFI, no new NuGet dependency.

---

## Scope and safety

- Tests first; no production implementation before a failing test.
- Only `.png` image elements with `FrameCount == 1` are accepted by the current canonical adapter.
- Provider paths must stay under the supplied project root; rooted paths and `..` traversal are rejected.
- Missing files, non-PNG files, and empty projects produce explicit errors.
- No BLE, watch interaction, upload, OTA, DFU, firmware parsing, or protected-file writes.
- Do not change XAML, the deprecated Tauri tree, Rust source, or firmware binaries.
- Reuse the existing test-host `facelab_core.dll` copy target in `KadranStudio.Tests.csproj`; do not add another copy mechanism.

## File map

- Create: `kadran-studio-x/KadranStudio/Compilation/FileWatchfaceFrameProvider.cs` — safe project-root PNG provider.
- Modify: `kadran-studio-x/KadranStudio/Services/ExportService.cs` — provider-aware compile/compile-and-save overloads.
- Modify: `kadran-studio-x/KadranStudio/MainWindow.xaml.cs` — pass a provider rooted at `_projectService.GetProjectPath()`.
- Create: `kadran-studio-x/KadranStudio.Tests/Compilation/FileWatchfaceFrameProviderTests.cs` — path safety and file behavior.
- Create: `kadran-studio-x/KadranStudio.Tests/Compilation/ExportServiceIntegrationTests.cs` — real PNG → Rust compile → parse/CRC/save round trip.
- Create after verification: `docs/RE_WPF_EXPORT_INTEGRATION_2026-09-25.md` — evidence and deferred scope.

## Task 1: Write failing provider and integration tests

**Files:**
- Create: `kadran-studio-x/KadranStudio.Tests/Compilation/FileWatchfaceFrameProviderTests.cs`
- Create: `kadran-studio-x/KadranStudio.Tests/Compilation/ExportServiceIntegrationTests.cs`

- [x] Add a test helper that creates a unique temporary project directory and `assets/` subdirectory, writes a valid in-memory 1x1 PNG, and deletes the directory in `finally`.
- [x] Test that `FileWatchfaceFrameProvider` returns bytes for `assets/icon.png`.
- [x] Test that a rooted path is rejected.
- [x] Test that `../outside.png` is rejected before any file read.
- [x] Test that a missing file raises `FileNotFoundException` with the relative path in the message.
- [x] Test that a non-PNG extension is rejected.
- [x] Build a one-image `WatchfaceProject`, call the provider-aware `ExportService.Compile`, assert nonzero binary, call `RustBridge.ParseBin`, assert dimensions, one entry, and `Crc.Matches`.
- [x] Call provider-aware `CompileAndSave` to a temporary output path and assert the saved bytes equal the returned binary.
- [x] Run the new tests before implementation and confirm failure is caused by missing provider/overload types.

## Task 2: Implement the file-backed provider

**Files:**
- Create: `kadran-studio-x/KadranStudio/Compilation/FileWatchfaceFrameProvider.cs`

- [x] Normalize the project root with `Path.GetFullPath`; reject null/empty roots.
- [x] Reject `WatchfaceElement.Image` values that are null, empty, rooted, or contain invalid path characters.
- [x] Combine the relative path under the root, resolve it with `Path.GetFullPath`, and require it to remain under the root using a directory-separator boundary comparison.
- [x] Require `.png` case-insensitively and require the resolved file to exist.
- [x] Read the file as bytes and return exactly one frame; do not decode or transform the image.
- [x] Do not create directories or write any file.

## Task 3: Add provider-aware ExportService overloads

**Files:**
- Modify: `kadran-studio-x/KadranStudio/Services/ExportService.cs`

- [x] Add `Compile(WatchfaceProject project, IWatchfaceFrameProvider frameProvider)` that calls `RustCompileInputAdapter.Build` and `Serialize`, then `RustBridge.CompileBin` and `RustBridge.Compile` for the report.
- [x] Add `CompileAndSave(WatchfaceProject project, string outputPath, IWatchfaceFrameProvider frameProvider)` that reuses the provider-aware compile path and preserves the existing `ExportResult`/output behavior.
- [x] Keep existing overloads unchanged for callers that have not supplied a provider; do not silently guess a project root.
- [x] Preserve explicit adapter exceptions; do not swallow unsupported-element or path errors.
- [x] Run focused tests and confirm the Rust round trip and save behavior pass.

## Task 4: Wire the WPF call site

**Files:**
- Modify: `kadran-studio-x/KadranStudio/MainWindow.xaml.cs`

- [x] At the existing export dialog call, obtain the project root through `_projectService.GetProjectPath()`.
- [x] Construct `FileWatchfaceFrameProvider` with that root and call the provider-aware `CompileAndSave` overload.
- [x] Preserve the existing success/error UI flow and output path.
- [x] Do not alter XAML, DeviceScreen, BLE, upload, or project-loading code.

## Task 5: Verify and document

**Files:**
- Create: `docs/RE_WPF_EXPORT_INTEGRATION_2026-09-25.md`

- [x] Document the provider path-boundary rule, test round trip, and exact changed files.
- [x] State explicitly that old `ExportService.Compile(project)` remains for compatibility and that no file-backed root is inferred there.
- [x] Run `dotnet clean` and the full test project; require zero failures and record existing warnings.
- [x] Verify `firmware/firmware_downloaded.bin` remains length `1748504` with SHA-256 `C6A360CD47C1492C30BD38783676A2B4BD41E56482624819E73DC2487912F13D`.
- [x] Inspect `git status`/diff and commit only the seven approved files (provider, ExportService, MainWindow, two test files, plan, and report) as a separate local feature commit; do not stage unrelated untracked files.

## Verification commands

From `kadran-studio-x/KadranStudio`:

```powershell
& 'C:\Program Files\dotnet\dotnet.exe' clean '..\KadranStudio.Tests\KadranStudio.Tests.csproj' --nologo
& 'C:\Program Files\dotnet\dotnet.exe' test '..\KadranStudio.Tests\KadranStudio.Tests.csproj' --nologo
```

Expected: zero failures. Existing CS0067 `BleService` warnings may remain and must be reported separately.
