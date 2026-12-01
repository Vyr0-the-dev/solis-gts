# RealSil Subfile Inspector Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [x]`) syntax for tracking.

**Goal:** Add a pure, read-only C# inspector that reports the known RealSil subfile layout, metadata, and safe data ranges without writing firmware data to disk.

**Architecture:** Build the inspector beside the existing `RealSilPackReader` under `KadranStudio/Firmware/RealSil`. The inspector consumes the real pack bytes, delegates structural parsing to `RealSilPackReader`, and returns descriptors/ranges only; it does not own a file writer, BLE transport, or UI. Unknown auth, CRC/SHA, and post-DFU payload semantics remain explicit labels rather than inferred names.

**Tech Stack:** Existing .NET 8 WPF project, `System.Buffers.Binary`, existing xUnit test project, no new dependencies.

---

## Scope and safety constraints

- Read `firmware/firmware_downloaded.bin` only; never write or extract it.
- Do not modify WPF UI, BLE, upload, Rust, deprecated Tauri, firmware binaries, backup, archives, JADX, or platform-tools.
- Do not add a file-output API or CLI in this slice.
- Use the existing `RealSilPackReader` as the single structural parser; do not duplicate its pack/record/TLV parsing logic.
- Keep code compatible with the current reconstructed `main` repository and local identity already configured.

## Source-backed layout exposed by the inspector

For each subfile, expose these relative ranges:

```text
MP header       offset 0    length 512
Auth/header     offset 512  length 304
DFU header      offset 816  length 12
Post-DFU data   offset 828  length recordSize - 828
```

The last range is named `PostDfuData`, not `Image`, because its full payload semantics are not proven. For the repository artifact, all ten subfiles have `recordSize >= 828`, including legacy bit 21.

## Public API

Create `RealSilSubfileInspectorModels.cs`:

```csharp
namespace KadranStudio.Firmware.RealSil;

public sealed record RealSilSubfileRange(
    string Name,
    long FileOffset,
    int Length,
    string Description);

public sealed record RealSilSubfileDescriptor(
    int Bit,
    string ManifestName,
    string? PartNumber,
    uint DownloadAddress,
    long FileOffset,
    int RecordSize,
    bool UsesAlternateMpHeader,
    IReadOnlyList<RealSilSubfileRange> Ranges,
    IReadOnlyList<string> UnresolvedFields);
```

Create `RealSilSubfileInspector.cs`:

```csharp
namespace KadranStudio.Firmware.RealSil;

public static class RealSilSubfileInspector
{
    public static IReadOnlyList<RealSilSubfileDescriptor> Inspect(
        ReadOnlySpan<byte> firmware);
}
```

`Inspect` must not expose a writable stream or output path. It may return offsets and lengths only. `UnresolvedFields` must include stable string values:

```text
AuthHeaderSemantics
DfuHeaderCrcAndSha
PostDfuDataMeaning
BankSelection
```

The existing parser’s `UsesAlternateMpHeader` and manifest metadata must be carried through unchanged.

## File map

- Create: `kadran-studio-x/KadranStudio/Firmware/RealSil/RealSilSubfileInspectorModels.cs`
- Create: `kadran-studio-x/KadranStudio/Firmware/RealSil/RealSilSubfileInspector.cs`
- Create: `kadran-studio-x/KadranStudio.Tests/Firmware/RealSilSubfileInspectorTests.cs`
- Create after verification: `docs/RE_REALSIL_SUBFILE_INSPECTOR_2026-09-25.md`

### Task 1: Write failing inspector tests

**Files:**
- Create: `kadran-studio-x/KadranStudio.Tests/Firmware/RealSilSubfileInspectorTests.cs`

- [x] **Step 1: Reuse the read-only firmware fixture loader**

Use the same upward search used by `RealSilPackReaderTests`:

```csharp
private static byte[] LoadFirmware()
{
    var directory = new DirectoryInfo(AppContext.BaseDirectory);
    while (directory is not null)
    {
        var path = Path.Combine(directory.FullName, "firmware", "firmware_downloaded.bin");
        if (File.Exists(path))
            return File.ReadAllBytes(path);
        directory = directory.Parent;
    }

    throw new FileNotFoundException("Could not locate firmware/firmware_downloaded.bin");
}
```

- [x] **Step 2: Add the known-artifact descriptor test**

```csharp
[Fact]
public void Inspect_KnownFirmware_ReturnsTenDescriptors()
{
    var descriptors = RealSilSubfileInspector.Inspect(LoadFirmware());

    Assert.Equal(10, descriptors.Count);
    Assert.Equal("fsbl_bank0_MP-v2.0.323.fb8a7269_resign-68734abba9bf3a740b3942f74124024c.bin", descriptors[0].ManifestName);
    Assert.Equal("platform_ext_image_MP-v2.0.22.a25bdb1b_resign-95a7198d2fbbc4332c531f6e41412239.bin", descriptors[9].ManifestName);
}
```

- [x] **Step 3: Add exact first-subfile range assertions**

```csharp
[Fact]
public void Inspect_FirstSubfile_ExposesKnownContiguousRanges()
{
    var first = RealSilSubfileInspector.Inspect(LoadFirmware())[0];

    Assert.Equal(192L, first.FileOffset);
    Assert.Equal(0x02055000u, first.DownloadAddress);
    Assert.Equal(3584, first.RecordSize);
    Assert.Equal(4, first.Ranges.Count);
    Assert.Equal(512, Range(first, "MP header").Length);
    Assert.Equal(704, Range(first, "Auth/header").FileOffset);
    Assert.Equal(1008, Range(first, "DFU header").FileOffset);
    Assert.Equal(1020, Range(first, "Post-DFU data").FileOffset);
    Assert.Equal(2756, Range(first, "Post-DFU data").Length);
}

private static RealSilSubfileRange Range(RealSilSubfileDescriptor descriptor, string name)
    => Assert.Single(descriptor.Ranges, range => range.Name == name);
```

