# Online Dial Flow Corrections Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Remove the confirmed trailing-partial ACK deadlock from the C# online-dial flow planner and lock the behavior with source/capture-backed regression tests.

**Architecture:** Keep the pure `OnlineDialPacketPlan`/`OnlineDialFlowPlan` modules UI-independent. The planner must follow the APK’s final-partial early return: a trailing partial data packet is sent, but never generates an `ExpectSectionReady` wait. Full packets before the trailing partial retain the 4096-byte boundary rule. This slice does not add BLE writes, handshake phases, retries, or delays.

**Tech Stack:** C#/.NET 8, xUnit; no new dependency.

---

## Evidence

- APK `WriteCommandToBLE.sendSectionOnlineDialData()` handles `r13 >= r4` (trailing partial) with an early return before the boundary wait.
- Historical capture audit `docs/RE_ONLINE_DIAL_CAPTURE_AUDIT_2026-09-26.md` confirms the final packet of the official upload was 240 bytes and had no trailing ACK.
- Current planner `OnlineDialFlowPlanner.cs:31-34` applies the boundary rule to every data packet.

## File map

- Modify: `kadran-studio-x/KadranStudio/Protocol/OnlineDialFlowPlanner.cs`
- Modify: `kadran-studio-x/KadranStudio.Tests/Protocol/OnlineDialFlowPlannerTests.cs`
- Modify: `docs/RE_CSHARP_ONLINE_DIAL_FLOW_2026-09-26.md`
- Create: `docs/RE_ONLINE_DIAL_FLOW_CORRECTION_2026-09-26.md`
- Include this plan in the feature commit.

## Task 1: Write the regression tests

- [x] **Step 1: Change the boundary test to require no wait on a trailing partial packet**

Use `OnlineDialPacketBuilder.Build(new byte[4097], 103)` (chunk 100, sections 0..40, section 40 is partial). Assert no data step has `ExpectSectionReady`; the final data step must be section 40 and the finish step must follow it.

- [x] **Step 2: Add a full-packet boundary test before a trailing partial**

Use `new byte[4197]`, max communication length 103 (chunk 100). Assert the only ready step is full section 40, the final partial section 41 has no wait, and the finish step is last.

- [x] **Step 3: Add an exact-multiple regression**

Use `new byte[4096]`, max communication length 103. Assert section 40 is full, its boundary wait is retained, and no artificial partial step is created.

- [x] **Step 4: Run red tests**

```powershell
& "C:\Program Files\dotnet\dotnet.exe" test "..\KadranStudio.Tests\KadranStudio.Tests.csproj" --nologo
```

Expected before the fix: trailing-partial tests fail because the planner marks the final packet ready.

## Task 2: Implement the minimal planner fix

- [x] **Step 1: Detect a trailing partial data packet**

Before computing `ExpectSectionReady`, set `isTrailingPartial = section == DataPackets.Count - 1 && packet.Length - HeaderSize < packetPlan.PayloadChunkSize`.

- [x] **Step 2: Suppress only the trailing wait**

Keep cumulative payload and boundary calculations unchanged, but use `expectSectionReady = !isTrailingPartial && boundary > previousBoundary`.

- [x] **Step 3: Run the full test suite**

Expected: all tests pass, including the previous small-transfer, empty-input, and exact-multiple cases.

## Task 3: Correct the flow evidence report

- [x] **Step 1: Update the source contract**

State that the APK early-returns for the trailing partial section; the C# planner now matches that rule.

- [x] **Step 2: Record the regression evidence**

Document the 4097/4197/4096 cases and the observed 241-byte official capture. Keep the C# classes explicitly orphaned and the ACK channel observation (`33F2`) as capture evidence, not as an implemented transport.

## Task 4: Verify and commit

- [x] **Step 1: Clean and run the full test suite**

Run `dotnet clean` followed by `dotnet test`; record pass/fail/skip counts and existing CS0067 warnings.

- [x] **Step 2: Verify firmware hash**

Confirm `1748504` bytes and SHA-256 `C6A360CD47C1492C30BD38783676A2B4BD41E56482624819E73DC2487912F13D`.

- [x] **Step 3: Stage exactly the five files, run `git diff --cached --check`, and commit**

Commit message: `fix: avoid trailing dial ack wait`.

- [x] **Step 4: Post-commit verify**

Run a fresh test, `git show --stat`, `git fsck --full --no-reflogs`, and confirm no unrelated untracked files are staged.

## Self-review

- No handshake, BLE, retry, delay, or response-parser behavior is silently added.
- The fix is limited to the confirmed trailing-partial rule.
- The existing divergent test is replaced with a correct regression expectation.
- No device acceptance claim is made.

@1539@