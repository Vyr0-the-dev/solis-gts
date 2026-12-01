# C# Online Dial Flow Plan Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Model deterministic online-dial section flow and 4096-byte `26 03 04` ACK boundaries without performing BLE I/O.

**Architecture:** Extend the pure `KadranStudio.Protocol` layer. `OnlineDialFlowPlanner` consumes `OnlineDialPacketPlan`, derives cumulative payload bytes, and emits immutable steps. It records whether a `SectionReady` response is expected after each data packet and always emits the final `26 03 00` finish step. It does not wait, sleep, retry, or write to a transport.

**Tech Stack:** C#/.NET 8, immutable records, xUnit; no new dependency.

---

## Source boundary

`WriteCommandToBLE.sendSectionOnlineDialData(int section)` tracks cumulative payload bytes as `(section + 1) * chunkSize` for full packets and compares `cumulative / 4096` with the previous value. A changed quotient means the sender waits for `26 03 04`. The final `26 03 00` is sent separately by `utedayelse()`. Ten-section delays and BLE write retries are outside this pure planner.

## File map

- Create: `kadran-studio-x/KadranStudio/Protocol/OnlineDialFlowPlanner.cs`
- Create: `kadran-studio-x/KadranStudio.Tests/Protocol/OnlineDialFlowPlannerTests.cs`
- Create: `docs/RE_CSHARP_ONLINE_DIAL_FLOW_2026-09-26.md`
- Include this plan in the feature commit.

## Task 1: Write failing flow tests

**Files:**
- Create: `kadran-studio-x/KadranStudio.Tests/Protocol/OnlineDialFlowPlannerTests.cs`

- [x] **Step 1: Test a small plan**

Build a three-section `OnlineDialPacketPlan`; assert all data steps have `ExpectSectionReady == false` and the final step is `26 03 00` with `IsFinish == true`.

- [x] **Step 2: Test the 4096 boundary**

Use chunk size 100 and enough data to cross 4096. Assert the first step whose cumulative payload reaches a new `cumulative / 4096` quotient is marked `ExpectSectionReady == true`, with section number 40 for 100-byte chunks.

- [x] **Step 3: Test partial final packet accounting**

Use a final partial chunk that does not cross a new 4096 boundary; assert no ACK is added for that step, while the finish step remains present.

- [x] **Step 4: Test empty input**

An empty packet plan produces only the finish step and no data steps.

- [x] **Step 5: Run the red test**

Run the full test project. Expected failure: `OnlineDialFlowPlanner` and flow-step types do not exist.

## Task 2: Implement the pure planner

**Files:**
- Create: `kadran-studio-x/KadranStudio/Protocol/OnlineDialFlowPlanner.cs`

- [x] **Step 1: Define immutable step/plan records**

Each data step contains section, packet bytes, cumulative payload bytes, and `ExpectSectionReady`. The plan contains data steps plus one finish step.

- [x] **Step 2: Compute cumulative boundaries**

For each packet, derive payload length as `packet.Length - 3`. Track `cumulative / 4096`; set `ExpectSectionReady` only when the quotient increases. Use checked arithmetic and do not infer a wait for the first packet unless the quotient actually changes.

- [x] **Step 3: Emit the finish step**

Always append the builder’s `FinishPacket` as a non-waiting, `IsFinish=true` step. Do not execute it.

- [x] **Step 4: Run tests green**

Run the full test project and confirm all existing and new tests pass.

## Task 3: Report and verify

- [x] **Step 1: Write the evidence report**

Document the source lines, boundary math, omitted runtime waits, test result, and no-BLE guarantee.

- [x] **Step 2: Clean, hash, and stage exactly four files**

Run clean/test, verify the protected firmware hash, and stage only the two production/test files, report, and this plan.

- [x] **Step 3: Commit and post-verify**

Commit as `feat: plan online dial flow`, run `git show --stat`, `git fsck`, and a fresh test. Do not stage unrelated untracked files.

## Self-review

- No placeholders or hardware dependencies.
- The planner is deterministic and side-effect free.
- It does not duplicate the packet framing logic.
- ACK math is explicit and testable.