- [x] **Step 4: Add range safety and legacy tests**

```csharp
[Fact]
public void Inspect_AllDescriptors_StayWithinTheirSubfileBounds()
{
    var descriptors = RealSilSubfileInspector.Inspect(LoadFirmware());
    Assert.All(descriptors, descriptor =>
    {
        var end = descriptor.FileOffset + descriptor.RecordSize;
        Assert.All(descriptor.Ranges, range =>
        {
            Assert.True(range.FileOffset >= descriptor.FileOffset);
            Assert.True(range.FileOffset + range.Length <= end);
        });
    });
}

[Fact]
public void Inspect_Bit21_RetainsLegacyAndUnresolvedMetadata()
{
    var bit21 = RealSilSubfileInspector.Inspect(LoadFirmware()).Single(item => item.Bit == 21);

    Assert.True(bit21.UsesAlternateMpHeader);
    Assert.Contains("AuthHeaderSemantics", bit21.UnresolvedFields);
    Assert.Contains("PostDfuDataMeaning", bit21.UnresolvedFields);
}
```

- [x] **Step 5: Add malformed-input and no-output API tests**

Assert that a short/invalid pack still throws `FormatException` from the underlying parser. Keep the public API test limited to returned descriptors; do not add a test-only file writer or output path.

- [x] **Step 6: Run the red test build**

From `kadran-studio-x/KadranStudio`:

```powershell
& 'C:\Program Files\dotnet\dotnet.exe' test '..\KadranStudio.Tests\KadranStudio.Tests.csproj' --nologo
```

Expected: the new tests fail to compile because `RealSilSubfileInspector` and its models do not exist. Do not change existing RealSil parser tests to hide the failure.

### Task 2: Implement the range-only inspector

**Files:**
- Create: `kadran-studio-x/KadranStudio/Firmware/RealSil/RealSilSubfileInspectorModels.cs`
- Create: `kadran-studio-x/KadranStudio/Firmware/RealSil/RealSilSubfileInspector.cs`

- [x] **Step 1: Delegate parsing to `RealSilPackReader`**

Implement:

```csharp
var pack = RealSilPackReader.Parse(firmware);
```

Do not re-read or duplicate pack header, record, MP, or manifest parsing.

- [x] **Step 2: Validate the fixed structural minimum**

For each subfile, convert `uint RecordSize` to `int` with `checked`; require `recordSize >= 828` and `recordSize <= int.MaxValue`, otherwise throw `FormatException` with the bit and record size. Use `checked` arithmetic for absolute range ends.

- [x] **Step 3: Build four immutable ranges**

Construct exactly these ranges in this order:

```text
MP header       FileOffset + 0    Length 512
Auth/header     FileOffset + 512  Length 304
DFU header      FileOffset + 816  Length 12
Post-DFU data   FileOffset + 828  Length RecordSize - 828
```

Use `long` for absolute file offsets and `int` for lengths. Do not label the last range as an image until its semantics are independently proven.

- [x] **Step 4: Carry metadata and explicit unknowns**

Copy `ManifestName`, `PartNumber`, `DownloadAddress`, `FileOffset`, `RecordSize`, and `UsesAlternateMpHeader` from the existing pack model. Add the four stable unresolved labels without attempting auth, CRC/SHA, bank, or payload decoding.

- [x] **Step 5: Run the focused tests**

Run the full C# test project. Expected: the inspector tests and all existing RealSil/WPF tests pass with zero failures. Report warnings separately.

### Task 3: Document and verify the read-only slice

**Files:**
- Create: `docs/RE_REALSIL_SUBFILE_INSPECTOR_2026-09-25.md`

- [x] **Step 1: Document the exposed range model**

Cite `RealSilPackReader`, the RealSil APK source paths, the four range offsets, and the unresolved semantic labels. Explicitly state that the inspector returns offsets/lengths only and never writes extracted bytes.

- [x] **Step 2: Run clean verification**

```powershell
& 'C:\Program Files\dotnet\dotnet.exe' clean '..\KadranStudio.Tests\KadranStudio.Tests.csproj' --nologo
& 'C:\Program Files\dotnet\dotnet.exe' test '..\KadranStudio.Tests\KadranStudio.Tests.csproj' --nologo
```

Expected: all tests pass; existing CS0067 warnings may remain.

- [x] **Step 3: Verify no firmware or BLE changes**

Check the firmware size/SHA-256 and run `git diff --check`. No live BLE command is part of this slice.

- [x] **Step 4: Commit the completed inspector slice**

```powershell
& git add -- 'kadran-studio-x/KadranStudio/Firmware/RealSil/RealSilSubfileInspectorModels.cs' 'kadran-studio-x/KadranStudio/Firmware/RealSil/RealSilSubfileInspector.cs' 'kadran-studio-x/KadranStudio.Tests/Firmware/RealSilSubfileInspectorTests.cs' 'docs/RE_REALSIL_SUBFILE_INSPECTOR_2026-09-25.md'
& git commit -m 'feat: add RealSil subfile inspector'
```

Do not stage unrelated untracked research/generated files.

## Definition of done

- Ten known subfiles produce ten read-only descriptors.
- Exact MP/auth/DFU/post-DFU ranges are exposed without copying or writing payload bytes.
- Legacy bit21 and unresolved semantics remain explicit.
- Malformed input remains deterministic.
- All C# tests pass.
- No BLE, firmware, WPF UI, Rust, Tauri, or protected artifact changes.
- Inspector implementation and report are committed separately from the metadata reconstruction.
