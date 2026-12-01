# APK Online-Dial Upload: Complete Delay / Retry / ACK-Wait / MTU Analysis

**Date:** 2026-09-28
**Subject:** Every timing gate in the QCY companion app's online (custom) dial upload path,
derived from decompiled source, cross-checked against two independent BLE captures.
**Method:** read-only source analysis + read-only offline parsing of existing capture
artifacts. **No BLE was executed. No source, binary, firmware image, or capture artifact
was modified. Nothing was staged.** All throwaway parsers were written under
`C:\Users\feaz\AppData\Local\Temp\opencode\`.

---

## 0. Bottom line

> **The app does not throttle per packet. It applies a 20 ms pause once every 10 sections,
> and it blocks only on ACK boundaries — and of those three mechanisms, the ACK boundary is
> the only one that materially costs time.**

| Throttle mechanism | Applies to | Frequency (1 017 742 B dial) | Nominal cost | **Measured cost** | Share of wall time |
|---|---|---:|---:|---:|---:|
| `sendMessage` (no delay) | 3 577 of 4 222 inter-packet gaps | 84.7 % | 0 ms | 7.75 ms (Jun) / 15.45 ms (Sep) — **transport floor, not app** | 40.5 % / 55.4 % |
| `sendMessageDelayed(20)` — `r13 % 10 == 0` | 397 gaps | 9.4 % | 20 ms | **+12.600 ms** net (Jun) / **+4.203 ms** net (Sep) | 7.3 % / 1.7 % |
| ACK wait — no message posted, resumes on `26 03 04` | 248 gaps | 5.9 % | watch flash latency + 20 ms | **131.9 ms mean** (Jun) / **148.8 ms mean** (Sep) | **47.7 % / 37.2 %** |
| `utedaygoto` tail pause before `26 03 00` | 1 gap | – | 500 ms | **501.232 ms** (Jun) / **503.934 ms** (Sep) | 0.7 % / 0.5 % |
| `REDUCE_SPEED_SEND_ONLINE_DIAL_TIME` (100 ms) | 0 | 0 % | 100 ms | **never triggered** — `26 03 03` count = 0 | 0 % |

Direct answer to the three-way question:

- **Per packet? NO.** 84.7 % of inter-packet gaps have *no* app-requested delay at all
  (`this.mHandler.sendMessage(message2)` with zero delay, `WriteCommandToBLE.java:2092`).
- **Every 10 sections? YES — real, exact, and provable.** `r13 % 10 == 0` inserts
  `sendMessageDelayed(20)`. Both captures show a **razor-sharp 20 ms spike at exactly the
  1-in-10 positions** (p50 = 20.424 ms in June, 19.987 ms in September) against a
  7.75 ms / 15.45 ms baseline in every other residue class. This is direct positive proof
  from the wire, not inference from code.
- **Only on ACK boundaries? YES — and this is where the time actually goes.** 5.9 % of gaps
  consume 37–48 % of the wall clock. Watch-side flash latency (70–622 ms observed) dwarfs
  every app-side delay in the protocol.

The binding constraint is **not** the app. It is the BLE transport: the observed floor of
7.75 ms / 15.45 ms per packet is imposed below the app layer.

---

## 1. Evidence base

### 1.1 Source artifacts (read-only)

| File | Role |
|---|---|
| `jadx/output/classes5/sources/com/yc/pedometer/sdk/WriteCommandToBLE.java` (3 951 lines) | section sender, pacing logic, BLE4/BLE5 write path |
| `jadx/output/classes5/sources/com/yc/pedometer/sdk/BluetoothLeService.java` (5 400+ lines) | notification dispatcher, MTU negotiation, `26 03 xx` handling |
| `jadx/output/classes5/sources/com/yc/pedometer/dial/OnlineDialUtil.java` | delay constants |
| `jadx/output/classes5/sources/com/yc/pedometer/dial/OnlineDialTimeOut.java` | ACK timeout |
| `jadx/output/classes5/sources/com/yc/pedometer/utils/DeviceBusyLockUtils.java` | GATT busy lock |
| `jadx/output/classes5/sources/com/yc/pedometer/dial/PicUtils.java` | dial blob assembly, entry point |
| `jadx/output/classes4/sources/com/qcymall/.../dial/CustomDialInfoActivity.java` | UI driver |
| `jadx/output/classes5/sources/com/yalantis/ucrop/view/CropImageView.java` | supplies the 500 ms constant |

### 1.2 Capture artifacts (read-only, existing)

| Session | Records | Packets | Data-phase span | Timestamp integrity |
|---|---:|---:|---:|---|
| `recon/snoop_sessions/20260609_002616_official_dial_upload_small/btsnoop_hci_normalized.log` | 7 168 | 4 223 × `0x27` | 68.515 s | **0 backwards jumps in the whole file**; `0x27` stream strictly increasing |
| `recon/snoop_sessions/20260926_014106_official_dial_upload/btsnoop_hci_normalized.log` | 15 929 | 4 223 × `0x27` | 100.221 s | Correct `(ts_hi << 32) | ts_lo` decode is **strictly increasing** with zero backwards steps; the earlier “14 jumps” came from a buggy timestamp decode. |

Both sessions carry the identical 1 017 742-byte `Blue Dial.bin`
(SHA-256 `566adcd5…`), identical framing, identical 248 ACKs. They differ **only** in
per-packet transport latency — which is what makes the comparison in §5 so informative.

Both files are `datalink = 0x0001` (unencapsulated HCI). Record header 24 bytes;
HCI fields little-endian; **btsnoop timestamp is big-endian**, `hi` = seconds,
`lo` = microsecond fraction.

---

## 2. Constants — every hard number in the path

| Constant | Value | Where defined | Role |
|---|---:|---|---|
| `DELAY_SEND_ONLINE_DIAL_TIME` | **20 ms** | `OnlineDialUtil.java:11` (non-`final`, mutable) | the every-10-sections pause; also the post-ACK resume delay |
| `REDUCE_SPEED_SEND_ONLINE_DIAL_TIME` | **100 ms** | `OnlineDialUtil.java:14` | per-packet slow mode, only after `setReduceDialSpeed(true)` |
| `HONEY_CMD_TIMEOUT` | **3 000 ms** | `DeviceBusyLockUtils.java:4` | blocking GATT-busy wait; also the ACK timeout duration |
| `DEFAULT_IMAGE_TO_CROP_BOUNDS_ANIM_DURATION` | **500 ms** | `CropImageView.java:24` | `utedaygoto` — the pause before the final `26 03 00` |
| ACK page window | **4 096 bytes** | `WriteCommandToBLE.java:2081` | `r9 / 4096` |
| every-10 modulus | **10** | `WriteCommandToBLE.java:2091` | `r13 % 10` |
| `maxCommunicationLength` | **MTU − 3** | `BluetoothLeService.java:623` | negotiated; observed **244** |
| chunk | **`maxCommunicationLength − 3`** | `WriteCommandToBLE.java:2015` | observed **241** |
| chunk fallback | **240** | `WriteCommandToBLE.java:2017` | if `maxCommunicationLength < 4` |
| `0x27` PDU | **3 + chunk = 244 B** | `WriteCommandToBLE.java:2058-2061` | L2CAP 247 = negotiated ATT MTU exactly |
| busy-retry in `what=2` handler | **2 ms** | `WriteCommandToBLE.java:152` | poll while GATT write in flight |
| busy-retry in `what=5/6` handler | **40 ms** | `WriteCommandToBLE.java:197` | poll while GATT write in flight |
| failed-write retry | **20 ms, one attempt** | `WriteCommandToBLE.java:3909-3910` | in `writeChara5` |
| `isDeviceBusyLockTime` poll | **50 ms** | `DeviceBusyLockUtils.java:49` | blocking sleep inside a `while` |
| `requestMtu` value | **227** | `BluetoothLeService.java:3419` (`Opcodes.OP_IPUT_OBJECT_QUICK` = `0xE3`) | dead path — see §3.6 |
| `utedayfor` / `utedayconst` | 20 000 ms | `WriteCommandToBLE.java:76, 93` | **not** in the dial path (§3.7) |

---

## 3. Every sleep / delay / retry / ACK wait / MTU gate, in order

### 3.1 Entry: the watch's `26 02` echo is the trigger

```
writeChara({38,2})                      WriteCommandToBLE.java:1106  → 33F1  "26 02" prepare
   ↓ watch answers "26 02" on 33F2
