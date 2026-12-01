# C# Export Adapter Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a pure C# adapter that converts supported WPF watchface projects into the exact Rust `CompileInput` JSON shape and verifies a real PNG design → Rust compile → Rust parse round trip.

**Architecture:** Keep conversion and frame acquisition behind a small provider seam. The adapter itself is UI-independent and does not read files or reference WPF; tests inject an in-memory PNG provider. A later WPF integration can provide a file-backed provider and call the existing `ExportService`/Rust FFI. Unsupported element types and animated images fail explicitly rather than being guessed.

**Tech Stack:** C#/.NET 8, `System.Text.Json`, existing WPF project, xUnit, existing `facelab_core.dll` Rust FFI.

---

## Scope and safety

- Tests first; no production implementation before a failing test.
- Use a real small PNG byte sequence in memory; do not add a binary fixture.
- No BLE, watch upload, OTA, DFU, firmware, or live device interaction.
- Do not modify deprecated Tauri, Rust core, WPF UI, or protected artifacts in this slice.
- The adapter supports only `WatchfaceElement.Type == "image"` with `FrameCount == 1`; all other types produce an explicit `NotSupportedException`.
- A generic image entry uses type ID `4`, which is a supported APK preview class; this slice validates wire compatibility, not visual semantic identity.

## File map

- Create: `kadran-studio-x/KadranStudio/Compilation/RustCompileInputModels.cs` — JSON DTOs matching Rust `CompileInput`/`CompileEntry`.
- Create: `kadran-studio-x/KadranStudio/Compilation/IWatchfaceFrameProvider.cs` — provider seam for PNG frame bytes.
- Create: `kadran-studio-x/KadranStudio/Compilation/RustCompileInputAdapter.cs` — project-to-DTO conversion and JSON serialization.
- Create: `kadran-studio-x/KadranStudio.Tests/Compilation/RustCompileInputAdapterTests.cs` — red/green tests, in-memory PNG provider, Rust round trip.
- Modify: `kadran-studio-x/KadranStudio.Tests/KadranStudio.Tests.csproj` — copy the native Rust FFI DLL into the test host output.
- Create after verification: `docs/RE_CSHARP_EXPORT_ADAPTER_2026-09-25.md` — evidence and limitations.

## Required DTO shape

The JSON must contain camelCase fields accepted by Rust:

```json
{
  "width": 240,
  "height": 280,
  "screenType": 1,
  "hasBg": 1,
  "isValid": 1,
  "snNo": "00000000",
  "headerTail": "00ffffffff",
  "entries": [
    {
      "typeId": 4,
      "x": 10,
      "y": 20,
      "width": 32,
      "height": 32,
      "animationTime": 0,
      "frames": ["<base64 PNG>"]
    }
  ]
}
```

The C# DTOs must use explicit `JsonPropertyName` attributes. The adapter must not serialize `WatchfaceProject` directly.

## Tasks

### Task 1: Write failing adapter and round-trip tests

**Files:**
- Create: `kadran-studio-x/KadranStudio.Tests/Compilation/RustCompileInputAdapterTests.cs`

- [x] Add a test-local `IWatchfaceFrameProvider` implementation returning a known valid 1x1 PNG for any requested path.
- [x] Add a helper that creates a `WatchfaceProject` with one image element at `(10,20)`, size `32x32`, `FrameCount=1`, and a relative asset path.
- [x] Write `Build_ImageProject_ProducesRustCompatibleShape`: assert `width`, `height`, `screenType`, `hasBg == 1`, `isValid == 1`, one entry, type ID 4, coordinates/dimensions, one frame, valid base64, and string `snNo`/`headerTail` values.
- [x] Write `Build_UnsupportedElement_ThrowsExplicitError`: use a text element and assert `NotSupportedException` names the element type and does not silently omit it.
- [x] Write `Build_AnimatedImage_ThrowsExplicitError`: use `FrameCount=2` and assert `NotSupportedException` explains that animation is not supported in this slice.
- [x] Write `Json_ThenRustCompile_ProducesNonEmptyParseableWatchface`: call adapter JSON, `RustBridge.CompileBin`, assert nonzero bytes, then call `RustBridge.ParseBin(byte[])` and assert `Success`, `Data.Header.Width/Height`, and `Data.Crc.Matches`. This is the real design→compile→parse round trip.
- [x] Run the test command before production code and confirm failure is caused by missing adapter/DTO/provider types.

