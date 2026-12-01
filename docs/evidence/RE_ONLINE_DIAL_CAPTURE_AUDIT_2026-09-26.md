# RE Online Dial Capture Audit — 2026-09-26

Read-only, offline audit of historical BLE captures for **online (custom) dial upload**
traffic on characteristics `34F1` / `34F2` / `33F1` / `33F2`, compared byte-for-byte
against the decompiled QCY app and against the current C# implementation.

**No live BLE was performed. No source file, binary, firmware image, or capture artifact
was modified. Nothing was staged.** All analysis was done with throwaway scripts under
`C:\Users\feaz\AppData\Local\Temp\opencode\`.

---

## 0. Bottom line

> **Real online-dial upload packets DO exist in the historical captures.**
> One session contains a complete, uninterrupted, 4 223-packet `0x27` upload of a
> 1 017 742-byte watchface, with 248 `26 03 04` flow-control ACKs and a `26 03 00`
> terminator. It is sufficient to validate the framing, the 4 096-byte ACK window, the
> chunk size, and the negotiated MTU with **HIGH** confidence.

Three concrete defects were found in the current C# implementation, the most serious being
a **flow-control deadlock** that the existing unit test actively locks in (§6.1).

| # | Finding | Severity | Confidence |
|---|---------|----------|------------|
| F1 | `OnlineDialFlowPlanner` waits for a `26 03 04` ACK after the **final** data packet; firmware never sends one → deadlock | **High** | **High** |
| F2 | C# classes are **orphaned** — no transport code calls them; `BleService` is a mock | **High** | **High** |
| F3 | Plan omits the `26 01` / `26 02` handshake the official app performs before any `0x27` | Medium | Medium |
| F4 | `OnlineDialResponseParser` throws on any notification that is not exactly 3 bytes; the watch emits 2-byte and 20-byte `0x26` replies | Medium | High |
| F5 | `tools/ble_worker.py:127` has the same last-packet ACK bug as F1, plus a hard-coded `MTU_SIZE = 240` vs. the observed 241 | Medium | High |
| F6 | Existing doc `RE_CSHARP_ONLINE_DIAL_FLOW_2026-09-26.md` misstates the C# formula as `(section+1)*chunkSize`; the code uses actual cumulative bytes | Low | High |

---

## 1. The capture

**Session:** `recon/snoop_sessions/20260609_002616_official_dial_upload_small/`
**Scenario label:** `official_dial_upload_small` (from `00_manifest.md`)
**Session start:** `2026-06-09T00:26:16.0394094+03:00` (`00_manifest.md:9`)

### 1.1 Primary artifacts and integrity

| File | Bytes | SHA-256 |
|---|---:|---|
| `btsnoop_hci_normalized.log` | 1 590 706 | `8bb9eb1dc36a7f69527c1364d19a21917694cc16b4bc09ede7fae96744507fd1` |
| `decoded_att.txt` | 4 636 598 | `12b59632d5ee0dae67cf2dd88995cec9f2ed1f46721145219746106f8a678084` |
| `reconstructed_upload_from_att.bin` | 1 017 742 | `566adcd58545adadd4e1021fec103eac2dbc1f4a30d9692f4d52c953c0e2a0ae` |
| `qcy_files_after/Blue Dial.bin` | 1 017 742 | `566adcd58545adadd4e1021fec103eac2dbc1f4a30d9692f4d52c953c0e2a0ae` |

All four hashes were re-computed independently and match `SHA256SUMS.txt`. **Integrity: verified.**

Note: `btsnoop_hci_normalized.log` is **byte-identical** to `FS/data/log/bt/btsnoop_hci.log`
inside `bugreport/dumpstate-2026-06-09-00-32-02.zip` (same SHA-256 `8bb9eb1d…`). The
"normalized" step was a no-op; this is the raw device capture.

### 1.2 Session survey — where `0x27` traffic exists

All 12 sessions in `recon/snoop_sessions/` were parsed. Only four have a `decoded_att.txt`
at all; one has `0x27` traffic.

| Session | `decoded_att.txt` | ATT PDUs | `0x27` packets | `0x26` observed |
|---|--:|--:|--:|---|
| `20260608_223511_baseline_connect_idle` | absent | – | 0 | – |
| `20260608_223657_script_smoke_test` | absent | – | 0 | – |
| `20260608_223716_baseline_connect_idle` | absent | – | 0 | – |
| `20260608_223816_script_pull_smoke_test` | absent | – | 0 | – |
| `20260608_223836_baseline_connect_idle` | present (empty) | 0 | 0 | – |
| `20260608_225301_screen_timeout_25_to_20` | absent | – | 0 | – |
| `20260608_225545_find_watch_from_app` | present | 0 | 0 | – |
| `20260608_234121_script_snoop_preflight_check` | absent | – | 0 | – |
| `20260608_234519_payload_validation_find_watch` | present | 175 | **0** | `2601` ×2 |
| `20260609_000303_baseline_connected_idle_payload` | present | 179 | **0** | `2601` ×3 |
| `20260609_001144_official_dial_gallery_open_payload` | present | 127 | **0** | `2601` ×2 |
| **`20260609_002616_official_dial_upload_small`** | **present** | **4 625** | **4 223** | `2601`×2, `2602`×2, `260304`×248, `260300`×2 |

**Confidence: HIGH.** Three sessions captured only the read-only `26 01` config query. Only
the `official_dial_upload_small` session contains an actual upload. Note the gallery-open
session (`001144`) contains **no** `0x27` — opening the dial gallery does not transfer the
dial binary over BLE.

---

## 2. GATT channel map (confirmed from the capture)

Parsed directly from the btsnoop ATT PDUs (opcode + 2-byte attribute handle):

| ATT opcode | Attribute handle | UUID | Direction | Count |
|---|---:|---|---|---:|
| `0x52` Write Without Response | `0x0018` | `000034f1-0000-1000-8000-00805f9b34fb` | phone→watch | 4 224 |
| `0x12` Write Request | `0x0012` | `000033f1-0000-1000-8000-00805f9b34fb` | phone→watch | 42 |
| `0x12` Write Request | `0x0015` / `0x001B` | (CCCD) | phone→watch | 2 / 2 |
| `0x1B` Notification | `0x0014` | `000033f2-0000-1000-8000-00805f9b34fb` | watch→phone | 350 |
| `0x1B` Notification | `0x001A` | `000034f2-0000-1000-8000-00805f9b34fb` | watch→phone | 5 |

**Key structural fact:** the `0x27` dial payload is written to **`34F1`**, but the
flow-control ACK (`26 03 04`) arrives as a notification on **`33F2`**, *not* on `34F2`.
Any implementation that waits for the ACK on the dial-notify characteristic will hang.

**Confidence: HIGH** — derived from raw ATT PDUs, and independently consistent with the
repo's own `att_summary.md:6-9` and the UUIDs in `tools/ble_worker.py:17-20`.

---

## 3. The `0x27` upload — byte-level confirmation

### 3.1 Packet structure

```
ATT Write Without Response (0x52), attribute 0x0018 (34F1)
  byte 0 : 0x27                      command
  byte 1 : section >> 8              big-endian section, high
  byte 2 : section & 0xFF            big-endian section, low
  byte 3…: payload chunk
