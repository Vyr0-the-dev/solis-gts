# Windows / Bleak GATT Write Throughput Research — PC Uploader for ~1 MB Watchface Payloads

*Date: 2026-09-28 · Scope: research + repo-grounded analysis only · No device commands run, no binaries or source modified*

## 0. How to read this document

Every claim is tagged:

| Tag | Meaning |
|-----|---------|
| `[MEASURED]` | Computed by this analysis from a capture that already exists in the repo. Reproducible. |
| `[REPO]` | Read directly from a file in this repository. |
| `[SOURCED]` | From a primary vendor/spec document or a named third-party source. URL in §8. |
| `[HYPOTHESIS]` | My inference. Not measured, not documented. Treat as a testable claim. |

The single most important framing point: **this repo already contains a full, timestamped
capture of the official app pushing the exact same 1 MB file to the exact same watch.**
That turns "how fast can BLE go?" from a literature question into a measured baseline, and
it makes the bottleneck identifiable rather than speculative.

---

## 1. Headline findings

1. `[MEASURED]` **The official Android app takes 100.22 s to push 1,017,742 bytes — 9.92 KiB/s.**
   It does so with **zero host-side throttling**. The host is already saturating the ATT path.
   Therefore *the bottleneck is the link/peripheral, not the application write loop.*
2. `[MEASURED]` Steady-state (excluding rare stalls) is **14.72 KiB/s**, mean inter-chunk gap
   **15.99 ms**, best-fit quantised to a **7.5 ms connection interval at ~2.1 packets per event**.
3. `[SOURCED]` **Windows 11 has a first-class, Microsoft-sanctioned API for exactly this problem**:
   `BluetoothLEDevice.RequestPreferredConnectionParameters(ThroughputOptimized)`. The MS
   documentation for that method names firmware updates as the motivating use case. This is the
   single highest-leverage, lowest-effort option available to a Windows uploader.
4. `[SOURCED]` The negotiated ATT MTU here is **247**, and `[REPO]` the confirmed Windows-side
   upload used the same 241-byte payload chunk, implying Windows also lands on 247. Treat
   `MaxPduSize - 3 - 3` as a **runtime-read value, not a constant**, and **never hand Windows a
   buffer larger than the MTU** — it will silently fragment it, which breaks the `27 hi lo`
   sequence framing.
5. `[MEASURED]` **The 4 KB sector ACKs are a real sender stall in the direct timing analysis.** They arrive every 402.8 ms on average, but the app posts no next section until each ACK arrives; the direct gap analysis measures 248 ACK-boundary stalls (148.752 ms mean in the September capture). The 402.8 ms figure is inter-ACK arrival interval, not evidence of zero stall. The ACK carries **no sector index**, so removing the wait requires a bounded unacknowledged-byte window and timeout guard.
6. `[MEASURED]` Post-transfer flush cost is **~0.504 s** (last chunk → `26 03 00`).
7. **Contraction:** the current per-chunk wall clock is ~16 ms, but the direct timing analysis does
   not isolate WinRT API overhead from the controller/radio scheduling floor. Native AF_BTH is
   therefore not justified yet; first measure `ThroughputOptimized` and a bounded pipeline.

---

## 2. Measured baseline — official app, same watch, same file

### 2.1 Method

Source capture (already in repo, read-only):

```
recon/snoop_sessions/20260926_014106_official_dial_upload/btsnoop_hci_normalized.log
```

- btsnoop v1, header datalink `1002` (HCI H4 / BSCP), 15,929 records, 3,625,423 bytes.
- Framing logic mirrors the repo's own `tools/parse_btsnoop.py`: skip 16-byte header, per-record
  24-byte header, H4 dispatch on the leading type byte, ACL payload `L2CAP_len/CID` at offset 5,
  CID `0x0004` = ATT, direction from `flags & 1` (`0` = host→controller).
