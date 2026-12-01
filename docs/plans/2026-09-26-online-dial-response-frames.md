# Online Dial Response Frame Corrections Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make the pure C# online-dial response parser classify observed non-3-byte frames as `Unknown` instead of throwing, while preserving typed `26 03 04`/`26 03 00` recognition.

**Architecture:** `OnlineDialResponseParser` only classifies bytes; it never sends commands or infers handshake semantics. Any frame that is not the exact 3-byte `26 03 00` or `26 03 04` shape returns `Unknown` with the original bytes. This covers the observed 2-byte `26 02` and 20-byte `26 01` frames without treating them as ACK/finish events.

**Tech Stack:** C#/.NET 8, xUnit; no new dependency.

---

## Evidence

- Historical capture audit `docs/RE_ONLINE_DIAL_CAPTURE_AUDIT_2026-09-26.md` records valid `26 02` (2 bytes) and `26 01` (20 bytes) frames.
- Current `OnlineDialResponseParser.cs` throws for every length other than 3.
- The APK source uses the longer handshake frames; this slice does not model or send the handshake.

## File map

- Modify: `kadran-studio-x/KadranStudio/Protocol/OnlineDialResponseParser.cs`
- Modify: `kadran-studio-x/KadranStudio.Tests/Protocol/OnlineDialResponseParserTests.cs`
- Create: `docs/RE_ONLINE_DIAL_RESPONSE_CORRECTION_2026-09-26.md`
- Include this plan in the feature commit.

## Task 1: Write frame-length regression tests

- [x] **Step 1: Replace the short-frame throw test**

Parse `new byte[] { 0x26, 0x03 }`; assert `Kind == Unknown` and raw bytes are preserved.

- [x] **Step 2: Add a 20-byte handshake-shaped test**

Parse a 20-byte `26 01 00 ... 00` frame; assert `Unknown` and exact raw round-trip.

- [x] **Step 3: Add an empty-frame test**

Parse `ReadOnlyMemory<byte>.Empty`; assert `Unknown` and empty raw data.

- [x] **Step 4: Run red tests**

```powershell
& "C:\Program Files\dotnet\dotnet.exe" test "..\KadranStudio.Tests\KadranStudio.Tests.csproj" --nologo
```

Expected before implementation: the three new length cases fail because the parser throws.

## Task 2: Implement the minimal parser change

- [x] **Step 1: Remove the length exception**

Let `Parse` copy any input length. Only classify when `data.Length == 3` and the first two bytes are `26 03`; map final byte `04` to `SectionReady`, `00` to `Finished`, otherwise `Unknown`.

- [x] **Step 2: Preserve raw bytes for every result**

Always return `data.ToArray()` in `OnlineDialResponse.Raw`.

- [x] **Step 3: Run the full suite**

Expected: all existing typed/unknown tests and the new length tests pass.

## Task 3: Document and verify

- [x] **Step 1: Write the evidence report**

Document observed 2-byte/20-byte frames, the Unknown contract, and the explicit non-goal of handshake implementation.

- [x] **Step 2: Clean, fresh test, and hash**

Run clean and test; confirm `1748504` bytes and SHA-256 `C6A360CD47C1492C30BD38783676A2B4BD41E56482624819E73DC2487912F13D`.

- [x] **Step 3: Stage exactly four files and commit**

Run `git diff --cached --check`; commit as `fix: tolerate variable dial response frames`.

- [x] **Step 4: Post-commit verify**

Run fresh test, `git show --stat`, `git fsck --full --no-reflogs`; do not stage unrelated untracked files.

## Self-review

- No command bytes are generated or sent.
- `26 02` remains classified as informational/unknown; no factory-reset or OTA action is implied.
- Existing 3-byte typed responses remain unchanged.
- The parser remains pure and direction-agnostic.

@1539@