```

| Property | Observed |
|---|---|
| `0x27` packets | **4 223** |
| Section range | **0 … 4 222** |
| Monotonic `+1`, no gaps, no duplicates | **yes** |
| Payload per packet | **241 B × 4 222**, **240 B × 1** (the last, section 4222) |
| ATT PDU / L2CAP length | **247 B × 4 222**, **246 B × 1** |
| Total payload | **1 017 742 B** |

### 3.2 Reassembly is exact

Concatenating the payloads of sections 0…4222 in order yields **1 017 742 bytes** with
SHA-256 `566adcd58545adadd4e1021fec103eac2dbc1f4a30d9692f4d52c953c0e2a0ae`, which is
**byte-for-byte identical** to both `reconstructed_upload_from_att.bin` and
`qcy_files_after/Blue Dial.bin`.

This proves the section numbering is a pure, gapless, ordered byte-stream index with no
padding, no length prefix, no CRC, and no trailer. `Blue Dial.bin` exists only in
`qcy_files_after/`, not in `qcy_files_before/` — it is the dial the app wrote during this
session.

**Confidence: HIGH.**

### 3.3 Control sequence (reconstructed from btsnoop timestamps)

Relative to the first `0x27` packet:

| btsnoop record | t | Event | Attribute |
|---:|---:|---|---:|
| 477 | −8.891 s | `26 01` read online-dial config | `0x0012` |
| 480 | −8.837 s | `26 01 …` 20-byte config reply | `0x0014` |
| 506 | −8.383 s | `26 01` read config (2nd time) | `0x0012` |
| 511 | −8.291 s | `26 01 …` 20-byte config reply | `0x0014` |
| **731** | **−0.161 s** | **`26 02` prepare (start upload)** | `0x0012` |
| **739** | **−0.017 s** | **`26 02` echoed by watch (144 ms RTT)** | `0x0014` |
| **740** | **+0.000 s** | **first `27 0000` (section 0)** | `0x0018` |
| 158 … 7011 | +0.7 … +68.5 s | 247 × `26 03 04` ACKs interleaved | `0x0014` |
| 7011 | +68.515 s | last `27 107e` (section 4222) | `0x0018` |
| **7013** | **+69.016 s** | **`26 03 00` finish (501 ms after last data)** | `0x0012` |
| 7020 | +69.103 s | `26 03 00` echoed by watch (87 ms RTT) | `0x0014` |

`26 05` (query which watchface) and `26 06` (set which watchface) do **not** appear
anywhere in this session. `decoded_att.txt:4612-4613` shows the same
`260300` request/echo pair.

**Confidence: HIGH** for the packet order (raw records); **HIGH** for the 144 ms / 87 ms
RTTs and the 501 ms gap (monotone microsecond timestamps, §3.5).

### 3.4 The `26 03 04` ACK window — exact match to the decompiled app

248 ACKs. The `0x27` section immediately preceding each ACK:

```
16, 33, 50, 67, 84, … , 4079, 4095, 4112, … , 4214
```

- Step histogram: **246 steps of 17**, **one step of 16** (between 4079 and 4095).
- The single 16-step is the exact arithmetic consequence of `17 × 241 = 4097 > 4096`:
  after section 4095 the cumulative offset is `4096 × 241 = 987 136 = 241 × 4096`
  *exactly*, so the page counter jumps two integers in 16 sections instead of 17.

The decompiled app computes the wait condition as
(`WriteCommandToBLE.java:2081-2087`):

```java
int r92 = r9 / 4096;              // r9 = (section + 1) * chunkSize
this.utedayvoid = r92;
if (this.utedaythis != r92) {
    this.utedaythis = r92;
    OnlineDialUtil.LogI("等待BLE返回260304,section =" + r13);
    this.utedaynew.setCommandTimeOut(1);
    return;                        // stop; resume when 26 03 04 arrives
}
```

Replaying that model offline with `chunkSize = 241` predicts
`[16, 33, 50, 67, …, 4214]` — **248 values, exact match to the observed list.**

**Confidence: HIGH.** This is a byte-level and integer-level match across all 248 events
and pins `chunkSize = 241` unambiguously.

### 3.5 Timing (real, recovered from the btsnoop)

The btsnoop timestamps are stored **big-endian** (`hi` = seconds, `lo` = microseconds).
Under that reading the 7 168 records are **perfectly monotone — 0 negative deltas** — and
microsecond-resolution. (The little-endian reading yields 2 363 negative deltas and is
wrong.)

| Metric | Value |
|---|---|
| Total capture span | 366.659 s over 7 168 records |
| Data phase (first→last `0x27`) | **68.515 s** |
| Effective throughput | **14 854 B/s** |
| Inter-packet gap | min 3 005 µs, p50 8 353 µs, p90 20 502 µs, max 216 682 µs, mean 16 228 µs |
| Gap histogram | 3 ms ×44, 4 ms ×277, 5 ms ×3 901 |
| `26 03 04` latency (last data packet of page → ACK) | min 70.64 ms, p50 101.87 ms, p90 138.25 ms, max 191.01 ms |

The ~4–5 ms floor is the Android GATT write cadence; the 70–191 ms ACK latency is watch
flash-write time. The 216 ms maximum gap is where an ACK wait absorbed the stall.

**Confidence: HIGH** for monotonicity and relative deltas; **MEDIUM** for attributing the
4–5 ms floor specifically to the GATT stack (it is consistent with a
`DELAY_SEND_ONLINE_DIAL_TIME = 20` / connection-interval product but is not directly
proven, since app logs are absent — §7).

---

## 4. MTU / `maxCommunicationLength`

### 4.1 Directly observed

Five `Exchange MTU` request/response pairs in the capture, all negotiating the same value:

```
rec#256  <<< 0x02 MTU Request   247      rec#261  >>> 0x03 MTU Response 247
rec#319  >>> 0x02 MTU Request   247      rec#322  <<< 0x03 MTU Response 247
rec#332  >>> 0x02 MTU Request   247      rec#340  <<< 0x03 MTU Response 247
rec#421  <<< 0x02 MTU Request   247      rec#425  >>> 0x03 MTU Response 247
rec#464  >>> 0x02 MTU Request   247      rec#466  <<< 0x03 MTU Response 247
```

**ATT MTU = 247. Confidence: HIGH.**

### 4.2 Independent corroboration from logcat

`phone_logcat_all.txt:35277`:

```
06-09 00:27:10.289 20357 20429 I bt_stack: [INFO:gatt_sr.cc(855)] MTU request PDU with MTU size 247
```

A completely separate artifact (Android Bluetooth stack) agrees. **Confidence: HIGH.**

### 4.3 The derivation chain

The decompiled app stores `maxCommunicationLength = mtu - 3`
(`BluetoothLeService.java:623`, in `onMtuChanged`):

```
ATT MTU                = 247
maxCommunicationLength = 247 - 3 = 244
chunkSize              = maxCommunicationLength - 3 = 241   (WriteCommandToBLE.java:2015)
0x27 packet length     = 3 + 241 = 244                        (WriteCommandToBLE.java:2058)
```

Every one of these matches the capture exactly: 4 223 packets of L2CAP length 247 / payload
241, plus one of 246 / 240, and the ACK model that only reproduces at `chunkSize = 241`.

**Note on units:** `maxCommunicationLength` (244) is *not* the ATT MTU (247) and *not* the
`0x27` PDU length (244 — coincidence, it equals `maxCommunicationLength`). The per-packet
payload is 241. `chunk = 240` (§6.4) is **wrong** for this device.

`maxCommunicationLength` is also settable from a `555`-characteristic reply
(`BluetoothLeService.java:442`) — not observed in this session.

---

## 5. The `26 01` config response, decoded

Raw 20 bytes (identical both times, `rec#480` and `rec#511`; `decoded_att.txt:17,29`):