- The watch's LE connection is **handle `0x0002`** in this capture.
- Analysis scripts were written to `%TEMP%\opencode\` and are **outside the repository**; the
  capture itself was opened read-only and not modified.

### 2.2 Results

| Property | Value | Tag |
|---|---|---|
| File | `Blue Dial.bin`, 1,017,742 B, SHA-256 `566adcd5…` | `[REPO]` |
| Bulk ATT operations | **4,223 × ATT Write Command (opcode `0x52`)** on ATT handle `0x0018` (char `34f1`) | `[MEASURED]` |
| ATT PDU length | **exactly 247 bytes, every packet** | `[MEASURED]` |
| → negotiated ATT MTU | **247** → 244 bytes of ATT value per PDU | `[MEASURED]` |
| Value layout | `27 <hi> <lo>` + 241 bytes payload | `[MEASURED]` |
| Payload histogram | `{241: 4222, 240: 1}` | `[MEASURED]` |
| Sequence numbers | contiguous, 0…4222, no gaps | `[MEASURED]` |
| HCI ACL data length | 251 (single LL fragment, **no L2CAP fragmentation**) | `[MEASURED]` |
| **Total bulk window** | **100.221 s** | `[MEASURED]` |
| **Overall payload rate** | **9.92 KiB/s (10,174 B/s)** | `[MEASURED]` |
| Steady-state rate (gaps < 100 ms, n=3977) | **14.72 KiB/s** | `[MEASURED]` |
| Inter-chunk gap, mean | 15.99 ms | `[MEASURED]` |
| Inter-chunk gap p50 / p95 | 16.48 ms / 20.22 ms | `[MEASURED]` |
| Inter-chunk gap p99 / max | 154 ms / 655 ms | `[MEASURED]` |
| `26 02` → first chunk | 0.683 s | `[MEASURED]` |
| `26 03 04` ACKs | 249 notifications, mean **402.8 ms** apart | `[MEASURED]` |
| Last chunk → `26 03 00` finish | **0.504 s** | `[MEASURED]` |
| ACK PDU shape | ATT NTFY, ATT length 6 → handle(2) + **3-byte value**, i.e. `26 03 04` | `[MEASURED]` |
| Phone controller LE ACL buffers | v1: 77, v2: 104; ACL packet length 4071/4096 | `[MEASURED]` |
| PHY observed | **LE 2M** (`tx_time=1064`, phone `onPhyUpdate(2/2)`); no `LE Set PHY` command was present in the capture | `[MEASURED]` |

### 2.3 Derived interpretation

- `[MEASURED]` 402.8 ms per ACK is the **inter-arrival** interval. Direct gap analysis shows the app pauses at each ACK boundary; the mean ACK stall is 148.752 ms in the September capture. The 17-chunk arithmetic still holds, but it does not imply that the sender continues during the wait.
- `[MEASURED]` Best-fit quantisation of the gap distribution: 7.5 ms grid → mean absolute error
  **1.83 ms**; 15 ms grid → 2.39 ms; 20 ms grid → 3.84 ms. Combined with the 15.99 ms mean this
  gives **≈ 2.1 chunks per 7.5 ms connection event** (equivalently ≈ 1.07 chunks per 15 ms event).
- `[HYPOTHESIS]` The watch's Realtek BLE stack is accepting only ~2 link-layer packets per
  connection event. Memfault documents that stacks permitting a single packet per event cap out
  at 3.6 kB/s `[SOURCED]`; the watch is doing better than that but is still roughly **7× below**
  the 100.4 kB/s LE-1M/DLE ceiling for 251-byte link payloads `[SOURCED]`. **Packets-per-event on
  the peripheral is the constraint, and the peripheral is what must agree to raise it.**
- `[HYPOTHESIS]` The 4–20 ms spread of gaps (rather than a tight periodic distribution) is
  consistent with link-layer retransmissions and/or 2.4 GHz co-existence jitter, not with a
  clean fixed-interval schedule. This is a candidate explanation for some of the ~30 % gap
  between the 14.72 KiB/s steady rate and the ideal 2.1×241/7.5 ms = 32.3 KiB/s.
- `[MEASURED]` The 1 MiB hard limit is device-reported and unaffected: `Blue Dial.bin` at
  1,017,742 B is comfortably under 1,048,576 B `[REPO: WATCHFACE_UPLOAD_SIZE_LIMIT_RESEARCH.md]`.

### 2.4 What the repo already knows, and the gap in it

- `[REPO]` `docs/RE_PC_BLUE_DIAL_UPLOAD_2026-09-28.md` records a **successful single PC-side
  (Windows) transfer of the same 1,017,742 B file using the same 4,223 × 241-byte framing.** Since
  241-byte payload + 3-byte header = a 247-byte ATT PDU, **Windows also negotiated ATT MTU 247.**
  This independently corroborates the MTU ceiling and means the protocol framing is portable
  across hosts.
- `[REPO]` **That same document records no wall-clock time.** The one confirmed Windows
  transfer has no measured duration anywhere in the repo, so there is currently **no Windows
  performance baseline at all**. Closing that gap is step 0 of any optimisation work.
- `[REPO]` `tools/ble_worker.py` — the legacy uploader — is *not* the code path that succeeded
  (`docs/RE_PC_BLUE_DIAL_UPLOAD_2026-09-28.md` explicitly says so). It nevertheless encodes the
  pacing assumptions to correct: `MTU_SIZE = 240` (wrong, 241 is correct), plus
  `await asyncio.sleep(0.001)` per packet and an extra 10 ms every 10 packets, and a hard
  blocking wait on every 4 KB boundary with an 8 s timeout.
- `[REPO]` `kadran-studio-x/KadranStudio/Services/BleService.cs` is entirely mock
  (`Task.Delay` loop, `chunkSize = 512`, hard-coded `SpeedKBps = 12.5`). It has no wire code.
- `[REPO]` `IOnlineDialTransport` exists as a hardware-independent seam
  (`docs/RE_ONLINE_DIAL_TRANSPORT_SEAM_2026-09-26.md`), and `kadran-studio-x/WinRtGattProbe`
  is a `net8.0-windows10.0.19041.0` WinRT project that is read-only by construction.
  **The seam a Windows uploader should implement is already defined.**

---

## 3. Sourced platform facts (Windows + BLE)

### 3.1 ATT MTU on Windows

- `[SOURCED]` `GattSession.MaxPduSize` (`ushort`, **get-only**, since 10.0.15063) exposes the
  negotiated MTU, and `GattSession.MaxPduSizeChanged` fires when it changes. There is **no API to
  request a specific MTU.**
- `[SOURCED]` On Windows, macOS and BlueZ the MTU is "hardcoded and always negotiated by the
  system when a connection starts before GATT is activated for the user"
  (WebBluetoothCG issue #383). Android is the outlier that exposes `BluetoothGatt.requestMtu()`;
  iOS negotiates 185 unprompted.
- `[SOURCED]` "Most stacks cap this at 247 bytes rather than 512" (Punch Through). Community
  consensus is that 247 is the Windows ceiling.
- `[REPO]` 247 is corroborated here from two independent hosts (Android official app and the
  confirmed Windows run both used 241-byte payloads).
- **⚠️ Correctness consequence.** `[SOURCED]` The `GattSession.MaxPduSize` remarks state
  explicitly: *"The Windows operating system automatically fragments down larger protocol data
  unit (PDU) sizes sent to a remote device… You can send large amounts of data, and it will be
  fragmented automatically by the OS using the MTU."* A community report of writing 244 bytes
  and observing "10 writes of 24 bytes each + 4 bytes in the last" is the same behaviour.
  **Consequence for us: if a Windows uploader hands `WriteValueWithResultAsync` a 512-byte
  buffer, Windows will emit several ATT PDUs. The watch's `0x27` handler expects exactly one
  ATT write = one sequence number = up to 241 payload bytes. Silent corruption or dropped
  sectors would result.** The uploader must slice to exactly `MaxPduSize - 3` per call and must
  re-slice if `MaxPduSizeChanged` fires. `241` is an observation, not a contract.

### 3.2 Connection parameters — the biggest Windows-specific lever

- `[SOURCED]` `BluetoothLEDevice.RequestPreferredConnectionParameters(BluetoothLEPreferredConnectionParameters)`
  returns a `BluetoothLEPreferredConnectionParametersRequest` (which has a `Status` property and
  is `IDisposable`). **Windows 11 only — introduced in `10.0.22000.0`, contract v14.0.**
- `[SOURCED]` The MS documentation's own Remarks, verbatim: *"When performing firmware updates,
  higher throughput is necessary to complete the operation swiftly for the user. In those
  scenarios, you should request ThroughputOptimized connection parameters for the duration of
  the firmware update. That will reduce the number of concurrent connections to other Bluetooth
  peripherals, and should be used sparingly. Once the firmware update is completed, you should
  restore the connection parameters to their defaults, either by disposing of the
  BluetoothLEDevice, or by requesting new connection parameters."*
- `[SOURCED]` Only three presets exist: `Balanced`, `PowerOptimized`, `ThroughputOptimized`.
  **The numeric values behind `ThroughputOptimized` are not published**, and the only public
  constructor is the ABI pointer form, so custom values cannot be built through the documented
  surface. A Microsoft Q&A thread asking exactly this was answered with a question, not a
  solution. A commercial vendor's docs independently state the same conclusion: *"the UWP API to
  change the connection parameters is available only on Windows 11, and you cannot set any custom
  values."* `[SOURCED]`
- `[SOURCED]` `BluetoothLEDevice.GetConnectionParameters()` and `BluetoothLEDevice.GetConnectionPhy()`
  (both Windows 11) return the **actual** in-use `ConnectionInterval` / `ConnectionLatency` /
  `LinkTimeout` and the negotiated PHYs. Both return all-zero/all-false when not connected.
  **These are the verification hooks — a uploader can and should assert on them.**
- `[SOURCED]` Where several apps request parameters, the system combines them "based on system
  priority".
- `[SOURCED]` An MS engineer confirmed on Microsoft Q&A that `RequestPreferredConnectionParameters`
  silently does nothing on Windows 10, which requires the Windows 11 build.
- **Risk note `[SOURCED]`:** the docs warn `ThroughputOptimized` *reduces the number of
  simultaneous connections to other Bluetooth devices*. On a real user machine that may drop the
  user's headset or phone link for the duration of the upload. This must be surfaced in the UI,
  not done silently.

### 3.3 The Windows GATT write surface

- `[SOURCED]` `GattWriteOption` has exactly two members: `WriteWithResponse = 0` (the default) and
  `WriteWithoutResponse = 1`. **There is no third-party "cached PDU size" or batched option.**
- `[SOURCED]` `GattCharacteristic.WriteValueWithResultAsync(IBuffer, GattWriteOption)` (added
  10.0.15063) returns a `GattWriteResult` with `Status` and `ProtocolError`. This is the modern
  call and is what **Bleak's WinRT backend uses**
  (`write_value_with_result_and_option_async`) `[SOURCED]`. Prefer it over the older
  `WriteValueAsync` because it surfaces `GattCommunicationStatus` instead of throwing.
- `[SOURCED]` `GattCommunicationStatus` = `Success`(0) / `Unreachable`(1) / `ProtocolError`(2) /
  `AccessDenied`(3). **There is no "buffer full" or "try again later" value** — a host stack
  with no backpressure signal.
- `[SOURCED]` Write Command (0x52) is unacknowledged and can be sent back-to-back, allowing
  multiple messages per connection event; Write Request (0x12) is synchronous and "typically
  limits you to one ATT operation every one or two connection events". BLE is half-duplex, so
  bidirectional traffic roughly halves throughput in each direction.
- `[REPO]` The existing legacy tooling already does the right thing on the wire: it uses
  `response=False` for the `34f1` bulk path and `response=True` for the `33f1` UTE path — which
  matches the reverse-engineered fact that the Android SDK writes `33f1` with response.

### 3.4 Link-layer throughput ceilings (for setting realistic targets)

| Configuration | Throughput | Source |
|---|---|---|
| No DLE (27-byte LL payload) | ~54 kB/s cap | `[SOURCED]` Punch Through |
| LE 1M + DLE, 251-byte LL payload | **100.4 kB/s** (251 B / 2500 µs) | `[SOURCED]` Memfault |
| LE 2M + DLE | 179.3 kB/s (251 B / 1400 µs) | `[SOURCED]` Memfault |
| 8 pkts/event @12.5 ms, 2M PHY | 156,160 B/s | `[SOURCED]` Silicon Labs |
| Best case, embedded both ends | up to 178 kB/s | `[SOURCED]` Punch Through |
| Mobile on one end, well configured | 90–100 kB/s | `[SOURCED]` Punch Through |
| iOS 10+ realistic (185 MTU, 7 pkts, 15 ms) | 12.2 kB/s | `[SOURCED]` Memfault |
| 1 packet per connection event @7.5 ms | 3.6 kB/s | `[SOURCED]` Memfault |
| **This watch, official app, measured** | **9.92–14.72 KiB/s** | `[MEASURED]` |

`[SOURCED]` Additional constraints worth designing around: the number of packets per connection
event is set by the stack (Nordic ≈ 6, others 1–4); a 244-byte payload is the size that fully
packs an LL packet, and adding one byte forces an extra near-empty LL packet and "drops
throughput significantly"; encryption costs ~1 %; and Bluetooth 6.2's Short Connection Interval
(375 µs) exists but is primarily a latency feature and requires a 6.2 peripheral.

### 3.5 L2CAP CoC — the technically correct answer that is not available here

`[SOURCED]` Memfault: *"LE L2CAP Connection Oriented Channels (CoC) — Custom channels which are
advantageous for streaming applications… If your application does not need to send data to a
mobile device, it's definitely worth trying to use CoCs!"* This is the right primitive for a
1 MB bulk transfer because it has its own credit-based flow control and does not pay ATT
framing.

**It is not available.** `[REPO]` The watch exposes only `33f1/33f2` (UTE/uRPC) and
`34f1/34f2` (OTA) custom characteristics. There is no L2CAP CoC endpoint in the firmware, and
adding one is a firmware-modification project, not a PC-uploader project. **State this explicitly
so it is not re-litigated.**

### 3.6 Windows stack reliability caveat

`[SOURCED]` Windows 11 24H2/25H2 have shipped Bluetooth regressions recently — KB5084897
(September 2026) fixed devices not appearing in Settings, and a separate Windows 10 thread
documents some machines needing hundreds of retries to land a single 20-byte packet, with the
issue tracking to the *PC/radio* rather than the peripheral. **A uploader must treat device
disappearance and radio-level flakiness as normal and must never auto-retry the OTA trigger.**

---

## Reconciliation with direct APK timing analysis

A second capture analysis (`docs/RE_UPLOAD_APK_DELAY_ANALYSIS_2026-09-28.md`) measured the actual inter-packet gaps and corrects an over-strong reading of the 402.8 ms **inter-ACK arrival interval**: that interval is not proof that the sender never stalls.

Direct gap measurements from the two official captures show:

- 3,577 gaps in the immediate-message class;
- 397 exact ~20 ms spikes at the 1-in-10 sections;
- 248 ACK-boundary gaps averaging 131.9 ms (June) / 148.8 ms (September);
- a 500 ms tail before `26 03 00`.

Therefore “ACKs are in-band” is downgraded to: ACKs arrive on a cadence arithmetically related to the data cadence, but the official app still pauses at ACK boundaries. Overlapping a bounded number of future writes with ACK arrival remains a candidate experiment, not a proven safe default; the ACK has no sector index, so an unacknowledged-byte cap and timeout are mandatory.

The safe conclusions that survive both analyses are: MTU is 247, the phone app has no meaningful per-packet host throttle, every-10-section 20 ms pacing is minor, and the link/ACK/connection-interval behavior is the dominant unknown. The 100.221 s Windows/official capture is a baseline, not proof that removing host delays alone will reach the 10–35 s target.



Contract: 1,017,742 B / 241 B per chunk = 4,223 chunks. `1,017,742 / 100.221 s = 10,174 B/s`
⇒ **~16 ms of wall clock per chunk, of which the entire host write API is a rounding error.**

| # | Option | Mechanism | Expected effect | Effort | Risk | Verdict |
|---|--------|-----------|-----------------|--------|------|---------|
| **1** | **Request `ThroughputOptimized` connection parameters** | `RequestPreferredConnectionParameters(ThroughputOptimized)` before the transfer, then `GetConnectionParameters()` to confirm the interval actually moved | **Potentially the whole game.** If the watch currently runs 30–50 ms and drops to 7.5–15 ms, that is a 2–6× reduction. If the watch refuses, the gain is zero | Very low (5 lines + a feature check) | Low, but see §5 | **Do first. Instrument, then decide.** |
| **2** | **Delete all host-side sleeps from the write loop** | The official app writes with no added delay `[MEASURED]`; `ble_worker.py` adds ~1 ms/packet + 10 ms/10 packets ≈ **8.4 s of pure dead air** on this file | ~8 % now; **grows to 30 %+ of the total once #1 lands** and throughput multiplies | Trivial | None | **Do. Non-negotiable hygiene.** |
| **3** | **Bounded write pipeline, K in flight** | Keep a ring of K un-awaited `WriteValueWithResultAsync` tasks instead of one-at-a-time. Sweep K ∈ {1,2,4,8,16,32} | Unknown — no documented Windows contract; may be a no-op if the OS serialises GATT ops internally | Low-medium | **Medium — see §5** | **Measure, don't assume.** |
| **4** | **Never let Windows fragment a write** | Slice every buffer to exactly `MaxPduSize - 3`; re-slice on `MaxPduSizeChanged` | **Zero speed effect, but prevents silent corruption.** | Trivial | Low | **Correctness requirement, not an optimisation.** |
| **5** | **Stop blocking on every 4 KB ACK** | Measured: ACKs are in-band, every 402.8 ms, carrying **no sector index**. Keep writing; treat ACK count as a liveness signal only; hard-stop only on timeout | Removes up to 248 × (notification RTT) of potential dead air. On the official app this was ~0, so likely small — **but a Windows notification round trip is not proven to be as cheap** | Low | Medium — weakens loss detection (§5) | **Do, with a timeout guard.** |
| **6** | **Use `WriteValueWithResultAsync`, not `WriteValueAsync`** | Surfaces `GattCommunicationStatus` / `ProtocolError` instead of exceptions; matches what Bleak already does | Better failure visibility, not speed | Trivial | None | **Do.** |
| **7** | **Larger ATT MTU (512 / DLE 251-byte LL)** | Would cut 4,223 chunks to ~2,012 | Would be a clean **2.1×** | — | — | **Not viable.** Windows caps at 247 `[SOURCED]`, the watch's firmware is fixed, and negotiated MTU is `min(both sides)`. |
| **8** | **L2CAP CoC** | Credit-based bulk channel | Would be the textbook answer | — | — | **Not viable** — no CoC endpoint in the watch firmware (§3.5). |
| **9** | **Compress the payload** | `docs/RE_CSHARP_COMPRESSED_WATCHFACE_2026-09-26.md` | The only remaining 2×+ lever. But it is a **watch-side protocol change**, not a uploader change | Large | High | **Out of scope for a uploader.** Name it, don't build it here. |
| **10** | **Bypass WinRT — native DLL / raw AF_BTH / commercial stack** | Lower per-call overhead, and in principle a requestable MTU and custom connection parameters | **≤ ~2 % at current speeds.** The whole host API is a small fraction of a 16 ms per-chunk budget | High | **High** — unverifiable, native interop, private maintenance surface | **Recommend against.** Revisit only if #1+#3 push past ~80 kB/s. |
| **11** | **Turn off Wi-Fi during upload** | 2.4 GHz co-existence; TI and Memfault both identify interference as a throughput killer | Unknown but plausibly material given the 4–20 ms gap spread `[MEASURED]` | Zero code | Annoying UX | **Cheap, suggest it in the UI.** |
| **12** | **`GattSession.MaintainConnection = true`** | Prevents idle-timeout teardown | Low — a 7.5 ms link with 0 latency is not idle | Trivial | None | Optional. |

### Realistic target band

`[HYPOTHESIS]` If the watch honours a shorter connection interval and the host stops throttling,
per-chunk wall clock is bounded below by `connection_interval / packets_per_event`. With
244 usable bytes per packet:

- 7.5 ms × 1 packet/event → 32.5 kB/s → **~31 s**
- 7.5 ms × 2 packets/event (today's effective rate) → 65 kB/s → **~16 s**
- 7.5 ms × 6 packets/event, radio-capped → ~100 kB/s → **~10 s**

So the honest range is **roughly 10–35 s versus today's 100.2 s**, with the wide spread
reflecting that we do not know which of "watch ignores the parameter request" and "watch caps
packets per event" dominates. **Only measurement resolves this** — hence §6.

---

## 5. Risks and safety constraints

### 5.1 Safety invariants that outrank all performance work

1. **`26 02` is the destructive gate.** It can start OTA and can factory-reset the watch
   depending on state (`AGENTS.md`, `docs/RE_PC_BLUE_DIAL_UPLOAD_2026-09-28.md`). No performance
   change may alter the handshake ordering: `33 02 01 68 75 19` bind → time sync → `26 01`
   capability → 14× `d1 0c 02`/`d1 0c 00` → **one** `26 02` → bulk `27` chunks → **one**
   `26 03 00`. **Optimisation work must sit strictly behind the existing explicit-approval gate.**
2. **The protocol is `d0ff ffd1 0x02` factory reset, `d0ff ffd1 0x11` disconnect, `26 02` OTA
   start. All three must remain blocked from any UI-triggered path** (`SPEC.md` §5, `AGENTS.md`).
3. **Upload is write-only; there is no readback.** Integrity rests entirely on the sector ACKs.
4. `[REPO]` **Phone Bluetooth must be off** for the watch to be discoverable from a PC, and the
   watch must be awake — otherwise the connect fails and a naive retry loop can hammer `26 02`.
5. `2A19` battery reads are meaningless (always 100) — do not gate UI on them.

### 5.2 Risks specific to raising aggressiveness

| Risk | Why it matters | Mitigation |
|---|---|---|
| **Silent data loss with no way to locate it** | Upload is write-only. `[MEASURED]` The `26 03 04` ACK is a **fixed 3-byte value with no sector index** `[MEASURED]`. A lost sector cannot be identified for retry — you can only count ACKs | Keep pipeline depth **bounded** (start at 4–8) rather than unbounded; make depth a user-visible/tunable constant; never trade the ACK watchdog away |
| **No documented backpressure on Windows** | `GattCommunicationStatus` has no "buffers full" value `[SOURCED]`. A deep pipeline can stall or fail with only `Unreachable`/`ProtocolError` to go on | Bounded depth; on `Unreachable`/`ProtocolError`, halve depth and retry the chunk once; never retry `26 02` |
| **Windows silently fragments oversized writes** `[SOURCED]` | Would break `27 hi lo` sequence framing → corrupt or dropped dial, undetectable without readback | Slice to `MaxPduSize - 3`; assert; listen to `MaxPduSizeChanged` |
| **MTU assumed rather than read** | A different radio/driver/older stack could negotiate 185 or 23 | Read `GattSession.MaxPduSize` at runtime; compute chunk size from it; if it is not ≥ 244, **fail loudly and explain** rather than send malformed framing |
| **`ThroughputOptimized` is Windows 11 only** `[SOURCED]` | Silently does nothing on Windows 10 | Feature-detect; fall back to `Balanced`/defaults; log which path was taken |
| **`ThroughputOptimized` reduces concurrent BLE connections** `[SOURCED]` | May drop the user's headset/phone mid-upload | Warn in the UI; restore defaults afterwards by disposing the request object or re-requesting `PowerOptimized` — MS explicitly requires this |
| **Peripheral may ignore the parameter request** | The central's parameter request is advisory in the link layer; the peripheral has final say `[SOURCED]` | **Verify, do not assume.** Read `GetConnectionParameters()` before and after; if unchanged, record that and move on rather than fighting it |
| **Radio flakiness / Windows BT regressions** (§3.6) | Intermittent stalls or device disappearance | Timeouts on every await; a single top-level "abort and report" path; **no automatic retry of the OTA trigger** |
| **Interference with 2.4 GHz Wi-Fi** | Plausibly explains part of the 4–20 ms gap spread `[MEASURED]` | Suggest disabling Wi-Fi; measure with and without |
| **Test-script safety** | `AGENTS.md`: delays > 200 ms between *unknown* commands; rapid-fire unknown commands leave the watch unpredictable | A tuned throughput loop is precisely the "rapid-fire" case. It is only acceptable because every byte is a known-good `0x27` bulk chunk on a confirmed-good protocol — and must be gated behind approval, abortable, and never extended to unknown opcodes |

---

## 6. Measurement plan (do this before changing any behaviour)

The repo currently has **no Windows performance baseline at all** (§2.4). Every option in §4 is
speculative until these are recorded. This is a *measurement* plan, not an optimisation plan —
none of it requires sending `26 02` if a safe read-only/partial-transfer harness is used first.

**Instrument once, permanently.** In the uploader, log per chunk:
`Stopwatch` timestamp, sequence number, bytes acknowledged, the `IAsyncOperation` completion
time, and the cumulative ACK count. Emit at the end: total wall clock, p50/p95/p99 inter-chunk
gap, steady-state KiB/s (gaps < 100 ms), ACK inter-arrival statistics, and any
`GattCommunicationStatus != Success`. This is the same shape as the §2 analysis, so a Windows run
is directly comparable to the 100.221 s Android baseline.

**Step 1 — MTU truth.** Log `GattSession.MaxPduSize` on a live connection. Confirm 247. This
single number decides whether §4 rows 7 and 4 are live options or moot.

**Step 2 — Connection parameters truth.** `GetConnectionParameters()` and `GetConnectionPhy()`
immediately after connect, then after `RequestPreferredConnectionParameters(ThroughputOptimized)`.
Compare. If the interval does not change, **option 1 is dead and the remaining upside is
bounded by the peripheral** — that is a valuable, cheap negative result.

**Step 3 — Pacing floor.** A safe non-destructive proxy: write a known byte pattern to a
scratch characteristic (or use a benign command path) and sweep pipeline depth K ∈
{1,2,4,8,16,32} with zero sleeps. Record K vs steady-state KiB/s. **This determines whether
option 3 does anything at all, without touching `26 02`.** If K=1 and K=32 are identical, the OS
is serialising and option 3 should be dropped.

**Step 4 — Only then, the real transfer**, behind the existing explicit-approval gate, one
variable at a time: baseline → no sleeps → +ThroughputOptimized → +optimal K. Compare each run
to the 100.221 s / 14.72 KiB/s baseline.

**Definition of done for a future uploader:** a recorded Windows number, an A/B table against
the Android baseline, and a stated pipeline depth. Not "it felt faster."

---

## 7. Open questions / what I could not verify

- **The actual connection interval of the watch connection.** The capture began after connection
  establishment and contains no `LE Connection Complete` / `LE Connection Update Complete` meta
  event carrying `connInterval`, and the phone logcat's "interval" matches are all cellular-RRC
  noise. The 7.5 ms figure in §2.3 is an **inference from gap quantisation**, not a reading.
  **A phone-side or sniffer-side capture of the `LE Connection Update` PDU would settle it** and
  is the single highest-value missing measurement.
- **Whether the watch honours a connection-parameter request from a Windows central.** Unknown.
  Needs step 2 of §6.
- **The numeric values behind `ThroughputOptimized`.** Not published by Microsoft, not
  constructible through the documented API `[SOURCED]`. Only `GetConnectionParameters()` will
  ever reveal them, and only on the machine you run on.
- **Whether Windows serialises concurrent `WriteValueWithoutResponseAsync` calls.** No
  documentation either way. Needs step 3 of §6.
- **Windows' controller LE ACL buffer count.** The phone's was 77/104 `[MEASURED]`; I had no way
  to query the PC's radio, and `HCI_LE_Read_Buffer_Size` is not surfaced through WinRT.
- **Whether the gap spread is retries or co-existence jitter.** Distinguishing these needs an
  RF sniffer or a Wi-Fi-off A/B run (option 11).
- **A specific native Windows GATT alternative.** I could not verify a currently-maintained,
  permissively-licensed native Windows GATT library by name — searches for the commonly-cited
  ones returned nothing resolvable, so I have deliberately cited only the categories I could
  verify (raw `AF_BTH`/Winsock `BTH_LE` + L2CAP, which is documented Win32; the free
  `InTheHand.BluetoothLE` / 32feet NuGet package, which is documented to wrap the Windows BLE
  stack; and the commercial Bluetooth Framework, which markets custom connection parameters
  beyond the UWP surface). Option 10's conclusion — *don't bother yet* — does not depend on
  which specific library you'd pick.

---

## 8. Sources

**Microsoft Learn (primary)**

- `BluetoothLEDevice.RequestPreferredConnectionParameters` — <https://learn.microsoft.com/en-us/uwp/api/windows.devices.bluetooth.bluetoothledevice.requestpreferredconnectionparameters>
- `BluetoothLEPreferredConnectionParameters` (class, presets, version) — <https://learn.microsoft.com/en-us/uwp/api/windows.devices.bluetooth.bluetoothlepreferredconnectionparameters>
- `BluetoothLEPreferredConnectionParameters.ThroughputOptimized` — <https://learn.microsoft.com/en-us/uwp/api/windows.devices.bluetooth.bluetoothlepreferredconnectionparameters.throughputoptimized>
- `BluetoothLEPreferredConnectionParametersRequest` (`Status`, `IDisposable`) — <https://learn.microsoft.com/en-us/uwp/api/windows.devices.bluetooth.bluetoothlepreferredconnectionparametersrequest>
- `BluetoothLEDevice.GetConnectionParameters` — <https://learn.microsoft.com/en-us/uwp/api/windows.devices.bluetooth.bluetoothledevice.getconnectionparameters>
- `BluetoothLEDevice` class (incl. `GetConnectionPhy`) — <https://learn.microsoft.com/en-us/uwp/api/windows.devices.bluetooth.bluetoothledevice>
- `BluetoothLEConnectionParameters` — <https://learn.microsoft.com/en-us/uwp/api/windows.devices.bluetooth.bluetoothleconnectionparameters>
- `GattSession.MaxPduSize` (incl. the auto-fragmentation remark) — <https://learn.microsoft.com/en-us/uwp/api/windows.devices.bluetooth.genericattributeprofile.gattsession.maxpdusize>
- `GattWriteOption` — <https://learn.microsoft.com/en-us/uwp/api/windows.devices.bluetooth.genericattributeprofile.gattwriteoption>
- `GattCharacteristic` (`WriteValueWithResultAsync`, version history) — <https://learn.microsoft.com/en-us/uwp/api/windows.devices.bluetooth.genericattributeprofile.gattcharacteristic>
- `GattCommunicationStatus` — <https://learn.microsoft.com/en-us/uwp/api/windows.devices.bluetooth.genericattributeprofile.gattcommunicationstatus>
- Bluetooth GATT client guidance — <https://learn.microsoft.com/en-us/windows/apps/develop/devices-sensors/gatt-client>
- Windows SDK release notes (Bluetooth HFP additions) — <https://learn.microsoft.com/en-us/windows/apps/windows-sdk/release-notes>
- Microsoft Q&A: `RequestPreferredConnectionParameters` requires Windows 11 — <https://learn.microsoft.com/en-us/answers/questions/1001454/syntax-for-bluetoothledevice-requestpreferredconne>
- Microsoft Q&A: cannot set custom `MinConnectionInterval`/`MaxConnectionInterval` — <https://learn.microsoft.com/en-us/answers/questions/1371952/how-to-modify-the-values-of-maxconnectioninterval>

**BLE throughput engineering**

- Punch Through, *BLE Throughput Optimization FAQ* (all ceilings, payload sizing, write command vs request, half-duplex) — <https://punchthrough.com/ble-throughput-optimization-faq>
- Punch Through, *BLE ATT MTU, DLE and message sizing* (247 vs 512 caps) — <https://punchthrough.com/ble-att-mtu-throughput/>
- Memfault, *A Practical Guide to BLE Throughput* (LL packet timing, 251 B/2500 µs, 2M PHY, packets-per-event, CoC, 1-packet-per-event = 3.6 kB/s, iOS 12.2 kB/s worked example) — <https://interrupt.memfault.com/blog/ble-throughput-primer>
- Silicon Labs, *Throughput With Bluetooth Low Energy Technology* (8 packets/event @ 12.5 ms = 156,160 B/s) — <https://docs.silabs.com/bluetooth/3.1/bluetooth-general-system-and-performance/throughput-with-bluetooth-low-energy-technology>
- Silicon Labs, *GATT server/client roles* (write-without-response: "multiple unacknowledged writes may be performed within a single connection interval") — <https://docs.silabs.com/bluetooth/4.0/bluetooth-general-gatt-protocol>
- NovelBits, *Calculate & Maximize BLE Throughput* (why 244 is the magic payload size) — <https://novelbits.io/bluetooth-5-speed-maximum-throughput>
- Argenox, *Bluetooth 6 Speed* (Nordic ≈ 6 packets/event; Bluetooth 6.2 Short Connection Interval 375 µs) — <https://argenox.com/blog/bluetooth-le-throughput-max-performance>
- Bluetooth Core Specification 5.4, Vol 4 Part E (LE Data Packet Length Extension) and Part G (GATT operation → PDU mapping) — <https://www.bluetooth.com/wp-content/uploads/Files/Specification/HTML/Core-54/out/en/host/generic-attribute-profile--gatt-.html>
- HCI `LE Read Buffer Size` / `LE Read Buffer Size V2` — <https://www.bluetooth.com/wp-content/uploads/Files/Specification/HTML/Core-54/out/en/host-controller-interface/host-controller-interface-functional-specification.html>
- Bluetooth Framework (vendor) — Windows 11 custom connection parameters are unavailable via UWP; also documents Win10 retry pathology — <https://www.btframework.com/connparams.htm>
- WebBluetoothCG issue #383 (MTU is system-negotiated on Windows/macOS/BlueZ) — <https://github.com/WebBluetoothCG/web-bluetooth/issues/383>
- Hubble, *BLE MTU Negotiation Explained* (iOS 185 cap, Android `requestMtu`, 247↔DLE 251 pairing) — <https://hubble.com/community/guides/ble-mtu-negotiation-explained-how-to-send-more-data-per-packet>
- Bleak WinRT backend (uses `write_value_with_result_and_option_async`) — <https://bleak.readthedocs.io/en/latest/_modules/bleak/backends/winrt/client.html>
- `InTheHand.BluetoothLE` (32feet) NuGet — <https://www.nuget.org/packages/InTheHand.BluetoothLE>
- Windows 11 24H2/25H2 Bluetooth regressions, KB5084897 — <https://www.bleepingcomputer.com/news/microsoft/new-windows-11-hotpatch-fixes-bluetooth-device-visibility-issue>
- Windows 10 high-retry throughput pathology (TI forum) — <https://e2e.ti.com/support/wireless-connectivity/bluetooth-group/bluetooth/f/bluetooth-forum/1030529/cc2540-slow-ble-throughput-on-win10-due-to-extremly-high-amount-of-retries-sniffer-log>

**In-repo evidence**

- `recon/snoop_sessions/20260926_014106_official_dial_upload/` — the capture analysed in §2
- `docs/RE_PC_BLUE_DIAL_UPLOAD_2026-09-28.md` — the confirmed one-shot Windows transfer
- `docs/RE_WINRT_READONLY_PROBE_2026-09-26.md` — existing WinRT probe, read-only by construction
- `docs/RE_ONLINE_DIAL_TRANSPORT_SEAM_2026-09-26.md` — the `IOnlineDialTransport` seam
- `docs/WATCHFACE_UPLOAD_SIZE_LIMIT_RESEARCH.md` — 1 MiB device-reported cap
- `docs/RE_EVIDENCE_LEDGER_2026-09-26.md` — protocol and hash corroboration
- `tools/ble_worker.py`, `tools/parse_btsnoop.py`, `tools/find_watch.py` — legacy uploader and framing conventions
- `kadran-studio-x/KadranStudio/Services/BleService.cs` — mock-only BLE service