BluetoothLeService.utedayvoid            :5215-5218  → onlineDialStatus(1)
CustomDialInfoActivity.handlerManager    :469-470    → PicUtils.syncCustomDialData()   (no delay)
WriteCommandToBLE.sendOnlineDialData     :1806-1817  → sendSectionOnlineDialData(0)
```

**No pre-roll delay anywhere.** Capture confirms: the first `0x27` follows the `26 02` echo
by **17 ms** (June) / **44 ms** (September) — one main-looper turn plus the transport floor.

### 3.2 The pacing engine — `sendSectionOnlineDialData` (`WriteCommandToBLE.java:2007-2101`)

The whole upload is a one-message-at-a-time state machine on the **main looper**
(`mHandler = new utedaydo(Looper.getMainLooper())`, line 84). Every packet costs two main-
looper messages: `what=6` (the actual GATT write) and `what=2` (compute the next section).

```
sendSectionOnlineDialData(r13):
  r12 = maxCommunicationLength - 3            // 241
  if r12 < 1 -> r12 = 240
  r4 = len / r12 ; r5 = len % r12
  if r13 >= r4:                                            // FINAL SECTION        (2031)
      if r13 == r4 and finish already sent:  26 03 00, removeMessages(2)          (2035)
      elif r5 != 0: write tail, sendMessageDelayed(what=2, utedaygoto = 500 ms)  (2040-2054)
      return
  write full 0x27 packet                                              (2058-2072)
  if r13 == r4-1 and r5 == 0:  sendMessageDelayed(what=2, 500 ms)   (2075-2079)
  elif ((r13+1)*chunk / 4096) != lastPage:                          (2081-2087)
        lastPage = new page
        OnlineDialTimeOut.setCommandTimeOut(1)   # 3000 ms CountDownTimer   -> NO message posted
        return                                             # resume happens on 26 03 04
  elif reduceDialSpeed:   sendMessageDelayed(what=2, 100 ms)   (2088-2090)
  elif r13 <= 0 or r13 % 10 != 0:  sendMessage(what=2)   # 0 ms   (2091-2093)
  else:                      sendMessageDelayed(what=2, 20 ms)          (2094-2098)
