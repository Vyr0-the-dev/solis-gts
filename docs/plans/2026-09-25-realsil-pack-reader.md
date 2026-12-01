# RealSil Pack Reader Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a read-only .NET 8 parser for the source-backed RealSil multi-pack firmware container, with regression tests against the repository’s real firmware artifact.

**Architecture:** Keep the first slice inside the active WPF project as a pure, dependency-free module under `KadranStudio/Firmware/RealSil`; do not change UI, BLE, export, Rust, firmware binaries, or deprecated Tauri code. The parser returns a validated object graph containing the pack header, enabled subfiles, MP TLVs, DFU-header bytes, and the UTF-16LE filename-plus-512-byte-header manifest. Unknown or legacy values remain explicit and are never guessed.

**Tech Stack:** C#/.NET 8, `System.Buffers.Binary`, existing xUnit 2.4.2 test project, no new NuGet dependencies.

---

## Scope and safety constraints

- Read `firmware/firmware_downloaded.bin` only; never write, move, extract over, or modify it.
- Do not touch `firmware/`, `backup/`, `archives/`, `jadx/`, `platform-tools/`, `venv/`, `kadran-studio-x/src/`, or `kadran-studio-x/src-tauri/`.
- Do not add a BLE adapter, upload command, DFU command, or transport code in this slice.
- Do not change `KadranStudio.csproj`; the SDK-style project already includes new `.cs` files automatically.
- Preserve the damaged `.git` metadata; do not attempt repair or destructive Git operations in this slice.

## Source-backed facts encoded by the parser

- Pack signature: little-endian `0x4D47`.
- Pack header: 40 bytes total; bytes 0–1 are the signature, 2–5 the size field, 6–37 a separate 32-byte header extension, and 38–39 options. The RealSil `f/a.e()` implementation reads the enabled-subfile indicator as the next 32 bytes, at file offset `40`; records begin at `72`.
- Options observed as `0x0B43`: pack version `3`, target IC type `11`.
- Enabled subfile bits for the repository artifact: `3,5,6,7,8,9,10,17,18,21`.
- Subfile records are 12 bytes each; records begin at offset `72`; subfile data begins at `72 + recordCount * 12`.
- Each subfile starts with a 512-byte MP header. TLV wire format is `u16 little-endian type + u8 length + value`; the RealSil parser treats an all-zero or all-`0xFF` remainder as padding.
- Normal subfiles have a DFU header at subfile offset `816` (`512 + 304` auth bytes).
- Standard MP metadata uses TLVs 1/2/3/4/17/18/19/20/21/22; bit 21 in this artifact is an alternate/legacy header with TLV4, TLV17=255, and TLV254.
- The post-subfile tail is a UTF-16LE manifest of filename + 512-byte MP-header entries. The known artifact contains an 88-byte opaque binary prefix before the sixth filename entry; the parser must preserve that prefix without assigning semantics. Each 512-byte manifest header equals the corresponding subfile MP header.

## File map

- Create: `kadran-studio-x/KadranStudio/Firmware/RealSil/RealSilPackModels.cs` — immutable result records and typed MP metadata.
- Create: `kadran-studio-x/KadranStudio/Firmware/RealSil/RealSilPackReader.cs` — pure parser and validation, no file-system or UI dependencies.
- Create: `kadran-studio-x/KadranStudio.Tests/Firmware/RealSilPackReaderTests.cs` — xUnit tests and read-only fixture loader.
- Create after verification: `docs/RE_REALSIL_PACK_2026-09-25.md` — concise evidence report citing the APK source paths and test results.

The public API for the first slice is intentionally concrete and small:

