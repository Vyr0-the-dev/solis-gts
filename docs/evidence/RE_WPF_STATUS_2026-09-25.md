# Active WPF Status Audit — 2026-09-25

**Scope:** `kadran-studio-x/KadranStudio` (the active WPF/.NET 8 application) and its Rust `facelab-core` DLL dependency. The deprecated Tauri tree under `kadran-studio-x/src/` and `kadran-studio-x/src-tauri/` was not used as the implementation under test.

**Reference requirements read:** `AGENTS.md`, `SPEC.md`, and `AUDIT.md`.

**Safety constraints followed:** no live BLE scan, connection, GATT read, or write was performed; no dangerous command was sent; no application source or repository binary was edited. Build/test outputs were directed to `C:\Users\feaz\AppData\Local\Temp\opencode\re-wpf-status\`. The DLL smoke test below was read-only and did not write a file.

## Executive verdict

The WPF application is a useful editor prototype, but it is **not ready for the required design → compile → BLE-deploy workflow**.

- **Editor:** Several gaps listed in `SPEC.md:192-205` have since been implemented: add-element UI, asset-to-canvas drag/drop, resize handles, grid/snap toggles, and snapshot-based undo/redo.
- **Rust core:** A real Rust cdylib, FFI surface, parser, validator, image codec, and compiler exist. The compiler works when given its own `CompileInput` schema.
- **WPF compiler integration:** Broken. `ExportService` serializes `WatchfaceProject` directly, but the Rust compiler requires a different schema containing `entries` and base64 PNG `frames`. The resulting compile buffer is empty.
- **BLE:** Entirely simulated. The WPF deploy button is a TODO, and the device control uploads a generated random byte array rather than the current project.
- **Quality:** The clean WPF build succeeds, and 10 narrow C# unit tests pass. Rust compiles, but has zero tests. There is no coverage for BLE, FFI, export, project persistence, diagnostics, canvas interactions, or the design-to-binary pipeline.

## Status at a glance

| Area | Status | Evidence summary |
|---|---|---|
| WPF build | **PASS with warnings** | Clean isolated build: 0 errors, 4 `CS0067` warnings for unused BLE events. |
| C# tests | **PASS, narrow** | 10/10 xUnit tests pass; only defaults, preview formatting, and the history service are covered. |
| Rust build/tests | **Build PASS; tests absent** | `cargo test --offline` succeeds but runs 0 unit and 0 doc tests. |
| Rust parser/FFI | **Implemented, partially integrated** | C# opens/parses/validates `.bin`; binary-to-canvas conversion is lossy. |
| Rust compiler | **Core implemented; WPF path FAIL** | FFI/compiler exists, but WPF sends an incompatible project JSON shape. |
| Real BLE | **NOT IMPLEMENTED** | `BleService` explicitly generates mock devices, connections, reads, and uploads. |
| Project/UI flow | **PARTIAL** | Basic folder create/open/save is implemented for the WPF schema; recent projects, canonical schema migration, and durable `.bin` import are absent. |
| Undo/redo | **PARTIAL** | Main mutation paths are wired; canvas keyboard deletion bypasses dirty state/history/layers refresh. |

## 1. BLE scan, connect, read, and upload

### Finding: no real BLE transport exists

`Services/BleService.cs:7-18` explicitly describes the service as a mock and says real WinRT BLE still requires protocol work. The implementation confirms this:

- `Services/BleService.cs:39-80` waits, creates two hard-coded simulated `BleDevice` objects, and raises discovery events.
- `Services/BleService.cs:95-110` simulates a connection delay and sets an in-memory `_connectedDevice`; it does not open a Bluetooth adapter, GATT session, service, or characteristic.
- `Services/BleService.cs:130-181` simulates chunk progress with `Task.Delay`; it never writes bytes to a characteristic.
- `Services/BleService.cs:184-204` returns values already stored on the mock device rather than reading GATT or a proprietary channel.
- `KadranStudio/KadranStudio.csproj:11-14` contains only `CommunityToolkit.Mvvm` and `System.Drawing.Common`; there is no WinRT/`Windows.Devices.Bluetooth` reference or adapter in the WPF project.

The required scan, connect/pair/authenticate, real battery/RSSI/firmware read, and real upload behaviors from `SPEC.md:39-44` are therefore **not implemented**.

### Finding: the visible device flow is disconnected from the current project

- `MainWindow.xaml.cs:417-421` handles the top-level Deploy button with a TODO message instead of uploading anything.
- `MainWindow.xaml:145-151` declares that Deploy button with `IsEnabled="False"`, and no code path enables it.
- `DeviceScreen.xaml.cs:113-130` creates `new byte[65536]`, fills it with `Random.NextBytes`, and passes it to the mock service. It does not use `_currentBinData`, an export result, or the current project.
- `DeviceScreen.xaml:89-134` displays an “Official upload profile” with `33f1`, `34f1`, `241B`, and “guarded”, but these are presentation labels only; the service uses a 512-byte mock chunk size at `Services/BleService.cs:142-145` and sends no protocol bytes.
- `DeviceScreen.xaml.cs:37-83` displays only name, address, and a Connect button. It does not display RSSI, battery, firmware, or a real connection state.
- The main status-bar `txtConnectionStatus` is declared at `MainWindow.xaml:617-625`, but no active WPF C# code assigns to it. `DeviceScreen` updates only its private `StatusText` at `DeviceScreen.xaml.cs:108-110`.
- `BleService.RssiUpdated` and `BleService.DeviceLost` are declared at `Services/BleService.cs:25-28` and are never subscribed or raised. The clean build reports both as `CS0067` unused-event warnings.

**Assessment:** Phase 2 real BLE is **FAIL**. The UI can demonstrate a scan/connect/upload animation, but it cannot communicate with a QCY watch and must not be treated as a deploy implementation.

### Safety status

No real command surface is exposed by the active WPF code, so this audit did not need to send a dangerous command. However, there is also no reusable command guard or protocol validation layer for a future real transport. The comments in `BleService.cs:12-17` document the dangerous sequences but do not implement rejection or authorization.

## 2. Rust DLL, parser, compiler, and WPF bridge

### What is real and present

- `kadran-studio-x/facelab-core/Cargo.toml:1-18` defines a Rust `cdylib`/`rlib` named `facelab_core` with serde, CRC32, PNG, and chrono dependencies.
- `facelab-core/src/ffi.rs:74-303` exports version/ping, parse, frame extraction, CRC, compile, validation, and image-codec functions.
- `KadranStudio/Services/RustBridge.cs:18-107` declares the P/Invoke surface; `RustBridge.cs:113-251` handles UTF-8 strings, pinned buffers, and JSON result envelopes.
- `KadranStudio/MainWindow.xaml.cs:261-305` reads a `.bin`, calls `RustBridge.ParseBin`, and reports entry/CRC/warning status.
- `KadranStudio/MainWindow.xaml.cs:327-379` calls `RustBridge.Validate` for an opened binary.
- `KadranStudio/MainWindow.xaml.cs:611-697` attempts to convert parsed entries into canvas elements and extracts frame zero for previews.
- `KadranStudio/KadranStudio.csproj:16-25` conditionally copies an already-built Rust DLL into the WPF output. If it is missing, the build only warns; `MainWindow.xaml.cs:60-81` reports the runtime DLL error later.

The parser/FFI path is therefore real, not a placeholder. The limitation is in the WPF-to-Rust contract and in the binary-import/project conversion.

### HIGH finding: WPF export sends the wrong JSON contract

The C# project model serializes this shape:

- `KadranStudio/Models/WatchfaceProject.cs:10-32` defines `name`, `width`, `height`, `screenType`, `background`, `elements`, and `complications`.

`ExportService` passes that model directly to Rust:

- `KadranStudio/Services/ExportService.cs:23-43` serializes `WatchfaceProject` and immediately calls `RustBridge.CompileBin(json)`.
- There is no C# adapter that maps visual elements to binary entries, rasterizes text/shapes/hands, reads asset frames, or produces base64 PNG data.

The Rust compiler expects a different type:

- `kadran-studio-x/facelab-core/src/types.rs:141-150` requires `CompileEntry` objects with `typeId`, geometry, animation fields, and a `frames: Vec<String>` of base64 PNGs.
- `facelab-core/src/types.rs:152-166` requires `CompileInput` with `hasBg`, `isValid`, and `entries` (plus optional `snNo`/`headerTail`).
- `facelab-core/src/ffi.rs:219-234` strictly deserializes that type; a parse or compile error becomes an empty `RawBuffer`.
- `ExportService.cs:29-32` turns that empty buffer into the generic error `Rust compiler returned empty binary`, so the useful JSON parse error is never surfaced.

A read-only offline smoke against the existing release DLL confirmed the mismatch:

```text
wpf-shaped-json compile_bin length: 0
rust-CompileInput compile_bin length: 52
reparse success: True
```

The WPF-shaped JSON used the actual `WatchfaceProject` field shape (`background`, `elements`, `complications`). The Rust-shaped input used one valid 1×1 base64 PNG frame. The result is consistent with the source contract mismatch: the Rust compiler itself can compile, but the WPF export path cannot currently produce a valid binary.

**Impact:** the primary Phase 1 success criterion (visually design and export a valid `.bin`) is blocked. This is independent of BLE.

### MEDIUM finding: binary import is lossy and not a durable project

- `MainWindow.xaml.cs:613-620` names the reconstructed project from `binDirectory`, not from the selected file name; `Path.GetFileNameWithoutExtension(binDirectory)` produces the directory name.
- `MainWindow.xaml.cs:639-658` extracts only frame zero and writes it under `%TEMP%/FaceLabStudio/<name>`, then stores that absolute temporary path in `element.Image`. This conflicts with the model's relative asset-path convention (`WatchfaceProject.cs:96-97`) and does not create a reusable project folder.
- `MainWindow.xaml.cs:699-708` maps type IDs by broad ranges. For example, IDs 1–10 all become `hand`, although the Rust parser identifies 4/5 as time digits and 8 as battery/progress at `facelab-core/src/binary.rs:23-38`; IDs 16/17/20 can be icons/background rather than digits. The canvas can therefore display the wrong semantic type.
- `ProjectService.OpenBin` at `Services/ProjectService.cs:88-105` is not used by the WPF open flow and does not actually parse the supplied bytes despite its comment.

The parser can inspect a binary, but the current WPF import is not a reversible design-project import.

### Compiler/validation gaps

- `ExportService.cs:35-43` calls the compiler twice (binary and report) but does not fail when `CrcVerified` is false; it only returns the report.
- `ExportService.cs:49-69` writes any non-empty output without a hard watch/partition size limit.
- `DiagnosticService.cs:163-171` provides only a rough element-area estimate and does not account for actual frame assets or the Rust output size.
- `Services/DiagnosticService.cs:152-160` checks for `project.json`, while the WPF project service creates and opens `watchface.json` (`ProjectService.cs:9-13`, `62-70`, `110-117`). The diagnostic is therefore misleading for normal WPF projects.

## 3. Visual editor, project, and UI flows

### Features that are now implemented

The feature-gap table in `SPEC.md:192-205` is stale relative to the current source. The following are present:

- **Add elements:** the element kit and shortcuts are in `MainWindow.xaml:269-296`; `MainWindow.xaml.cs:1211-1278` dispatches insertion; `Controls/WatchfaceCanvas.cs:1169-1196` adds and selects the element.
- **Asset → canvas drag/drop:** `AssetPanel.xaml:54-61` and `AssetPanel.xaml.cs:184-201` start a custom asset drag; `WatchfaceCanvas.cs:746-832` accepts it, positions the element, and fits image dimensions.
- **Resize handles:** `WatchfaceCanvas.cs:587-732` draws and hit-tests eight handles; `WatchfaceCanvas.cs:972-1010` applies the resize.
- **Grid and snap:** `WatchfaceCanvas.cs:225-245` exposes both settings; `MainWindow.xaml:139-144` and `MainWindow.xaml.cs:1241-1249` wire the toggles.
- **Basic preview:** `WatchfaceCanvas.cs:237-245` and `MainWindow.xaml.cs:1251-1259` hide design overlays in preview mode.
- **Snapshot undo/redo:** see section 4.

### Remaining editor gaps

- **Rotation is modeled but not rendered or editable.** `WatchfaceElement.Rotation` exists at `WatchfaceProject.cs:84-88`, but `WatchfaceCanvas.cs:383-425` calculates a plain rectangle and dispatches directly to render helpers without applying a rotation transform. The property panel at `MainWindow.xaml:461-546` has no rotation control.
- **The property panel is incomplete.** It exposes name, x/y, width/height, type, and text data-source/format/sample only. The model also has `Font`, `Color`, `Opacity`, and other visual fields (`WatchfaceProject.cs:84-115`), but there are no controls for font family/size/weight, fill/stroke, opacity, or rotation. `WatchfaceCanvas.cs:561-575` hard-codes `Segoe UI` for text.
- **Shapes are rectangles only.** `WatchfaceCanvas.cs:578-585` always draws a rectangle; there is no ellipse, arc, progress-ring, or shape-style model/renderer.
- **Complications are not rendered or editable as first-class widgets.** `WatchfaceProject` has a `Complications` list (`WatchfaceProject.cs:30-31`, `133-164`), but `WatchfaceCanvas.cs:184-194` renders only `Elements`. The digital template adds a battery complication at `ProjectService.cs:299-327`, yet it is not included in the canvas render loop. The visible “Data Widget” panel is a text-element editor (`MainWindow.xaml.cs:785-805`), not a complication editor.
- **Preview is not a watch simulation.** It has no watch-frame mockup, battery/time/steps/heart-rate simulation controls, or animation playback. Digit rendering shows only the first sprite-sheet frame at `WatchfaceCanvas.cs:469-484`.
- **Background support is incomplete.** The model documents only solid/image backgrounds (`WatchfaceProject.cs:37-46`), and the renderer has only image-or-solid branches (`WatchfaceCanvas.cs:303-329`); gradients are absent.
- **Asset support is PNG-only.** `AssetService.cs:28-39` rejects every non-PNG import, while `SPEC.md:133-136` calls for PNG/JPG and a built-in icon/font library.
- **Welcome/templates are partial.** The welcome overlay has New Project and Open actions (`MainWindow.xaml:320-353`) but no Open Recent or template gallery. The dialog exposes only Blank, Analog, and Digital (`Dialogs/NewProjectDialog.xaml:80-134`); `TemplateFactory` has no hybrid/minimalist templates (`ProjectService.cs:248-329`).

### Project persistence and state-management findings

#### HIGH finding: project and binary modes can target the wrong object

`MainWindow.xaml.cs:21-33` keeps `_currentBinData`, `_binProject`, and a `ProjectService.Project` independently. `CurrentProject` at line 95 always prefers the service project over the binary project.

- Opening a `.bin` sets `_currentBinData` and `_binProject` (`MainWindow.xaml.cs:261-305`, `611-697`) but does not clear an already-open service project.
- Opening a project does not clear `_currentBinData` or `_binProject` (`MainWindow.xaml.cs:215-249`).
- Therefore, opening a `.bin` after a project can make export/edit/history operate on the old project while the canvas displays the binary; opening a project after a binary can make Validate use the old `_currentBinData` at `MainWindow.xaml.cs:327-348`.
- For a binary opened with no project, Save is enabled (`MainWindow.xaml.cs:269-273`) but `ProjectService.SaveProject` returns without writing because there is no project/path (`Services/ProjectService.cs:110-117`). The UI gives no durable project-save flow.

This is a data-integrity problem, not merely a missing feature.

#### MEDIUM finding: WPF project schema is not the repository's enhanced sample schema

`ProjectService.Open` deserializes only `WatchfaceProject` (`ProjectService.cs:62-84`). The existing sample `kadran-studio-x/samples/HelloDial/watchface.json:1-15` uses `formatVersion`, `target`, `raw`, `layers`, and `assets`; those fields do not map to the WPF model's `elements`/`complications` model. Because unknown JSON fields are ignored and there is no schema validation, opening such a file can silently produce an empty/default project rather than preserving its layers.

The active WPF persistence format is a folder containing `watchface.json` and `assets/` (`ProjectService.cs:7-13`), not the `.kadran` single-file format and recent-project list described in `SPEC.md:116-132`.

#### MEDIUM finding: export bounds validation misses right/bottom overflow

`ExportService.PreExportValidation` at `Services/ExportService.cs:84-92` checks whether `X + Width < 0` or `X > project.Width`, but does not check `X + Width > project.Width`; the same omission exists for Y/bottom. An element beginning inside the canvas and extending past its right or bottom edge passes this pre-export check. `DiagnosticService.cs:49-61` has the more complete comparison, but export does not use that implementation.

#### MEDIUM finding: project creation and asset paths are not hardened

`Dialogs/NewProjectDialog.xaml.cs:86-129` validates only that the project name is non-empty, then passes it to `Path.Combine(location, name)` without rejecting path separators or rooted names. Project/asset references are also combined from project-controlled relative paths in `WatchfaceCanvas.cs:1141-1145` and `DiagnosticService.cs:75-89`. A public/opened project should validate that referenced assets remain inside the project root.

## 4. Undo/redo

### Implemented paths

`Services/ProjectHistory.cs:7-79` provides snapshot stacks with a 100-snapshot limit, duplicate suppression, undo, and redo. `MainWindow.xaml.cs:97-165` applies snapshots back to the live model and refreshes the canvas/layers. Main add/move/resize/property/visibility/z-order handlers record history (`MainWindow.xaml.cs:737-779`, `840-943`, `949-1057`, `1282-1404`), and keyboard shortcuts are wired at `MainWindow.xaml:17-35` and `MainWindow.xaml.cs:1076-1107`.

The two history tests in `KadranStudio.Tests/ProjectHistoryTests.cs:9-49` pass. This is real progress relative to the old “no operation history” entry in `SPEC.md:200`.

### MEDIUM finding: canvas keyboard deletion bypasses the history/dirty path

`Controls/WatchfaceCanvas.cs:1099-1107` handles `Delete` directly by removing the element, clearing selection, rebuilding, and setting `e.Handled = true`. It does **not**:

- call `ProjectService.MarkDirty()`,
- raise an element-deleted event,
- call `RecordHistory()`,
- refresh the layers panel, or
- update the properties panel.

The intended integration is in `MainWindow.xaml.cs:1142-1179`, but the canvas handles the key first and marks the event handled, so the window handler is bypassed when the canvas has focus. The result is an untracked deletion and stale UI state.

History is also not an invariant of the model/service layer: direct calls to `ProjectService.AddElement`/`RemoveElement` (`ProjectService.cs:137-161`) do not record snapshots. Current UI paths mostly record changes, but “all element operations” is not guaranteed for every caller.

## 5. Tests and build verification

### Existing tests

`KadranStudio.Tests/KadranStudio.Tests.csproj:1-21` is a real xUnit test project. The current source contains 10 facts:

- `ElementDefaultsTests.cs:9-110` — 6 default/placement tests.
- `ProjectHistoryTests.cs:9-49` — 2 history tests.
- `WatchfacePreviewDataTests.cs:8-34` — 2 preview-format tests.

There are no tests for `BleService`, `RustBridge`, `ExportService`, `ProjectService`, `AssetService`, `DiagnosticService`, `WatchfaceCanvas`, WPF event routing, project save/load, or a design → compile → parse round trip. The Rust source contains no `#[cfg(test)]`/`#[test]` modules.