```

The `what=2` handler (`WriteCommandToBLE.java:147-168`):

```
if DeviceBusyLockUtils.getDeviceBusy():              # previous GATT write still in flight
     sendMessageDelayed(what=2, 2 ms) ; return        # 2 ms poll
NOsectionOnline++ ; sendSectionOnlineDialData(NOsectionOnline)
WatchSyncProgress((NOsectionOnline*100) / totalSections)
```

Note the 2 ms busy poll is an **anti-spin guard, not a throttle**: `DeviceBusy` is set
`true` immediately before `gatt.writeCharacteristic` and cleared in
`onCharacteristicWrite` (`BluetoothLeService.java:479-483`), so it is normally false by the
time `what=2` runs.

### 3.3 ACK wait — `26 03 04` (the only *blocking* gate)

Notification path: `0x26` on `33F2` → `BluetoothLeService.utedayvoid` (`:5208-5267`).

| Sub-code | Handler action | Line |
|---|---|---|
| `26 03 00` | `onlineDialStatus(2)` = "upload finished" | 5229-5231 |
| `26 03 01` | `onlineDialStatus(3)` = success, stop | 5233-5234 |
| `26 03 02` | `onlineDialStatus(4)` = too-large, stop | 5262-5263 |
| `26 03 03` | **breakpoint/resume.** `NOsectionOnline = requested − 1`; on the 2nd occurrence call `setReduceDialSpeed(true)` (→ 100 ms per packet from then on) | 5236-5245 |
| `26 03 04` | `OnlineDialTimeOut.cancelCommandTimeOut()`; `removeMessages(2)`; `sendMessageDelayed(what=2, 20 ms)` | 5246-5258 |

Timeout: `OnlineDialTimeOut` is a `CountDownTimer(3000, 1000)`
(`OnlineDialTimeOut.java:15`). `onFinish` (`:25-32`) logs
*"表盘计时器 超时了 … 当做发送数据段OK，发下一段"* and posts `what=2` after 20 ms.
**If an ACK is lost the app silently proceeds after 3 s** — there is no retry and no error
is surfaced to the UI. Cancelled on `26 03 04` and on any GATT state change
(`BluetoothLeService.java:518`).

### 3.4 Transport-level waits in the BLE5 write path

`writeCharaBle5` (`:3941-3946`) posts `what=6`; the handler (`:188-197`) retries every
**40 ms** while `DeviceBusy`; then `writeChara5` (`:3881-3939`):

1. `isDeviceBusyLockTime(HONEY_CMD_TIMEOUT)` — **a blocking `while` loop with
   `Thread.sleep(50)` for up to 3 000 ms** on the main thread
   (`DeviceBusyLockUtils.java:36-55`). If it times out, the app **drops the packet** and
   decrements `NOsectionOnline` (`:3901-3903`) so the next `what=2` re-sends the same
   section. A 3 s main-thread stall is possible.
2. `gatt.writeCharacteristic(...)` returns false → `Thread.sleep(20)` and **one** retry
   (`:3907-3914`).

Neither fired in either capture (no gaps attributable to them; the 0 ms-class max is
122.953 ms in September, all ACK-class).

### 3.5 Progress reporting quirk

`WatchSyncProgress` is called **only** from the `what=2` handler. The
`26 03 04` resume path calls `sendSectionOnlineDialData` **directly** (`:5250-5257`), so
the progress bar **skips** the 248 ACK-resumed sections and the displayed percentage
briefly lags. Cosmetic, but it means a captured `progress = N` value is not a reliable
section count.

### 3.6 MTU negotiation — the real chain, and a dead path

```
HCI  Exchange MTU  Request 247 / Response 247          observed in BOTH captures
   ↓