```
26 01 00 00 00 00  00 f0  01 18  01  00 10 00 00  02  01 00 00 00
```

Decoded per `OnlineDialUtil.parsingDdialInformation` (`OnlineDialUtil.java:183-198`):

| Field | Offset | Raw | Value |
|---|---|---|---|
| `dialNumber` | 2–5 | `00 00 00 00` | 0 (no dial currently set) |
| `resolutionWidth` | 6–7 | `00 f0` | **240** |
| `resolutionHeight` | 8–9 | `01 18` | **280** |
| `screenType` | 10 | `01` | 1 |
| `dialMaxDataSize` | 11–14 | `00 10 00 00` | **1 048 576** (1 MiB) |
| `compatibleLevel` | 15 | `02` | 2 |
| `watchFaceCount` | 16 | `01` | 1 |
| (reserved) | 17–19 | `00 00 00` | – |

Consistency check: uploaded **1 017 742 ≤ 1 048 576** = `dialMaxDataSize`. Passes, with
30 834 bytes of headroom. **Confidence: HIGH** for the raw bytes; **HIGH** for the field
layout (matches the decompiled accessors exactly, and the values are self-consistent).

Caveat: the decompiled expressions for `getDialMaxDataSize` and `getDialNumber` contain
redundant `& 0xFF0000` / `& 0xFF000000` masks and a `<< GlobalVariable.THURSDAY` shift that
look like jadx artifacts. The plain big-endian reading is used here and is
self-consistent, but **MEDIUM** confidence that the original source is literally that.

