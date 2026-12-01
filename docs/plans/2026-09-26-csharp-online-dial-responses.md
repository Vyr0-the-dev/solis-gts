# C# Online Dial Response Parsing Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a pure C# parser for the deterministic online-dial response constants observed in the primary APK source, without modeling any BLE or filesystem behavior.

**Architecture:** `OnlineDialResponseParser` accepts a notification byte sequence and returns a typed, immutable response. It recognizes only source-backed `26 03 04` (section-ready acknowledgement) and `26 03 00` (finish acknowledgement); all other bytes are explicit unknown responses, not silent success. A later transport adapter may use the result to drive flow control.

**Tech Stack:** C#/.NET 8, xUnit; no new dependency.

---

## Source boundary

- `WriteCommandToBLE.utedayelse()` writes `{0x26, 0x03, 0x00}` as the final online-dial command.
- `sendSectionOnlineDialData` logs waiting for BLE response `260304` at section boundaries; the decompiled notification handler is not fully available, so section-number semantics remain out of scope.
- No response parser will send a packet, wait, retry, or claim that an ACK means the watch applied the dial.

## File map

- Create: `kadran-studio-x/KadranStudio/Protocol/OnlineDialResponseParser.cs`
- Create: `kadran-studio-x/KadranStudio.Tests/Protocol/OnlineDialResponseParserTests.cs`
- Create: `docs/RE_CSHARP_ONLINE_DIAL_RESPONSES_2026-09-26.md`
- Create: this plan

## Task 1: Write response-parser tests first

- [x] **Step 1: Add the section-ready test**

Parse `[0x26, 0x03, 0x04]` and assert the result is `SectionReady` with the original bytes.

- [x] **Step 2: Add the finish test**

Parse `[0x26, 0x03, 0x00]` and assert the result is `Finished`.

- [x] **Step 3: Add unknown/short tests**

Assert an unknown three-byte frame returns `Unknown`; assert fewer than three bytes throws `OnlineDialProtocolException` with the received length.

- [x] **Step 4: Run the test project red**

Run:

```powershell
& "C:\Program Files\dotnet\dotnet.exe" test "..\KadranStudio.Tests\KadranStudio.Tests.csproj" --nologo
```

Expected: compile failure because `OnlineDialResponseParser` and its models do not exist.

## Task 2: Implement the pure parser

- [x] **Step 1: Add immutable response models**

Define `OnlineDialResponseKind { Unknown, SectionReady, Finished }`, `OnlineDialResponse(Kind, ReadOnlyMemory<byte> Raw)`, and `OnlineDialProtocolException`.

- [x] **Step 2: Parse exactly the source-backed frames**

Require three bytes. Return `SectionReady` for `26 03 04`, `Finished` for `26 03 00`, and `Unknown` for every other three-byte value. Copy the input into the immutable result. Do not throw for an unknown opcode.

- [x] **Step 3: Run tests green**

Run the same full test command; all existing tests plus the new response tests must pass.

## Task 3: Document and verify

- [x] **Step 1: Write the evidence report**

Document source lines, the explicit unknown contract, the deliberate omission of ACK/section semantics, test count, and that no BLE command was sent.

- [x] **Step 2: Clean build and fresh test**

Run `dotnet clean` and then `dotnet test`; record counts and existing CS0067 warnings.

- [x] **Step 3: Verify protected firmware hash**

Confirm `1748504` bytes and SHA-256 `C6A360CD47C1492C30BD38783676A2B4BD41E56482624819E73DC2487912F13D`.

- [x] **Step 4: Stage exactly the four approved files and commit**

Run `git diff --cached --check`, then commit as `feat: parse online dial responses`.

- [x] **Step 5: Post-commit verification**

Run a fresh test, `git show --stat`, `git fsck --full --no-reflogs`, and confirm zero tracked changes. Do not stage unrelated untracked files.

## Self-review

- No BLE, filesystem, UI, or firmware dependency is introduced.
- Unknown frames are explicit and lossless.
- The parser does not infer a section number from an ACK.
- All test cases are in-memory and deterministic.