BluetoothLeService.onMtuChanged(status=0)              :619-624
    setMaxCommunicationLength(mtu - 3)                 = 244
   ↓
WriteCommandToBLE.sendOnlineDialData                   :1801/1815
    utedaythrows = SPUtil.getMaxCommunicationLength()  = 244
   ↓
sendSectionOnlineDialData: r12 = utedaythrows - 3      = 241   (chunk)
    packet = new byte[r12 + 3]                        = 244   (0x27 PDU)
    L2CAP = 244 + 3                                   = 247   == MTU exactly
```

Three distinct MTU sources exist; only the first is load-bearing here:

1. **`onMtuChanged`** (`:619-624`) — the normal Android path. Fired in both captures.
2. **A `555`-characteristic reply** (`:441-443`) that sets `maxCommunicationLength` from a
   2-byte big-endian field. Never exercised in either capture.
3. **`requestMtu(227)`** (`:3418-3420`, `Opcodes.OP_IPUT_OBJECT_QUICK` = `0xE3` = 227) —
   reached only from `utedayelse()` (`:3054-3088`) when the notify queue holds *exactly one*
   pending command and (`A0 == 0` or (`maxCommunicationLength <= 20` and `A0 < 5`)). It
   **never fired**: both captures show five (June) / two (September) MTU exchanges, all at
   **247**, and no 227. Android's own stack proposes 247 first, so the retry path is dead on
   a modern phone. *The 227 constant is a red herring for anyone reimplementing this.*

**MTU headroom is fully consumed.** chunk = MTU − 6 = 241 out of 244 usable bytes, i.e.
99.2 % utilisation. There is no padding to reclaim.

Link-layer Data Length Extension was negotiated to **251 octets / 1 064 µs = LE 2M PHY** in
both captures (`LE Data Length Change`, subevent `0x07`, raw `… fb 00 28 04 …`). A 247-byte
L2CAP PDU therefore fits in **one** link-layer PDU, so one `0x27` costs one TX slot plus the
peer's empty-ACK at the next connection event.

### 3.7 Delays that are present in the class but **not** in the dial path

Do not copy these into a reimplementation of the dial upload:

| Mechanism | Value | Used by | Not used by |
|---|---:|---|---|
| `utedaynew()` — `synchronized (c) { … c.wait(); }` with a 20 000 ms `Timer` fallback | **blocking, up to 20 s** | `sendFD()` (`:1545`), `sendAPDUToBLE()` (`:1267`, every 12th packet) | online dial |
| `REDUCE_SPEED_SEND_ONLINE_DIAL_TIME` | 100 ms/packet | only after `setReduceDialSpeed(true)` | never triggered here (`26 03 03` count = 0) |
| `DELAY_SYNC_WATCH_FACE_DATA_TIME` | 20 ms | `WatchFaceUtil.java:36` | **dead field** — no reader anywhere in the decompiled APK |
| `setSendDialDataTimeInterval(int)` | mutates 20 ms | no caller in the APK | 20 ms is the shipped value |
| `cSBpSendCalibrationCOOnSegments` retry msgs `what=3/4` | – | PP calibration | online dial |

---

## 4. Theoretical packet rate

Payload: **1 017 742 B** (`Blue Dial.bin`). chunk = 241. → **r4 = 4 222** full packets
(0…4221) + **r5 = 240 B** tail (section 4222) = **4 223 packets**.

### 4.1 App-requested pacing (the protocol's own budget)

| Class | Gaps | Delay each | Total |
|---|---:|---:|---:|
| `sendMessage` (immediate) | 3 577 | 0 ms | 0 |
| `r13 % 10 == 0` | 397 (422 candidates − 25 that are ACK sections) | 20 ms | **7.94 s** |
| ACK boundary | 248 | 20 ms + watch RTT | indeterminate |
| tail before `26 03 00` | 1 | 500 ms | **0.50 s** |

**Floor, ignoring the transport and assuming a zero-latency ACK:**
`7.94 + 0.50 = 8.44 s` → **500 pkt/s**, **117.8 KiB/s** payload (120.6 kB/s).
*This is unreachable. It is the app's own ceiling, not a design target.*

### 4.2 Transport ceiling (what actually binds)

Empirically measured per-packet floor `T` on the immediate class:

| Session | `T` (mean) | Implied burst rate | Implied burst payload rate |
|---|---:|---:|---:|
| 2026-06-09 | **7.751 ms** | 129.0 pkt/s | 30.4 KiB/s |
| 2026-09-26 | **15.447 ms** | 64.7 pkt/s | 15.2 KiB/s |

Both are consistent with **one `0x27` per BLE connection event** (7.5 ms and ~15 ms
intervals). The HCI log does **not** let the interval be read directly: the
`LE Connection Update Complete` events in both files are truncated to 9–10 bytes where the
spec requires 12, so `Conn_Interval_Min/Max` cannot be read reliably. Treat the interval
reading as **inference (MEDIUM confidence)** and the 7.75 / 15.45 ms floors as **measured
(HIGH confidence)**.

### 4.3 End-to-end with ACK stalls

| Scenario | Formula | Result |
|---|---|---|
| App ceiling (§4.1) | 7.94 + 0.50 | 8.44 s → **500 pkt/s** |
| + measured ACK stalls, transport free | 7.94 + 32.70 + 0.50 | 41.14 s → **103 pkt/s** |
| **Full model** (June) | 7.94 + 32.70 + 0.50 + 3 577×0.007751 | **68.87 s** |
| **Full model** (Sep) | 7.94 + 36.89 + 0.50 + 3 577×0.015447 | **100.58 s** |
| **Observed** (June) | first `0x27` → `26 03 00` write | **69.016 s** |
| **Observed** (Sep) | first `0x27` → `26 03 00` write | **100.725 s** |

**Model error: 0.15 s (0.2 %) in both sessions.** The model closes, so the attribution in
§5 is trustworthy.

### 4.4 Summary of the three rate regimes

| Regime | Rate | Governed by |
|---|---:|---|
| App ceiling (hypothetical) | 500 pkt/s / 118 KiB/s | `sendMessage` with 0 delay |
| Burst rate (non-ACK sections) | 129 pkt/s (Jun) or 65 pkt/s (Sep) | BLE connection event |
| **End-to-end average** | **61.6 pkt/s / 14.5 KiB/s** (Jun), **42.1 pkt/s / 9.9 KiB/s** (Sep) | watch flash latency at ACK boundaries |

---

## 5. Comparison with the confirmed capture behavior

### 5.1 The 20 ms every-10 spike is directly visible on the wire

Gaps before section `S`, grouped by `(S−1) mod 10`, with all >40 ms stalls removed
(independent of any model — the grouping uses only the section number read from the packet
header):

**2026-06-09 (baseline 7.751 ms)**

| `(S−1) mod 10` | n | mean | p50 | p90 |
|---|---:|---:|---:|---:|
| **0** | 398 | **20.351 ms** | **20.424** | 21.225 |
| 1 | 399 | 5.288 | 4.944 | 7.011 |
| 2 | 397 | 7.510 | 7.835 | 8.944 |
| 3–9 | ~397 each | 8.097 – 8.194 | 8.29 – 8.40 | 8.94 – 9.17 |

**2026-09-26 (baseline 15.447 ms)**

| `(S−1) mod 10` | n | mean | p50 | p90 |
|---|---:|---:|---:|---:|
| **0** | 398 | **19.650 ms** | **19.987** | 21.043 |
| 1 | 399 | 12.607 | 12.860 | 14.773 |
| 2–9 | 395–398 each | 15.63 – 15.99 | 16.38 – 16.70 | 17.85 – 18.09 |

The residue-0 median lands within ±0.5 % of the source constant `20` in **both** sessions.
The 20 ms delay is unambiguously real. The `n` is 398 rather than 397 because section 0 is
excluded by the `r13 <= 0` guard (`WriteCommandToBLE.java:2091`) but its gap still falls in
residue 0.

**Why the net cost is only 12.6 ms (June) and 4.2 ms (September), not 20 ms:**
the app's `sendMessageDelayed(20)` window partially overlaps the transport's own pacing. The
observable gap becomes `max(transport floor, app request)`, not their sum. In September the
floor is 15.45 ms, so a 20 ms request only buys +4.2 ms of extra waiting. **A reimplementer
that copies "20 ms every 10 packets" will faithfully reproduce the protocol and gain almost
nothing in wall time** — and on a slower link it could lose, because it would add a real
20 ms where the original had already absorbed it.

### 5.2 The ACK boundary is where the time is

| Metric | 2026-06-09 | 2026-09-26 |
|---|---:|---:|
| `26 03 04` count | 248 | 248 |
| Section step histogram | 246 × 17, 1 × 16 | 246 × 17, 1 × 16 |
| Model-predicted ACK sections (`((s+1)*241)/4096`) | **exact match, 248/248** | **exact match, 248/248** |
| ACK latency (last data pkt → notification) min / p50 / p90 / max | 70.64 / 101.78 / 138.13 / 191.01 ms | 70.74 / 117.86 / 131.13 / 622.22 ms |
| Stall gap (>40 ms) min / p50 / p90 / max / mean | 96.29 / 127.22 / 164.38 / 216.68 / **131.86 ms** | 50.53 / 145.72 / 158.96 / 654.90 / **147.23 ms** |
| **Total stall time** | **32.701 s = 47.7 % of 68.515 s** | **37.248 s = 37.2 % of 100.221 s** |
| `26 03 03` (resume / slow-mode) events | **0** | **0** |

The single 16-step is the exact arithmetic consequence of `17 × 241 = 4 097 > 4 096`: after
section 4 095 the cumulative offset is `4 096 × 241 = 987 136 = 241 × 4 096` exactly, so the
page counter advances by two in 16 sections.

The `0x27` window is **fully bimodal** — 3 577 gaps below 25 ms, 248 above 96 ms, nothing in
between. There is no intermediate "rate limiting" regime. **The protocol has exactly three
pacing regimes and they are cleanly separated in the capture.**

### 5.3 The 500 ms tail is the `utedaygoto` constant, confirmed

| Event | 2026-06-09 | 2026-09-26 |
|---|---:|---:|
| last `0x27` (section 4 222) → `26 03 00` write on `33F1` | **501.232 ms** | **503.934 ms** |
| `26 03 00` echo on `33F2` after the write | 87 ms | 74 ms |
| `26 02` prepare write → echo RTT | 144 ms | 639 ms |
| `26 02` echo → first `0x27` | 17 ms | 44 ms |

Code path: because `r5 = 240 ≠ 0`, the `26 03 00` is *not* sent on entry to the tail; the app
writes the 240-byte tail packet and then `sendMessageDelayed(what=2, this.utedaygoto)`
(`WriteCommandToBLE.java:2050-2053`, log line *"1最后一条延迟 500 ms, section = 4222"*).
`utedaygoto` is initialised to `CropImageView.DEFAULT_IMAGE_TO_CROP_BOUNDS_ANIM_DURATION`
(`:89`) = **500** (`CropImageView.java:24`). Measured 501.2 / 503.9 ms — a 0.25–0.8 %
overshoot, exactly what a `Handler` timer plus one main-looper turn produces.

Note the sibling branch at `:2075-2079` (*"0最后一条延迟 500 ms"*) fires when the payload
length is an exact multiple of 241. **A reimplementation must not skip the 500 ms pause
before `26 03 00`** — it is unconditional, in both tail shapes.

### 5.4 Transport floor varies 2× between sessions with identical app behaviour

Same phone app, same watch, same MTU 247, same chunk 241, same 4 223 packets, same 248
ACKs — but the per-packet floor moved from **7.75 ms** to **15.45 ms** and the total data
phase from 68.5 s to 100.2 s. Nothing in the app changed.

This is the single most important operational takeaway: **a PC-side uploader cannot assume
the phone's 68 s baseline.** Anything that relies on a fixed wall-clock budget will be
~46 % optimistic half the time. Derive the budget from the negotiated connection interval, or
simply measure.

### 5.5 An unexplained transport periodicity — do not misread it as app behaviour

The `(S−1) mod 10 == 1` bucket is *faster* than its neighbours in both sessions
(5.288 ms vs ~8.13 ms in June; 12.607 ms vs ~15.8 ms in September). This is a **transport**
artefact with a 10-packet period, present in the baseline class where the app requested
**zero** delay. It is not produced by any branch in `sendSectionOnlineDialData` and must not
be attributed to the 20 ms logic (which affects residue 0, not residue 1). Cause unknown;
candidate is a controller/watch ATT-buffer flush. Flagged as **OPEN**.

### 5.6 Full capture-verified timeline (2026-09-26, relative to first `0x27`)

| t | Event |
|---:|---|
| −0.683 s | `26 02` prepare written to `33F1` |
| −0.044 s | `26 02` echoed on `33F2` (639 ms RTT) |
| +0.000 s | first `0x27` (section 0) on `34F1` |
| +0.0 … +100.2 s | 4 223 `0x27` (Write-Without-Response, ATT op `0x52`, handle `0x0018`) interleaved with 248 `26 03 04` on `33F2` |
| +100.221 s | last `0x27` (section 4 222, 243 B) |
| +100.725 s | `26 03 00` written to `33F1` (503.934 ms after the last data packet) |
| +100.799 s | `26 03 00` echoed on `33F2` |

---

## 6. Implications for a PC-side uploader

1. **Chunk = negotiated ATT MTU − 6.** Derive it; never hard-code. On this device
   MTU 247 → chunk 241. (`tools/ble_worker.py`'s `MTU_SIZE = 240` is off by one and is
   already flagged in `RE_ONLINE_DIAL_CAPTURE_AUDIT_2026-09-26.md` §7.)
2. **ACK window is `cumulativePayloadBytes / 4096` with a strictly-greater comparison**, and
   the ACK expectation applies only to *full* sections — never to the trailing partial
   packet. (Known defect F1 in `OnlineDialFlowPlanner`.)
3. **Subscribe on `33F2`, not `34F2`.** The `26 03 04` ACK arrives on `33F2`
   (handle `0x0014`) while the payload goes out on `34F1` (handle `0x0018`).
4. **Sleep ~500 ms before `26 03 00`.** Unconditional, verified twice.
5. **Do not bother reproducing the 20 ms every-10 pause unless protocol fidelity is a goal.**
   It costs 1.7–7.3 % of wall time and, on a link slower than ~20 ms/packet, adds nothing.
6. **Budget 32–37 s of watch-side stall for a 1 MiB dial** (248 ACKs × 100–620 ms). This is
   irreducible from the phone side and dominates everything else.
7. **Make the ACK wait a real timeout with a real error.** The app swallows a lost ACK after
   3 000 ms and reports success anyway (`OnlineDialTimeOut.onFinish`). A reimplementation
   should not inherit that.
8. **The 100 ms slow mode exists for a reason but never triggered here.** If a reimplementation
   sees a resume/breakpoint notification (`26 03 03`), it should support throttling and
   re-sending the requested section — the app does this at `:5236-5245` and then degrades to
   100 ms/packet.
9. **The upload is write-only.** No read-back exists; `26 03 00`/`26 03 01` are the only
   success signals.

---

## 7. Corrections to prior documentation

| Doc / location | Prior claim | Correction |
|---|---|---|
| `RE_ONLINE_DIAL_CAPTURE_AUDIT_2026-09-26.md` §3.5, "Gap histogram" | `3 ms ×44, 4 ms ×277, 5 ms ×3 901` | Internally inconsistent: those three buckets sum to exactly 4 222 (all gaps) but their mean would be ~5 ms, contradicting the same paragraph's mean of 16.228 ms. Re-derivation of the 4 222 gaps gives a **bimodal** distribution: 3 577 in 3–12 ms (mode 8–9 ms) + 397 at ~20 ms + 248 at 96–217 ms. The p50 / p90 / max / mean figures in that section are **correct** and were independently reproduced (8.35 / 20.50 / 216.68 / 16.23 ms). |
| `RE_ONLINE_DIAL_CAPTURE_AUDIT_2026-09-26.md` §3.5, "the ~4–5 ms floor is the Android GATT write cadence" | speculative | The floor is **7.75 ms** for the non-delayed class in the same capture, not 4–5 ms. The 4–5 ms values are the low tail only. |
| §3.5 confidence note | "MEDIUM for attributing the 4–5 ms floor to the GATT stack" | Resolved: the floor is transport-imposed, and it is **session-variable** (7.75 ms vs 15.45 ms for identical traffic). A new session — `20260926_014106_official_dial_upload` — was found and analysed; it is a second, independent confirmation of the framing and of the 248-ACK model, and adds the 500 ms tail measurement. |
| `RE_ONLINE_DIAL_CAPTURE_AUDIT_2026-09-26.md` §1.2 | 12 snoop sessions enumerated | There are now **14**; `20260926_012036_official_dial_upload` and `20260926_014106_official_dial_upload` are newer. Only the latter contains a usable `btsnoop_hci_normalized.log`. |

No correction to §3.4 (the 248-ACK / 4 096-byte-window model) — it was independently
re-derived from the raw file and reproduces **exactly**, in both captures.

---

## 8. Reproduction notes

Parse each `btsnoop_hci_normalized.log` as:

```
global header : b"btsnoop\0" | version:4 BE | datalink:4 BE          (datalink = 0x0001)
record header : origLen:4 BE | incLen:4 BE | flags:4 BE | drops:4 BE
                tsHi:4 BE (seconds) | tsLo:4 BE (microseconds)      = 24 bytes