### Commands run (offline, no live BLE)

1. SDK check:

   ```text
   C:\Program Files\dotnet\dotnet.exe --version
   10.0.201
   ```

2. NuGet restore into a temporary package/cache directory using the local global NuGet cache as the only source. Both the clean WPF and test project restored successfully.

3. Clean-copy WPF build (the source tree was copied to a temporary directory so repository `bin/obj` artifacts were not used or changed):

   ```text
   dotnet build KadranStudio.csproj --no-restore --nologo \
     -p:RustCoreDll=<existing release facelab_core.dll>
   ```

   Result: **0 errors, 4 warnings**. All four warnings are `CS0067` for unused `BleService.DeviceLost` and `BleService.RssiUpdated` events. The build copied `facelab_core.dll` to the temporary output.

4. Clean-copy C# tests:

   ```text
   dotnet test KadranStudio.Tests.csproj --no-restore --nologo \
     -p:RustCoreDll=<existing release facelab_core.dll> \
     --logger "console;verbosity=normal"
   ```

   Result: **10 total, 10 passed, 0 failed**.

5. Rust offline tests/build:

   ```text
   cargo test --offline --target-dir <temporary directory>
   ```

   Result: compilation succeeded; **0 unit tests and 0 doc tests** ran.

   The current source was also rebuilt in a temporary release target:

   ```text
   cargo build --release --offline --target-dir <temporary directory>
   ```

   Result: release build succeeded in 40.68 seconds.