```csharp
namespace KadranStudio.Firmware.RealSil;

public sealed record RealSilPack(
    int TotalLength,
    long SubfileDataLength,
    long ManifestLength,
    RealSilPackHeader Header,
    IReadOnlyList<RealSilSubfile> Subfiles,
    IReadOnlyList<RealSilManifestEntry> Manifest);

public sealed record RealSilPackHeader(
    ushort Signature,
    uint SizeField,
    ReadOnlyMemory<byte> HeaderExtension,
    ReadOnlyMemory<byte> Indicator,
    ushort Options,
    byte PackVersion,
    byte TargetIcType,
    IReadOnlyList<int> EnabledBits);

public sealed record RealSilManifestEntry(
    string FileName,
    ReadOnlyMemory<byte> OpaquePrefix,
    ReadOnlyMemory<byte> MpHeader);

public sealed record RealSilTlv(
    ushort Type,
    int Offset,
    byte Length,
    ReadOnlyMemory<byte> Value);

public sealed record RealSilSubfile(
    int Bit,
    uint DownloadAddress,
    uint RecordSize,
    long FileOffset,
    uint BankBlockSize,
    ReadOnlyMemory<byte> MpHeader,
    IReadOnlyList<RealSilTlv> Tlvs,
    IReadOnlyList<RealSilTlv> UnknownTlvs,
    string? PartNumber,
    ushort? BinId,
    ushort? BinVersion,
    int? MpDataLength,
    int? OtaVersion,
    int? ImageId,
    uint? FlashAddress,
    int? MpImageSize,
    ushort? SecureVersion,
    uint? ImageVersion,
    bool UsesAlternateMpHeader,
    int DfuHeaderOffset,
    ReadOnlyMemory<byte> DfuHeader,
    string? ManifestName,
    ReadOnlyMemory<byte> ManifestPrefix,
    ReadOnlyMemory<byte> ManifestMpHeader);

public static class RealSilPackReader
{
    public static RealSilPack Parse(ReadOnlySpan<byte> data);
}
```

`Parse` throws `FormatException` for a bad signature, truncated required regions, an empty enabled set for this pack version, or a manifest that does not correspond one-to-one with the subfiles. Unknown TLVs are data, not errors.

### Task 1: Add failing characterization tests

**Files:**
- Create: `kadran-studio-x/KadranStudio.Tests/Firmware/RealSilPackReaderTests.cs`

- [x] **Step 1: Add a read-only fixture loader**

Use a helper that walks upward from `AppContext.BaseDirectory` until it finds `firmware/firmware_downloaded.bin`. Fail with a clear assertion if the artifact is absent; do not copy the artifact into the test project.

```csharp
using KadranStudio.Firmware.RealSil;
using Xunit;

namespace KadranStudio.Tests.Firmware;

public sealed class RealSilPackReaderTests
{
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
}
```

- [x] **Step 2: Add the known-artifact characterization test**

Add the following methods inside `RealSilPackReaderTests` (the helper code above establishes the class and namespace):

```csharp
[Fact]
public void Parse_KnownFirmware_ReturnsTenSubfilesAndManifest()
{
    var pack = RealSilPackReader.Parse(LoadFirmware());

    Assert.Equal((ushort)0x4D47, pack.Header.Signature);
    Assert.Equal((byte)3, pack.Header.PackVersion);
    Assert.Equal((byte)11, pack.Header.TargetIcType);
    Assert.Equal(new[] { 3, 5, 6, 7, 8, 9, 10, 17, 18, 21 }, pack.Header.EnabledBits);
    Assert.Equal(10, pack.Subfiles.Count);
    Assert.Equal(10, pack.Manifest.Count);
    Assert.Equal(1_748_504, pack.TotalLength);
    Assert.Equal(1_741_812L, pack.SubfileDataLength);
    Assert.Equal(6_692L, pack.ManifestLength);
}
```

- [x] **Step 3: Add exact metadata and ordering assertions**

Use the known names and values from the artifact:

```csharp
[Fact]
public void Parse_KnownFirmware_PreservesSubfileMetadataAndManifestOrder()
{
    var pack = RealSilPackReader.Parse(LoadFirmware());

    Assert.Equal("fsbl_bank0_MP-v2.0.323.fb8a7269_resign-68734abba9bf3a740b3942f74124024c.bin", pack.Subfiles[0].ManifestName);
    Assert.Equal("platform_ext_image_MP-v2.0.22.a25bdb1b_resign-95a7198d2fbbc4332c531f6e41412239.bin", pack.Subfiles[9].ManifestName);
    Assert.Equal("RTL8773E", pack.Subfiles[0].PartNumber);
    Assert.Equal(0x2791, pack.Subfiles[0].ImageId!.Value);
    Assert.Equal(3584u, pack.Subfiles[0].RecordSize);
    Assert.Equal(3072, pack.Subfiles[0].MpDataLength!.Value);
    Assert.Equal(816, pack.Subfiles[0].DfuHeaderOffset);
    Assert.Equal((byte)11, pack.Subfiles[0].DfuHeader.Span[2]);
}
```

