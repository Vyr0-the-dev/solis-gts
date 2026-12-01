# Online Dial Coordinator Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a pure, hardware-independent coordinator that executes an already-built online-dial packet/flow plan through the existing transport seam, waits only for required `26 03 04` responses, and sends the final `26 03 00` frame.

**Architecture:** The coordinator starts after the official handshake. It never generates or sends `26 02`, never touches `BleService`, and never performs I/O itself. `IOnlineDialTransport` carries packets; a new `IOnlineDialResponseSource` seam supplies notifications. Tests use in-memory recording adapters only.

**Tech Stack:** C#/.NET 8, xUnit; no new dependency.

---

## Files

- Create: `kadran-studio-x/KadranStudio/Protocol/OnlineDialUploadCoordinator.cs`
- Create: `kadran-studio-x/KadranStudio.Tests/Protocol/OnlineDialUploadCoordinatorTests.cs`
- Create: `docs/RE_ONLINE_DIAL_COORDINATOR_2026-09-26.md`
- Include this plan in the feature commit.

## Task 1: Write coordinator contract tests

- [x] **Step 1: Test packet order and ACK waiting**

Use `OnlineDialPacketBuilder.Build` and `OnlineDialFlowPlanner.Plan` with a 4,097-byte dial and `maxCommunicationLength=244`. Queue one `26 03 04` response at the boundary. Assert the recording transport receives all `0x27` packets in section order, then `26 03 00`, and the response source is awaited exactly once.

- [x] **Step 2: Test no handshake generation**

Assert the captured transport bytes contain no `26 02` and no `26 01`; the coordinator begins at the data plan.

- [x] **Step 3: Test transport rejection**

Make the recording transport return `Accepted=false`; assert the coordinator stops with `OnlineDialProtocolException` and does not continue sending later packets.

- [x] **Step 4: Test wrong/missing ACK response**

Return `Unknown` or `Finished` where `SectionReady` is required; assert the coordinator throws and does not send the finish packet.

- [x] **Step 5: Run red tests**

```powershell
& "C:\Program Files\dotnet\dotnet.exe" test "..\KadranStudio.Tests\KadranStudio.Tests.csproj" --nologo
```

Expected before implementation: coordinator/response-source types are missing.

## Task 2: Implement the pure coordinator

- [x] **Step 1: Define the response seam**

```csharp
public interface IOnlineDialResponseSource
{
    ValueTask<OnlineDialResponse> WaitForResponseAsync(
        OnlineDialResponseKind expected,
        CancellationToken cancellationToken = default);
}
```

- [x] **Step 2: Implement `SendAsync`**

Build the packet plan and flow plan, iterate steps in order, call `transport.SendAsync`, stop on rejection, wait only when `ExpectSectionReady` is true, validate the response kind, and send the finish step without waiting for a finish ACK.

- [x] **Step 3: Return explicit counters**

Return sent packet count, awaited ACK count, and whether the finish packet was sent. Do not report device success; the result is a protocol execution result only.

- [x] **Step 4: Run the full suite**

Expected: all existing C# tests and the new coordinator tests pass.

## Task 3: Document and verify

- [x] **Step 1: Write the evidence report**

Document that the coordinator is a dry-run-capable pure module, that handshake `26 02` is intentionally out of scope, and that no real transport is connected.

- [x] **Step 2: Clean, fresh test, and hash**

Run clean/test, confirm 0 failures, and verify the firmware hash remains `C6A360CD47C1492C30BD38783676A2B4BD41E56482624819E73DC2487912F13D`.

- [x] **Step 3: Stage exactly four files and commit**

Run `git diff --cached --check`; commit as `feat: add online dial coordinator`.

- [x] **Step 4: Post-commit verify**

Run a fresh test, `git show --stat`, and `git fsck --full --no-reflogs`. Do not stage unrelated untracked files.

## Self-review

- No handshake bytes are generated.
- No BLE/WinRT/Bleak dependency is introduced.
- The coordinator cannot claim device acceptance.
- Existing packet/flow/response behavior remains unchanged.