---

## 6. Byte-for-byte comparison with the C# implementation

### 6.1 F1 — Flow-control deadlock on the final packet (**the serious one**)

`OnlineDialFlowPlanner.cs:31-33`:

```csharp
cumulativePayloadBytes = checked(cumulativePayloadBytes + packet.Length - HeaderSize);
var boundary = cumulativePayloadBytes / SectionReadyBoundary;   // 4096
var expectSectionReady = boundary > previousBoundary;
```

This is applied to **every** step, including the last data packet.

The decompiled app does **not** do this. In `sendSectionOnlineDialData`
(`WriteCommandToBLE.java:2031-2057`), the branch `if (r13 >= r4)` handles the final
partial section and returns after sending it — **the boundary check at lines 2081-2087 is
only reached for `r13 < r4`**, i.e. never for the trailing partial packet. Control then
goes straight to `isSendFinisCommand = true` and the `26 03 00` terminator.

**Consequence:** whenever the payload's total size ends inside a fresh 4 096-byte page, the
C# planner demands a `26 03 04` ACK that the firmware will never send. The upload hangs
forever waiting for it.

Offline sweep of the two algorithms (payload 1…50 000, against the real Java model):

| `maxCommunicationLength` | chunk | Payload sizes where C# waits on the **last** packet | of which round/4 KiB |
|---:|---:|---:|---|
| **244** (observed) | 241 | **14** | `4096, 8192, 12288, 16384` |
| 247 | 244 | 524 | `4096, 8192, 12288, 16384` |
| 250 | 247 | 540 | `4096, 8192, 12288, 16384` |
| 255 | 252 | 1 812 | `4096, 8192, 12288, 16384` |
| 103 | 100 | 44 | `4096, 8192, 12288, 16384` |