### Task 2: Implement DTOs and provider seam

**Files:**
- Create: `kadran-studio-x/KadranStudio/Compilation/RustCompileInputModels.cs`
- Create: `kadran-studio-x/KadranStudio/Compilation/IWatchfaceFrameProvider.cs`

- [x] Define `RustCompileInput` and `RustCompileEntry` with explicit camelCase JSON names and Rust-compatible types: `HasBg`/`IsValid` are `byte` values `0` or `1`; `SnNo` and `HeaderTail` are nullable strings; entry dimensions/coordinates are bounded integer values.
- [x] Define `IWatchfaceFrameProvider` with a method that accepts a `WatchfaceElement` and returns one or more PNG byte arrays; keep it independent of WPF and filesystem.
- [x] Keep `snNo` and `headerTail` optional in the DTO, but if omitted use Rust-compatible defaults (`"00000000"` and `"00ffffffff"` respectively).
- [x] Add an `AfterTargets=Build` copy in `KadranStudio.Tests.csproj` so the test host receives `facelab_core.dll` from `..\\facelab-core\\target\\release`; keep the existing WPF copy target unchanged.

### Task 3: Implement the pure adapter

**Files:**
- Create: `kadran-studio-x/KadranStudio/Compilation/RustCompileInputAdapter.cs`

- [x] Implement `Build(WatchfaceProject project, IWatchfaceFrameProvider frameProvider)`.
- [x] Set `HasBg = 1`, `IsValid = 1`, `SnNo = "00000000"`, and `HeaderTail = "00ffffffff"` as the canonical defaults for this slice.
- [x] Validate project dimensions and each element before building entries.
- [x] Reject non-image elements and animated images with deterministic `NotSupportedException` messages.
- [x] Ask the provider for exactly one PNG frame for supported elements and validate non-empty PNG bytes.
- [x] Map x/y/width/height, type ID 4, animation time 0, and base64-encode the frame.
- [x] Implement `Serialize(RustCompileInput input)` with `JsonSerializerOptions` using explicit property attributes and no `WatchfaceProject` serialization.
- [x] Run the focused tests and confirm all adapter and Rust round-trip tests pass.

### Task 4: WPF integration is explicitly deferred

This slice does not modify `ExportService`, `MainWindow.xaml`, or `DeviceScreen`. The adapter is a standalone canonical input seam; a later slice will add a file-backed `IWatchfaceFrameProvider` and wire `ExportService` to it. No project-root resolution is invented here.

### Task 5: Verify and document

**Files:**
- Create: `docs/RE_CSHARP_EXPORT_ADAPTER_2026-09-25.md`

- [x] Document Rust `types.rs`/`binary.rs` source citations, the supported image-only scope, and the unresolved WPF file-provider/UI integration.
- [x] Run `dotnet clean` and `dotnet test` for the existing test project; require zero failures and record warnings.
- [x] Verify raw firmware size/SHA-256 remains `1748504` / `C6A360CD47C1492C30BD38783676A2B4BD41E56482624819E73DC2487912F13D`.
- [x] Inspect the diff and commit only the seven approved files (three production files, adapter tests, test csproj, plan, and report) as a separate local feature commit. Do not stage unrelated untracked files.

## Verification commands

From `kadran-studio-x/KadranStudio`:

```powershell
& 'C:\Program Files\dotnet\dotnet.exe' clean '..\KadranStudio.Tests\KadranStudio.Tests.csproj' --nologo
& 'C:\Program Files\dotnet\dotnet.exe' test '..\KadranStudio.Tests\KadranStudio.Tests.csproj' --nologo
```

Expected after implementation: zero failures. Existing CS0067 `BleService` warnings may remain and must be reported separately.
