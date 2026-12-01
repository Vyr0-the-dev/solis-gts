# WPF Export Integration Evidence — 2026-09-25

## Scope

This slice connects the previously committed canonical C# compile-input adapter to the active WPF export path through a safe project-root PNG provider.

It does not change XAML, the editor model, BLE, device upload, firmware parsing, Rust source, or protected artifacts.

## Changed files

- `kadran-studio-x/KadranStudio/Compilation/FileWatchfaceFrameProvider.cs`
- `kadran-studio-x/KadranStudio/Services/ExportService.cs`
- `kadran-studio-x/KadranStudio/MainWindow.xaml.cs`
- `kadran-studio-x/KadranStudio.Tests/Compilation/FileWatchfaceFrameProviderTests.cs`
- `kadran-studio-x/KadranStudio.Tests/Compilation/ExportServiceIntegrationTests.cs`
- `docs/superpowers/plans/2026-09-25-wpf-export-integration.md`
- `docs/RE_WPF_EXPORT_INTEGRATION_2026-09-25.md`

## Provider contract

`FileWatchfaceFrameProvider` implements the existing `IWatchfaceFrameProvider` seam:

- Resolves the project root to a full path.
- Rejects null/empty roots and missing project directories.
- Rejects rooted asset paths.
- Resolves relative assets under the project root and enforces a directory-separator boundary.
- Rejects traversal outside the root.
- Requires a `.png` extension.
- Requires the resolved file to exist.
- Reads exactly one PNG byte array and performs no decoding, transformation, or write.

The non-PNG contract is an explicit `NotSupportedException("Only PNG image assets are supported.")`; rooted/traversal paths use `ArgumentException`, and missing files use `FileNotFoundException`.

## Export flow

`ExportService` now has provider-aware overloads:

```text
Compile(project, frameProvider)
CompileAndSave(project, outputPath, frameProvider)
```

They call `RustCompileInputAdapter.Build`, serialize the canonical Rust `CompileInput`, invoke `RustBridge.CompileBin`, obtain the existing compile report, and share the existing save/error result behavior.

The old direct-project overloads remain for compatibility. They are not silently redirected through an inferred file root; the new MainWindow call supplies the root explicitly.

`MainWindow.xaml.cs` uses `_projectService.GetProjectPath()` and passes a `FileWatchfaceFrameProvider` at the existing export dialog call site.

## Tests

The integration tests use temporary project/assets directories and a real in-memory PNG. They verify:

- safe provider reads;
- rooted and traversal path rejection;
- missing and non-PNG errors;
- real Rust `CompileBin` → `ParseBin` round trip;
- header dimensions, entry count, and CRC match;
- `CompileAndSave` output equals returned binary bytes.

The WPF integration test run passed:

```text
Başarısız: 0
Başarılı: 37
Atlanan: 0
Toplam: 37
```

Clean verification completed with the same 37/37 result and the existing four CS0067 `BleService.DeviceLost`/`BleService.RssiUpdated` warnings. The raw firmware hash was rechecked and remains unchanged; the seven approved files are ready for a separate local feature commit.

## Deferred work

- Animated/multi-frame image entries remain outside the current adapter scope and must be handled by a future frame-provider/compiler design.
- Non-image element types remain explicit `NotSupportedException` cases.
- No real watch upload or live BLE validation was performed.
- No firmware binary was read, rewritten, extracted, or sent to the device.