- [x] **Step 4: Add the invariant and equality tests**

```csharp
[Fact]
public void EverySubfile_UsesObservedRecordSizeRelation()
{
    var pack = RealSilPackReader.Parse(LoadFirmware());
    Assert.All(pack.Subfiles, subfile =>
        Assert.Equal((uint)(512 + subfile.MpDataLength!.Value), subfile.RecordSize));
}

[Fact]
public void ManifestHeaderBytes_MatchSubfileMpHeaders()
{
    var pack = RealSilPackReader.Parse(LoadFirmware());
    Assert.All(pack.Subfiles, subfile =>
        Assert.Equal(subfile.MpHeader.ToArray(), subfile.ManifestMpHeader.ToArray()));
}
```

- [x] **Step 5: Add the legacy and malformed-input tests**

Cover these exact behaviors:

- bit 21 parses successfully as `UsesAlternateMpHeader = true`, `OtaVersion = 255`, `MpDataLength = 29980`, and `RecordSize = 30492`;
- a bad signature throws `FormatException`;
- a truncated record table throws `FormatException`;
- a truncated MP header/DFU region throws `FormatException`;
- an indicator with no enabled bits throws `FormatException` for this pack version;
- a manifest entry count/order mismatch throws `FormatException`;
- an unknown TLV is retained in `UnknownTlvs` rather than guessed or discarded.

- [x] **Step 6: Run the new tests before implementation**

Run from `kadran-studio-x/KadranStudio`:

```powershell
& 'C:\Program Files\dotnet\dotnet.exe' test '..\KadranStudio.Tests\KadranStudio.Tests.csproj' --nologo
```

Expected: the new test assembly fails to compile because `RealSilPackReader` and the model types do not exist yet. Existing tests must not be edited to hide this failure.

### Task 2: Implement the model types and pure parser

**Files:**
- Create: `kadran-studio-x/KadranStudio/Firmware/RealSil/RealSilPackModels.cs`
- Create: `kadran-studio-x/KadranStudio/Firmware/RealSil/RealSilPackReader.cs`

- [x] **Step 1: Add bounds-safe little-endian readers**

Use `BinaryPrimitives.ReadUInt16LittleEndian` and `ReadUInt32LittleEndian`; reject a range before every read. Do not use unsafe code or platform-specific APIs.

- [x] **Step 2: Parse and validate the 40-byte pack header**

Implement `ParseHeader(ReadOnlySpan<byte>)` with these checks:

- total length is at least 40 bytes;
- signature is `0x4D47`;
- preserve the 32-byte header extension at offset `6`;
- read the 32-byte subfile indicator at offset `40` and derive enabled bits from it;
- options low nibble is the pack version;
- options high byte is the target IC type;
- enabled bits are collected from indicator bytes using bit 0 as the first subfile bit;
- enabled-bit count must be non-zero for this pack version;
- record table must fit within the file.

- [x] **Step 3: Parse the 12-byte subfile records**

For each enabled bit, read `downloadAddress` and `size` as little-endian values from the record; preserve the four reserved bytes as raw bytes. Compute sequential file offsets from `dataStart`. Reject a record that extends beyond the input.

- [x] **Step 4: Parse each 512-byte MP header and TLVs**

Implement a bounded TLV loop over the first 512 bytes:

```text
type = UInt16LittleEndian(offset)
length = byte(offset + 2)
value = bytes[offset + 3 .. offset + 3 + length]
```

Stop at an all-zero or all-`0xFF` remainder; throw `FormatException` when a non-zero TLV header or value is truncated. Preserve every complete unrecognized TLV in `UnknownTlvs`, and expose recognized fields through typed nullable properties. Recognize at least types 1, 2, 3, 4, 17, 18, 19, 20, 21, 22, and preserve all other types in `UnknownTlvs`.

