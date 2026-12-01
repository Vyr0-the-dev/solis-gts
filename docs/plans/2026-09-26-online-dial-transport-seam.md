# Online Dial Transport Seam Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a hardware-independent transport seam and a recording adapter for online-dial packet writes, without connecting it to BLE or sending any command.

**Architecture:** `IOnlineDialTransport` is the seam that a future WinRT or Bleak adapter can implement. `RecordingOnlineDialTransport` records packet bytes in memory and returns success without I/O. The seam is deliberately not wired into `BleService`, so the existing mock device path and all dangerous-command rules remain unchanged.

**Tech Stack:** C#/.NET 8, xUnit; no new dependency.

---

## File map

- Create: `kadran-studio-x/KadranStudio/Protocol/OnlineDialTransport.cs`
- Create: `kadran-studio-x/KadranStudio.Tests/Protocol/OnlineDialTransportTests.cs`
- Create: `docs/RE_ONLINE_DIAL_TRANSPORT_SEAM_2026-09-26.md`
- Include this plan in the feature commit.

## Task 1: Write transport-seam tests

- [x] **Step 1: Test packet recording and order**

Create a `RecordingOnlineDialTransport`, send the exact `0x27` packet and `26 03 00` finish packet, and assert both byte arrays are preserved in order.

- [x] **Step 2: Test no-I/O contract**

Call the recording adapter repeatedly and assert it exposes only in-memory writes, returns accepted results, and has no device/session side effect.

- [x] **Step 3: Run red tests**

```powershell
& "C:\Program Files\dotnet\dotnet.exe" test "..\KadranStudio.Tests\KadranStudio.Tests.csproj" --nologo
```

Expected before implementation: the transport interface/recording type is missing.

## Task 2: Implement the seam and recording adapter

- [x] **Step 1: Define the interface and result**

```csharp
public interface IOnlineDialTransport
{
    ValueTask<OnlineDialTransportResult> SendAsync(
        ReadOnlyMemory<byte> packet,
        CancellationToken cancellationToken = default);
}

public sealed record OnlineDialTransportResult(bool Accepted, string? Error = null);
```

The interface is transport-only; it does not know about GATT, MTU, OTA, or watch state.

- [x] **Step 2: Implement `RecordingOnlineDialTransport`**

Store copies of packet bytes in a list, return `Accepted=true`, and never perform I/O. Expose an immutable/read-only transcript for tests. Do not add a method that executes automatically from the WPF app.

- [x] **Step 3: Run the full suite**

Expected: all existing tests and the new transport tests pass.

## Task 3: Document and verify

- [x] **Step 1: Write the evidence report**

Document that this is a seam/recording adapter only, not a real BLE implementation and not device acceptance.

- [x] **Step 2: Clean, fresh test, and hash**

Run clean and test; confirm the firmware hash remains `1748504` / `C6A360CD47C1492C30BD38783676A2B4BD41E56482624819E73DC2487912F13D`.

- [x] **Step 3: Stage exactly four files and commit**

Run `git diff --cached --check`; commit as `feat: add online dial transport seam`.

- [x] **Step 4: Post-commit verify**

Run fresh test, `git show --stat`, and `git fsck --full --no-reflogs`; leave unrelated untracked files untouched.

## Self-review

- No `BleService` or hardware code is modified.
- No packet is sent and no `26 02` handshake is introduced.
- The interface is small enough for a future Windows WinRT adapter and a separate Bleak adapter.
- Recording behavior is deterministic and fully tested.

@1623@