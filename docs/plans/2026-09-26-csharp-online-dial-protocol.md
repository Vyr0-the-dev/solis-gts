# C# Online Dial Protocol Framing Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Implement a pure, UI-independent C# builder for the APK’s deterministic online-dial packet framing over the future BLE transport.

**Architecture:** The builder only models bytes and section ordering. It does not open a radio, wait for `260304`, sleep every ten sections, or send the final command. A later platform transport adapter will send the returned packets. The wire contract comes from `WriteCommandToBLE.sendOnlineDialData` and `sendSectionOnlineDialData`.

**Tech Stack:** C#/.NET 8, immutable records, xUnit; no Bluetooth dependency and no new package.

---

## Source contract

Source: `jadx/output/classes5/sources/com/yc/pedometer/sdk/WriteCommandToBLE.java`.

- `sendOnlineDialData(byte[])` starts at section `0`.
- `chunk = maxCommunicationLength - 3`; when that is `< 1`, the APK uses a fallback chunk of `240`.
- Each data packet is `0x27`, section high byte, section low byte, then the payload chunk.
- If the dial length is exactly divisible by the chunk size, only full sections `0..N-1` are sent, then the finish command `26 03 00`.
- If a remainder exists, the final partial `0x27` packet has the next section number, followed by `26 03 00`.
- The APK’s `260304` waits and ten-section delays are runtime flow control, not deterministic framing, so they are deliberately out of this module.

## File map

- Create: `kadran-studio-x/KadranStudio/Protocol/OnlineDialPacketBuilder.cs`
- Create: `kadran-studio-x/KadranStudio.Tests/Protocol/OnlineDialPacketBuilderTests.cs`
- Create: `docs/RE_CSHARP_ONLINE_DIAL_PROTOCOL_2026-09-26.md`
- This plan is included in the feature commit.

## Task 1: Write framing tests first

- [x] **Step 1: Add exact-multiple test**

Use `maxCommunicationLength=8` (chunk `5`) and a 10-byte dial. Assert two packets, sections `0x0000` and `0x0001`, prefixes `27`, payload chunks `5` bytes each, and finish packet `26 03 00`.

- [x] **Step 2: Add remainder test**

Use a 12-byte dial with the same settings. Assert two full packets plus a third partial packet with section `0x0002` and two payload bytes, then the finish packet.

- [x] **Step 3: Add fallback test**

Pass `maxCommunicationLength=3` and assert the effective chunk is `240` (effective packet capacity `243`). Do not allocate a huge payload just to test the fallback; assert the plan’s `PayloadChunkSize` and use a small dial.

- [x] **Step 4: Add empty/validation tests**

Assert an empty dial produces no data packets and one finish packet. Assert a negative communication length is rejected with `ArgumentOutOfRangeException`.

- [x] **Step 5: Run tests red**

Run the test project. Expected failure is missing `KadranStudio.Protocol.OnlineDialPacketBuilder` and its result type.

## Task 2: Implement the pure builder

- [x] **Step 1: Add immutable plan model**

`OnlineDialPacketPlan` exposes `MaxCommunicationLength`, `PayloadChunkSize`, `DataPackets`, and `FinishPacket`. Copy input into owned byte arrays; do not retain caller memory.

- [x] **Step 2: Validate communication length and calculate chunk**

Use the APK fallback: `var chunk = maxCommunicationLength - 3; if (chunk < 1) chunk = 240;`. Reject negative input before applying fallback.

- [x] **Step 3: Build 0-based sections**

For each full chunk, allocate `3 + chunkLength`, write `0x27`, write `(section >> 8) & 0xff`, write `section & 0xff`, then copy payload bytes. Add one partial packet only when the input remainder is non-zero.

- [x] **Step 4: Add the finish packet**

Return `ReadOnlyMemory<byte>([0x26, 0x03, 0x00])`. Do not send or write it.

- [x] **Step 5: Run tests green**

Run the full test project and confirm all existing tests plus the new framing tests pass.

## Task 3: Evidence report and verification

- [x] **Step 1: Write the report**

Document the APK source lines, exact/remainder behavior, fallback, explicit omission of BLE waits, and test result.

- [x] **Step 2: Clean build and fresh test**

Run `dotnet clean` and then `dotnet test`; record pass/fail/skip counts and existing CS0067 warnings.

- [x] **Step 3: Verify firmware hash and Git scope**

Confirm the protected firmware hash and stage only the two production/test files, report, and this plan.

- [x] **Step 4: Commit and post-verify**

Commit as `feat: add online dial packet framing`, run `git show --stat`, `git fsck`, and a fresh test. Do not stage unrelated untracked files.

## Self-review

- No placeholder or future-interface requirements remain.
- The module has no WPF, BLE, filesystem, or firmware dependency.
- The finish command is modeled as data, never executed.
- Section numbering and exact-multiple behavior match the APK source.
