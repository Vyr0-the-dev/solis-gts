# C# Export Adapter Evidence — 2026-09-25

## Scope

This slice adds a UI-independent C# adapter that converts supported WPF `WatchfaceProject` image entries into the exact JSON input consumed by the Rust compiler.

It does not modify `ExportService`, WPF UI, BLE, firmware, or any protected binary. File-backed WPF project-root resolution and deployment remain deferred to a later integration slice.

## Rust contract

The adapter follows:

- `kadran-studio-x/facelab-core/src/types.rs:141-165`
- `kadran-studio-x/facelab-core/src/binary.rs:289-409`

`CompileInput` JSON fields are camelCase:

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

Important wire-type facts:

- `hasBg` and `isValid` are Rust `u8` values serialized as `0`/`1`, not JSON booleans.
- `snNo` and `headerTail` are strings.
- Entry dimensions/coordinates are bounded to unsigned 16-bit values.
- Frames are base64-encoded PNG byte arrays.

## C# implementation

Files:

- `kadran-studio-x/KadranStudio/Compilation/RustCompileInputModels.cs`
- `kadran-studio-x/KadranStudio/Compilation/IWatchfaceFrameProvider.cs`
- `kadran-studio-x/KadranStudio/Compilation/RustCompileInputAdapter.cs`
- `kadran-studio-x/KadranStudio.Tests/Compilation/RustCompileInputAdapterTests.cs`

The adapter:

- accepts `WatchfaceProject` plus an injected `IWatchfaceFrameProvider`;
- supports only `Type == "image"` entries with exactly one frame;
- rejects unsupported element types and animated images with deterministic `NotSupportedException` messages;
- validates project and entry dimensions;
- maps a generic image to wire type ID `4`;
- emits default Rust-compatible SN/tail values;
- serializes only the canonical Rust DTO, never the WPF project shape.

The frame-provider seam keeps file-system/WPF asset resolution out of the portable adapter. A later slice can provide a file-backed implementation.

## Round-trip verification

Tests use a valid in-memory 1x1 PNG and verify:

1. canonical DTO field names and types;
2. unsupported text element error;
3. animated image error;
4. JSON serialization without WPF-only `elements`/`complications` fields;
5. `RustBridge.CompileBin` returns a non-empty binary;
6. `RustBridge.ParseBin` succeeds;
7. parsed dimensions are `240x280`;
8. parsed CRC matches;
9. one entry is present.

The test project now copies the native Rust DLL into its own output after build via `KadranStudio.Tests.csproj`, so the FFI test exercises the real compiler rather than a mock.

Final clean verification result:

```text
Passed: 30
Failed: 0
Skipped: 0
```

The clean test run built WPF/tests, copied `facelab_core.dll` into the test output, and reported the existing four CS0067 `BleService` warnings.

Protected firmware verification:

```text
firmware/firmware_downloaded.bin
Length: 1748504
SHA-256: C6A360CD47C1492C30BD38783676A2B4BD41E56482624819E73DC2487912F13D
```

The adapter slice is ready for its separate local feature commit. WPF `ExportService` integration and all BLE/firmware work remain deferred.

- WPF file-backed `IWatchfaceFrameProvider`
- `ExportService` integration
- text/shape/hand/digit/complication compilation
- animation and compression modes
- live BLE upload/deployment

No BLE or firmware write is needed for this slice.
