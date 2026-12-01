# C# Compressed Watchface Corrections Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Correct the pure C# watchface parser’s compressed-mode wire contract using the primary APK `Rgb.java` implementation, and add regression tests for per-frame little-endian compressed block lengths.

**Architecture:** Keep `WatchfaceBinaryParser` pure and UI-independent. Compressed output is a sequence of frames; each frame begins with a 4-byte little-endian length followed by that many compressed bytes. The `30 10 width_BE height_BE 01 1b` header is an input to `picDataCompress`, not a wire header. The parser will validate frame lengths and bounds, but will not decode RLE pixels.

**Tech Stack:** C#/.NET 8, `System.Buffers.Binary`, xUnit; no new dependency.

---

## Evidence boundary

Source: `jadx/output/classes5/sources/com/yc/pedometer/dial/Rgb.java`.

- `byteToRgbAarrayInfo` lines 151–159 and 196–203 read a 4-byte value at the current payload cursor for every compressed frame and add `length + 4` to the consumed size.
- `bytes4HLExchangeInt` uses `bytes4ToInt`, which is little-endian.
- `picDataCompress` lines 866–947 reads the temporary `30 10 ...` preheader, emits row data, and finally prepends a 4-byte length using `bytes4HLExchange`; the preheader is not retained in the returned payload.
- This corrects the previous parser assumption that a compressed payload starts with `30 10 ...` and uses a big-endian length.

## File map

- Modify: `kadran-studio-x/KadranStudio/Watchface/WatchfaceBinaryParser.cs`
- Modify: `kadran-studio-x/KadranStudio.Tests/Watchface/WatchfaceBinaryParserTests.cs`
- Modify: `docs/RE_CSHARP_WATCHFACE_PARSER_2026-09-25.md` (correct the evidence boundary)
- Create: `docs/RE_CSHARP_COMPRESSED_WATCHFACE_2026-09-26.md`
- This plan is included in the feature commit.

## Task 1: Write the compressed-wire regression tests

**Files:**
- Modify: `kadran-studio-x/KadranStudio.Tests/Watchface/WatchfaceBinaryParserTests.cs`

- [x] **Step 1: Add a valid compressed fixture helper**

Create an in-memory container with one type-1 entry, `width=2`, `height=2`, `animationCount=1`, and a payload consisting of a 4-byte little-endian length followed by that many bytes. Compute the header CRC after the complete payload is assembled, exactly as in the existing raw fixture helper.

- [x] **Step 2: Add the valid compressed-mode test**

Call `WatchfaceBinaryParser.Parse(data, compressedMode: true)`. Assert the entry is returned, its payload length is `4 + declaredLength`, and the payload bytes equal the complete frame including the little-endian length prefix.

- [x] **Step 3: Add a short-block test**

Set the declared little-endian length larger than the remaining file bytes. Assert `WatchfaceFormatException` with a message containing `compressed watchface block` and the payload offset.

- [x] **Step 4: Add a multi-frame test**

Create `animationCount=2` with two consecutive frames, each `[u32le length][length bytes]`. Assert the parser consumes `4 + len0 + 4 + len1` and exposes one payload range.

- [x] **Step 5: Run the focused/full tests and confirm red**

Run:

```powershell
& "C:\Program Files\dotnet\dotnet.exe" test "..\KadranStudio.Tests\KadranStudio.Tests.csproj" --nologo
```

Expected before implementation: the valid compressed test fails because the current parser requires the old `30 10 ...` preheader; the short/multi-frame tests expose the same wrong size calculation.

## Task 2: Correct the parser’s compressed sizing

**Files:**
- Modify: `kadran-studio-x/KadranStudio/Watchface/WatchfaceBinaryParser.cs`

- [x] **Step 1: Replace preheader validation with per-frame length validation**

In `GetPayloadSize`, keep the compressed type set unchanged. For each frame count (`Math.Max((int)animationCount, 1)`):

```csharp
EnsureRange(cursor, 4, data.Length, "compressed watchface block length");
var blockLength = BinaryPrimitives.ReadUInt32LittleEndian(span.Slice(cursor, 4));
total = checked(total + 4L + blockLength);
cursor = checked(cursor + 4 + checked((int)blockLength));
```

After the loop, ensure `cursor - address` fits `int` and return it. Do not inspect or require `30 10 ...`; that byte sequence belongs to the compressor input only.

- [x] **Step 2: Preserve explicit bounds and overflow errors**

Keep `EnsureRange` for every frame length and use checked arithmetic for frame counts, 4-byte prefixes, and total payload size. Do not silently clamp malformed lengths.

- [x] **Step 3: Run the tests and confirm green**

Run the same `dotnet test` command. Expected: all existing tests plus the new compressed tests pass.

## Task 3: Correct documentation and add an evidence report

**Files:**
- Modify: `docs/RE_CSHARP_WATCHFACE_PARSER_2026-09-25.md`
- Create: `docs/RE_CSHARP_COMPRESSED_WATCHFACE_2026-09-26.md`

- [x] **Step 1: Correct the earlier report**

Replace the claim that compressed wire data begins with `30 10 ...` and that its length is big-endian. State that the preheader is compressor input only, while each wire frame begins with a 4-byte little-endian length.

- [x] **Step 2: Write the new evidence report**

Document source lines, the corrected parser behavior, tests, and the explicit limitation that compressed RLE pixels are not decoded.

## Task 4: Verify, hash, and commit

- [x] **Step 1: Clean build**

```powershell
& "C:\Program Files\dotnet\dotnet.exe" clean "..\KadranStudio.Tests\KadranStudio.Tests.csproj" --nologo
```

Expected: `0 Uyarı`, `0 Hata`.

- [x] **Step 2: Fresh full test**

Run `dotnet test` with the same project path. Record pass/fail/skip counts and existing CS0067 warnings.

- [x] **Step 3: Verify protected firmware hash**

Confirm `firmware/firmware_downloaded.bin` is `1748504` bytes with SHA-256 `C6A360CD47C1492C30BD38783676A2B4BD41E56482624819E73DC2487912F13D`.

- [x] **Step 4: Stage exactly the five approved files and commit**

Run `git diff --cached --check`, then commit as `fix: correct compressed watchface sizing`.

- [x] **Step 5: Post-commit verification**

Confirm `git show --stat`, `git fsck --full --no-reflogs`, zero tracked changes, and a fresh test result. Do not stage any of the 53 pre-existing untracked entries.

## Self-review

- The plan contains no TBD/TODO placeholders.
- The DTO/API does not change; only compressed sizing and tests change.
- The parser remains pure and has no WPF/BLE/filesystem dependency.
- The correction is source-backed and limited to compressed wire interpretation.