packet        : HCI indicator byte (0x01 CMD, 0x02 ACL, 0x04 EVT)
  ACL         : handleFlags:2 LE | dataLen:2 LE | l2capLen:2 LE | cid:2 LE
  ATT (cid 4) : opcode | [handle:2 LE for 0x12/0x52/0x1B] | value
```

Classify on the ATT opcode, not on the HCI direction flag:

| What | Opcode | Handle | Value predicate |
|---|---|---|---|
| dial data | `0x52` (Write Without Response) | `0x0018` | `v[0] == 0x27` |
| prepare | `0x12` (Write Request) | `0x0012` | `v[:2] == 26 02` |
| config read | `0x12` | `0x0012` | `v[:2] == 26 01` |
| finish | `0x12` | `0x0012` | `v[:3] == 26 03 00` |
| ACK | `0x1B` (Notification) | `0x0014` | `v[:3] == 26 03 04` |
| resume/slow-mode trigger | `0x1B` | `0x0014` | `v[:3] == 26 03 03` |
| MTU | `0x02` / `0x03` | – | – |

Sanity checks that must hold before trusting any timing analysis on a new capture:

1. `0x27` packet count == `ceil(payload / (mtu − 6))`.
2. Section numbers are contiguous `0 … n−1` with no gaps or duplicates.
3. `sum(len(v) − 3 for v in dial) == payload length`.
4. The `0x27` timestamp sequence is **strictly increasing**. Decode btsnoop timestamps as
   `(ts_hi << 32) | ts_lo`; the earlier `ts_hi * 1e6 + ts_lo` formula produced false
   backwards jumps at block boundaries.
5. `sum(app delays) + Σ(stall gaps) + N_immediate × T ≈ observed span` (§4.3).

Throwaway parsers used for this document (not part of the repository):
`re_dial_timing_20260928.py`, `re_dial_timing2.py`, `re_dial_le.py`, `re_dial_mod10.py`,
all under `C:\Users\feaz\AppData\Local\Temp\opencode\`.

---

## 9. Open questions

| # | Question | Status |
|---|---|---|
| Q1 | What exactly sets the 7.75 / 15.45 ms per-packet floor — connection interval, controller TX-buffer limit, or Android GATT queue depth? | **OPEN.** `LE Connection Update Complete` events in both files are truncated (9–10 B where 12 B are required), so the interval is unreadable. The floors themselves are **measured**. |
| Q2 | Why does the residue-1 baseline bucket run ~2.8 ms faster than residues 2–9? | **OPEN.** A 10-packet-periodic transport artefact in the class where the app requested 0 ms. Not attributable to any source branch. |
| Q3 | Why is the June ACK class 131.9 ms mean but the September one 148.8 ms, for the same watch and payload? | **OPEN.** Watch-side flash/erase timing. |
| Q4 | Is the 3 000 ms ACK timeout ever reached in practice? | **OPEN.** Requires fault injection. If it is, the app reports success while having silently dropped an ACK. |
| Q5 | Do `26 03 01` / `26 03 02` / `26 03 03` ever appear? | **OPEN.** Zero occurrences in both captures. The resume/resume-slow-mode path is entirely unexercised. |
| Q6 | Does the 500 ms tail pause matter functionally, or is it cosmetic? | **OPEN.** It is unconditional in the source and reproduced to 0.8 % in two captures, but no negative test exists. |