At the observed `maxCommunicationLength = 244` the trigger sizes are
`4096, 4097, 8192, 8193, 8194, 12288 … 16384`. **A 4 KiB dial file is an entirely
plausible watchface payload**, so this is reachable in practice, not a theoretical corner.

**The existing unit test locks the bug in.** `OnlineDialFlowPlannerTests.cs:22-32`:

```csharp
var packetPlan = OnlineDialPacketBuilder.Build(new byte[4097], 103);
var flow = OnlineDialFlowPlanner.Plan(packetPlan);
var ready = Assert.Single(flow.Steps.Where(step => step.ExpectSectionReady));
Assert.Equal(40, ready.Section);
Assert.Equal(4097, ready.CumulativePayloadBytes);
```

Offline replay: `payload = 4097`, `chunk = 100` → 41 packets (sections 0…40); cumulative at
section 40 is 4 097; `4097 / 4096 = 1 > 0` → **`ExpectSectionReady = true` on the last
data packet**. The Java model produces **zero** ACKs for this input. The test asserts
exactly the divergent value, so it passes while encoding the protocol error.

**Confidence: HIGH** — derived from the decompiled control flow, reproduced offline, and
consistent with the capture (the 1 017 742-byte upload is *not* a trigger size, which is
why it succeeded under the official app).

### 6.2 F2 — The C# classes are orphaned (**confirmed**)

Repo-wide search for consumers of the three `OnlineDial*` types returns matches in only
four files, all of them the classes themselves or their own unit tests:

- `kadran-studio-x/KadranStudio/Protocol/OnlineDialPacketBuilder.cs`
- `kadran-studio-x/KadranStudio/Protocol/OnlineDialFlowPlanner.cs`
- `kadran-studio-x/KadranStudio/Protocol/OnlineDialResponseParser.cs`
- `kadran-studio-x/KadranStudio.Tests/Protocol/*Tests.cs`

`KadranStudio/Services/BleService.cs` never references them. Its
`UploadWatchfaceAsync` (lines 130-182) is explicitly a **mock**: it fabricates two devices
(lines 50-66), uses a hard-coded `chunkSize = 512` (line 142), sleeps 15 ms per chunk
(line 161), and hard-codes `SpeedKBps = 12.5` (line 158). The class doc says so at
lines 8-10 and 127-128. `BleService.cs:17` also mislabels `26 02` as "Start OTA" while
`AGENTS.md` flags `26 02` as factory-reset-capable.