- [x] **Step 5: Parse the standard DFU header offset**

For a normal subfile, read 12 bytes at `subfileOffset + 816` after checking the range. Expose the raw header and the observed IC byte at offset 2. Do not invent CRC/SHA semantics or parse the 304-byte auth area.

- [x] **Step 6: Parse the manifest and enforce correspondence**

Starting at the first byte after the final subfile, scan for aligned UTF-16LE manifest entries of the form `|` + filename + `:` + exactly 512 bytes. Preserve any bytes before a marker as `OpaquePrefix`; the known artifact has an 88-byte opaque prefix before its sixth filename entry. Require:

- the manifest ends exactly at EOF;
- entry count equals subfile count;
- filenames are non-empty and valid UTF-16 strings;
- each manifest MP header equals the corresponding subfile MP header byte-for-byte.

Return filename and copied header bytes in the subfile result.

- [x] **Step 7: Run the focused tests**

Run the same `dotnet test` command as Task 1. Expected: all existing tests and all new parser tests pass, with zero failures. Warnings must be reported separately from test failures.

### Task 3: Refactor for explicit legacy/unknown behavior

**Files:**
- Modify: `kadran-studio-x/KadranStudio/Firmware/RealSil/RealSilPackModels.cs`
- Modify: `kadran-studio-x/KadranStudio/Firmware/RealSil/RealSilPackReader.cs`
- Modify: `kadran-studio-x/KadranStudio.Tests/Firmware/RealSilPackReaderTests.cs`

- [x] **Step 1: Make legacy state explicit**

Use the explicit `UsesAlternateMpHeader` boolean and nullable fields for fields absent in bit 21. Never populate standard image ID/version fields with guessed values.

- [x] **Step 2: Add one test proving unknown TLV preservation**

Create a minimal synthetic MP header containing an unrecognized type and assert its type, offset, and bytes are returned in `UnknownTlvs`. This avoids coupling the parser to one firmware artifact.

- [x] **Step 3: Run the complete C# test project again**

Expected: no failures; the pre-existing three test classes plus the new RealSil tests pass.

### Task 4: Record evidence and verify the slice

**Files:**
- Create: `docs/RE_REALSIL_PACK_2026-09-25.md`

- [x] **Step 1: Document source citations**

Record the exact JADX sources for the pack header, records, MP TLVs, DFU headers, and manifest equivalence. Clearly label the 304-byte auth region, bit21 semantics, final CPU core, and any CRC/SHA interpretation as unresolved rather than filling gaps with guesses.

- [x] **Step 2: Run build and tests from a clean output**

From `kadran-studio-x/KadranStudio`:

```powershell
& 'C:\Program Files\dotnet\dotnet.exe' clean '..\KadranStudio.Tests\KadranStudio.Tests.csproj' --nologo
& 'C:\Program Files\dotnet\dotnet.exe' test '..\KadranStudio.Tests\KadranStudio.Tests.csproj' --nologo
```

Record the exact pass/fail/warning counts. Do not claim a clean build if the command reports errors.

- [x] **Step 3: Verify protected artifacts are unchanged**

Compare the firmware SHA-256 and size against the already recorded values:

```text
firmware/firmware_downloaded.bin
size: 1748504
SHA-256: C6A360CD47C1492C30BD38783676A2B4BD41E56482624819E73DC2487912F13D
```

No Git commit is attempted because the repository’s `.git/objects` directory is missing; preserve the changes as a local, reviewable diff.

## Definition of done

- The real firmware parses into ten typed subfiles and ten manifest entries.
- Standard and bit21 legacy behavior are represented without invented semantics.
- Manifest headers match subfile MP headers byte-for-byte.
- Malformed/truncated inputs fail with deterministic `FormatException` messages.
- Existing C# tests remain green.
- No WPF UI, BLE, Rust, Tauri, firmware, or protected artifact is changed.
- `docs/RE_REALSIL_PACK_2026-09-25.md` records evidence and unresolved questions.