6. Read-only direct FFI smoke using the temporary release DLL rebuilt from the current Rust source:

   ```text
   temp-release WPF-shaped length: 0
   temp-release Rust-shape length: 52
   temp-release reparse success: True
   ```

   This is a smoke check, not a substitute for a committed end-to-end test.

An initial attempt to redirect `BaseIntermediateOutputPath` while building in place encountered duplicate generated-code errors because the existing repository `obj` tree was still visible to the temporary WPF project. That artifact-contaminated attempt was not used as the build verdict; the clean-copy build above is the authoritative result. No repository cleanup or source fix was performed.

### Documentation drift

`AGENTS.md:96-99` and `AUDIT.md:127-131` still say there are no tests, but `KadranStudio.Tests` currently contains 10 passing tests. Conversely, `SPEC.md:192-205` lists add-element, asset drag/drop, resize, grid snap, and undo/redo as missing, while the current WPF source contains implementations for those items. The status documents should be updated after the implementation is stabilized so future audits do not repeat stale conclusions.

## Recommended acceptance gates

1. **Fix the schema boundary first:** define one canonical WPF-to-Rust compile DTO, map every visual element to a raster frame/entry, preserve header fields, and reject unsupported input with the Rust error. Add a known-good compile → parse/validate test.
2. **Make project mode explicit:** clear/replace `_currentBinData`, `_binProject`, and service-project state atomically when opening either kind of file; make Save a real binary-import project operation or disable it clearly.
3. **Finish the WPF editor contract:** add rotation/property controls, first-class complications, background/shape variants, animation/preview simulation, relative asset persistence, and recent projects.
4. **Keep BLE behind an injectable transport:** implement WinRT scan/GATT/characteristic operations separately, wire the actual exported bytes to upload, surface RSSI/battery/firmware, and add command rejection tests before any hardware testing. Keep the dangerous-command list enforced in the transport layer.
5. **Add integration coverage:** WPF project save/reload, binary decompile round trip, export size/CRC validation, canvas delete/undo, and a mock BLE end-to-end test. Update `AGENTS.md`, `AUDIT.md`, and the stale feature-gap table after verification.

**Final assessment:** parser/FFI and the interactive editor shell are meaningful partial implementations; the real BLE path is absent, and the WPF compiler bridge currently prevents a valid design from becoming a deployable binary.