**There is no MTU negotiation, no `34F1` write, no `33F2` notification subscription, and no
`26 03 04` wait anywhere in the C# codebase.**

**Confidence: HIGH.**

### 6.3 F3 — Missing `26 01` / `26 02` handshake

The C# plan's first step is data section 0. The official app performs, in order:

1. `26 01` read config → 20-byte reply (used to learn resolution, max size, compat level)
2. `26 02` prepare → watch echoes `26 02` (144 ms RTT observed)
3. only then `27 0000`

`OnlineDialPacketPlan` / `OnlineDialFlowPlan` model none of this. Note the flow planner's
own doc comment claims it emits the full flow — it does not.

Whether the firmware *requires* `26 02` before accepting `0x27` is **not established**: no
capture sends `0x27` without it, and no negative test exists. That the official app always
does it is **HIGH** confidence; that it is mandatory is **MEDIUM**.

Also absent: `26 05` / `26 06` (select/activate a dial), which the app exposes as
`queryWhichWatchFaceInfo` / `setWhichWatchFace` (`WriteCommandToBLE.java:1232, 3004`) but
which do not appear in this capture.

### 6.4 F4 — Parser rejects valid watch traffic

`OnlineDialResponseParser.cs:18-19` throws unless the payload is **exactly 3 bytes**. The
watch emits, on `0x0014`:

| Payload | Bytes | Parser result |
|---|---:|---|
| `26 03 04` | 3 | `SectionReady` ✓ |
| `26 03 00` | 3 | `Finished` ✓ |
| `26 02` | **2** | **throws** |
| `26 01 00 … 00` | **20** | **throws** |

If the transport ever routes `0x0014` notifications into `Parse`, the 2-byte `26 02` echo —
which arrives 144 ms before the first data packet — throws. The observed `26 03 00` echo
*is* a real 3-byte `Finished`, so the `Finished` kind is justified; the other two are not
handled.

**Confidence: HIGH** for the byte lengths (measured); **MEDIUM** for the impact, since no
transport exists yet to route them (§6.2).

### 6.5 What the C# gets *right*

- `chunk = maxCommunicationLength - 3`, with the `< 1 → 240` fallback — matches
  `WriteCommandToBLE.java:2015-2018`. **HIGH.**
- `0x27` + big-endian 16-bit section + payload — matches lines 2058-2061. **HIGH.**
- Finish packet `26 03 00` — matches `utedayelse()` at lines 511-513. **HIGH.**
- The 4 096-byte ACK window and its `>` (strictly-greater) comparison — matches lines
  2081-2087. **HIGH.**
- The `expected ack sections` list is an **exact match** to all 248 observed ACKs for the
  captured payload. **HIGH.**

**F1 is the only substantive divergence, and the capture does not exercise it.**

---

## 7. Cross-implementation finding: `tools/ble_worker.py`

`tools/ble_worker.py` is a third implementation of the same protocol, and it carries the
identical F1 bug plus a chunk-size error:

| Line | Code | Problem |
|---:|---|---|
| 21 | `MTU_SIZE = 240` | Observed chunk is **241** (`MTU 247 − 3 − 3`). Hard-coded, never derived from the negotiated MTU. Off by one byte per packet. |
| 127 | `if bytes_sent // SECTOR_SIZE > (bytes_sent - len(chunk)) // SECTOR_SIZE or i == total_chunks - 1:` | The `or i == total_chunks - 1` term forces an ACK wait after the **last** chunk — same deadlock as F1. |
| 136 | `write_gatt_char(TX_OTA_CHAR, bytes([0x26, 0x03, 0x00]), response=False)` | Correct terminator, and correctly written to `34F1` (`0x0018`). |
| 74 | notify filter accepts `26 03 04` **or** `26 02` | Correct: the `26 02` echo is the prepare-ack. Matches the capture. |
| 18 | `RX_OTA_CHAR = '000033f2-…'` | Correct: ACK arrives on `33F2` (`0x0014`), matching the capture. |
| 97 | `write_gatt_char(TX_OTA_CHAR, bytes([0x26, 0x02]), response=False)` | Correct prepare, but sent on `34F1`; the capture shows the official app sending `26 02` on `33F1` (`0x0012`). |

`tools/watchface_studio.py` and `tools/upload_anim_test.py` contain the same
`SECTOR_SIZE = 4096` / `0x26 0x03 0x00` / `or i == total_chunks - 1` pattern.

Minor inconsistency worth noting: `tools/bind_and_fal.py:113,158` and
`tools/test_yc.py:33` label `26 03 00` as **"BATTERY"**. The capture shows `26 03 00` is
the dial-upload terminator. `att_summary.md:56-62` separately identifies the real battery
channel as `e5 11 00 XX` on `33F2`. The "BATTERY (26 03 00)" label is wrong.

**Confidence: HIGH** for the code reading; **MEDIUM** for whether `ble_worker.py` was ever
run successfully against hardware.

---

## 8. Missing evidence / open questions

| # | Gap | Why it matters | Status |
|---|---|---|---|
| M1 | **No app-level logcat.** `phone_logcat_all.txt` (10 MB) contains `bt_stack` (8 656 lines) and `bluetooth` (1 387) but **zero** matches for `BluetoothLeService`, `WriteCommandToBLE`, `OnlineDial`, or `maxcommunication`. | The app's own `progress = …,current = …,totalCount = …`, `等待BLE返回260304,section = …`, and `已经发送260300了` strings would directly corroborate the internal section counter and confirm the ACK model from the app side. | **Unrecoverable offline** — needs a new capture with the app's log level raised. |
| M2 | **Only one upload captured, one payload size.** 1 017 742 B is not an F1 trigger size. | The deadlock is proven by code reading + offline model, **not** by an observed hang. A 4 096-byte dial would confirm it on hardware. | Needs a live test (out of scope here). |
| M3 | **No negative/failure traffic.** No `26 03 01/02/03` error codes, no `27` retransmission, no `26 03 04` timeout, no CRC-failure case. | `OnlineDialUtil` defines `SEND_ONLINE_DIAL_CRC_FAIL = 3`, `SEND_ONLINE_DIAL_DATA_TOO_LARGE = 4`, `SEND_ONLINE_DIAL_SERIAL_NUMBER = 5`, `PREPARE_SEND_ONLINE_DIAL_DATA = 1`, `SEND_ONLINE_DIAL_SUCCESS = 2` — none observed. Error handling is entirely unverified. | Needs fault-injection captures. |
| M4 | **`26 05` / `26 06` never captured.** | Dial selection/activation is unimplemented and unobserved in C#. | Needs a "switch dial" capture. |
| M5 | **No `maxCommunicationLength` variation.** Only MTU 247 seen. The `555`-characteristic override (`BluetoothLeService.java:442`) was never exercised. | The `chunk < 1 → 240` fallback path is untested on hardware. | Needs a device that reports a low value. |
| M6 | **Single device, single firmware.** `RH303LDV002985` only. | Chunk size and ACK window may be device- or firmware-dependent. | Needs a second unit. |
| M7 | **`decoded_att.txt` has no timestamps.** Timing in §3.5 had to be recovered from the btsnoop directly. | Anyone reading only `decoded_att.txt` cannot see flow-control timing. | Recovered here; worth fixing in `tools/parse_btsnoop.py`. |
| M8 | **`0x26 0x01` config is queried twice** (rec#477, rec#506) with no upload in between. | Minor: unclear whether this is a retry, a UI refresh, or two independent code paths. | Not resolved. |

---

## 9. Recommended next steps

1. **Fix F1 first.** In `OnlineDialFlowPlanner.Plan`, suppress `ExpectSectionReady` on the
   final data step, mirroring the `r13 >= r4` early-return at
   `WriteCommandToBLE.java:2031-2057`. Then **change**
   `OnlineDialFlowPlannerTests.Plan_CrossesFourKilobyteBoundaryAtExpectedSection` to use a
   size that is *not* a trigger size, and add a regression test asserting that
   `payload = 4096` and `payload = 4097` produce **no** ACK expectation on the last step.
2. **Model the handshake.** Add `26 01` (config read) and `26 02` (prepare) to the plan, and
   carry the decoded fields (resolution, `dialMaxDataSize`, `compatibleLevel`,
   `watchFaceCount`) so the builder can reject oversized payloads before writing anything.
3. **Relax `OnlineDialResponseParser`** to return `Unknown` for lengths ≠ 3 rather than
   throwing, or add explicit cases for the 2-byte `26 02` and 20-byte `26 01` replies.
4. **Fix `tools/ble_worker.py`**: derive the chunk from the negotiated MTU (`247 − 3 − 3 =
   241`) instead of the hard-coded 240, and drop the `or i == total_chunks - 1` ACK term.
5. **Re-capture with app logging enabled** to close M1 — that single change would let the
   internal section counter and the `等待BLE返回260304` log lines confirm the ACK model
   from the app side, and would let a 4 KiB dial confirm F1 on hardware.
6. **Correct the docs.** `docs/RE_CSHARP_ONLINE_DIAL_FLOW_2026-09-26.md:5` describes the C#
   planner as tracking `(section + 1) * chunkSize`; the code tracks actual cumulative
   payload bytes. That difference *is* F1, and the doc currently hides it.

---

## Appendix A — Reproduction notes

`decoded_att.txt` is **UTF-16LE with BOM**; a naive UTF-8 read yields zero matches.

`btsnoop_hci_normalized.log` is a `btsnoop` file, datalink `0x03EA` (1002 = H4/HCI UART),
7 168 records. Record header is 24 bytes; **HCI is little-endian**; the
**timestamp is big-endian** with `hi` = seconds and `lo` = microsecond fraction. L2CAP CID
`0x0004` = ATT. ATT write opcodes carry a 2-byte attribute handle at PDU offset 1; the HCI
ACL connection handle (`0x0002`/`0x0003`, plus PB-flag bit 13 giving `0x2003`) is
*unrelated* to the GATT handle and must not be confused with `0x0012`/`0x0018`.

The payload is the concatenation of `payload[3:]` of each `0x27` value, in section order,
with no other processing.

## Appendix B — Primary evidence locations

| Claim | File | Locator |
|---|---|---|
| MTU 247 | `btsnoop_hci_normalized.log` | records 256, 261, 319, 322, 332, 340, 421, 425, 464, 466 (ATT opcodes 0x02/0x03) |
| MTU 247 (independent) | `phone_logcat_all.txt` | line 35277 |
| `26 01` config request/reply | `decoded_att.txt` | lines 16-17, 28-29 |
| `26 02` prepare + echo | `decoded_att.txt` | lines 139-140 |
| First `0x27` (section 0) | `decoded_att.txt` | line 141 |
| First `26 03 04` | `decoded_att.txt` | line 158 |
| Last `0x27` (section 4222) | `decoded_att.txt` | line 4611 |
| `26 03 00` + echo | `decoded_att.txt` | lines 4612-4613 |
| Chunking / contiguity summary | `att_summary.md` | lines 73-78 |
| Chunk formula | `WriteCommandToBLE.java` | 2015-2018, 2058-2061 |
| ACK window logic | `WriteCommandToBLE.java` | 2081-2087 |
| Final-section early return | `WriteCommandToBLE.java` | 2031-2057 |
| Terminator | `WriteCommandToBLE.java` | 511-513 |
| `26 01` / `26 02` senders | `WriteCommandToBLE.java` | 1244-1246, 1106-1108 |
| `maxCommunicationLength` from MTU | `BluetoothLeService.java` | 619-624 |
| Config field decode | `OnlineDialUtil.java` | 183-198 |
| C# chunk formula | `OnlineDialPacketBuilder.cs` | 17-19 |
| C# finish packet | `OnlineDialPacketBuilder.cs` | 41 |
| C# ACK window | `OnlineDialFlowPlanner.cs` | 31-33 |
| C# 3-byte-only parser | `OnlineDialResponseParser.cs` | 18-19 |
| C# test that locks F1 | `OnlineDialFlowPlannerTests.cs` | 22-32 |
| Python sibling of F1 | `tools/ble_worker.py` | 21, 127 |
| Mock BLE service | `Services/BleService.cs` | 8-10, 130-182 |
