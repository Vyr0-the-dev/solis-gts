# uRPC / FAL Reachability Audit — 2026-09-29

**Target:** QCY Watch GTS (WA22GTSA), BLE MAC `78:02:B7:E1:28:10`, firmware `RH303LDV002985`
**Scope:** Primary-source (APK/JADX) and existing capture analysis only. **No live BLE, no writes, no protected artifacts touched.**
**Question:** Is the APK's uRPC/FAL stack reachable over BLE on this watch?

---

## Verdict (read this first)

> **(a) uRPC/FAL is NOT reachable over BLE on this watch — CONFIRMED.**
>
> Confidence: **High** (source-complete + capture-complete negative).
>
> This is a **stronger** negative than the historical "dead or internal-only" reading.
> The audit closes the boundary question the evidence ledger left open: the uRPC stack
> is **fully live in the phone app**, it **is** bridged to a real `BluetoothGatt`
> write, but it is bridged onto a **different GATT service (`0800`/`0813`/`0814`)**
> that the WA22GTSA **does not expose**, and it is reached only for a **different
> model family** (`modelId & 0xF000 == 0xC000`) that is not the GTS. The GTS
> dispatches to the UTE/Yucheng path, where no 0xFC framing exists at all.

The historical verdict is **upgraded, not reversed**. Three previously "unresolved"
items are now resolved with primary-source citations (§1–§2).

---

## 1. Where the uRPC stack actually runs, and whether it bridges to GATT

### 1.1 The uRPC stack is an on-device CPython runtime inside the APK — not a dex

`assets/python/urpc/**` is **asset data**, not Java/Kotlin. It is a bundled
RT-Thread "PersimWear" CPython SDK shipped inside the APK and executed through
a native library:

| Item | Path |
|---|---|
| uRPC source | `recon/qcy_apk/qcy_unzipped/assets/python/urpc/**` (`src/urpc.py`, `services/fal.py`, `services/file.py`, `services/shell.py`, `services/sfud.py`, `services/sal.py`, `services/httpclient.py`, `server/daemon.py`) |
| MCF link layer | `recon/qcy_apk/qcy_unzipped/assets/python/mcf/**` (`mcf/link/link.py`, `mcf/link/char_dev.py`, `mcf/trans/d2d.py`) |
| CPython interpreter | `recon/qcy_apk/qcy_unzipped/lib/arm64-v8a/libpython3.11.so` (5,148,008 B) |
| JNI bridge lib | `recon/qcy_apk/qcy_unzipped/lib/arm64-v8a/libpersimwear.so` (129,352 B) |

**MCF frame layout (primary source):** `assets/python/mcf/link/link.py:29-35`

```
29: MCF_FRAME_HEAD = bytes.fromhex('FC')
30: MCF_FRAME_END_SIGN = bytes.fromhex('CF')
32: MCF_FRAME_HEAD_LEN = 5
33: MCF_FRAME_TAIL_LEN = 1
35: MCF_FRAME_MIN_LEN  = MCF_FRAME_HEAD_LEN + MCF_FRAME_TAIL_LEN + MCF_FRAME_ACK_LEN
```

So the wire frame is `FC <len_hi> <len_lo> <frame_id> <reserved=00> [payload] <crc_hi crc_lo> CF`.
Note the **reserved byte is `0x00`** in this implementation
(`link.py:222` `frame.append(0)`), while the task's target pattern assumed `01`.
The scan in §3 therefore accepted **both** `0x00` and `0x01` in that slot.

**FAL is a client-side RPC caller, not a service host.**
`assets/python/urpc/services/fal.py:45-52` issues `fal_partition_find` **over uRPC to
a remote daemon** (`self.rpc.exec_ffi_func(self.daemon_id, "fal_partition_find", ...)`).
The phone is the RPC *master*; the watch would be the daemon.

### 1.2 Dex modules — the Java side that owns the bridge

| JADX dir | dex file | Relevant classes |
|---|---|---|
| `jadx/output/classes4` | `classes4.dex` | `com.realthread.persimwear.module.URPC`, `PyLpc`, `JavaLpc`, `PyBridge`; `com.realthread.persimwear.WearService`, `PersimWear`; `impl.WriteCallback`; `com.qcymall...watchmodel.QcWearWatchManager` |
| `jadx/output/classes2` | `classes2.dex` | `com.qcteam.protocol.apiimpl.rtt.RttManager`, `...rtt.device.RttDevice` |
| `jadx/output/classes3` | `classes3.dex` | `com.qcteam.bt.BluetoothProfileBLE`, `BaseBluetoothProfile`, `OnProfileWriteListener`, `OnProfileReadListener` |
| `jadx/output/classes5` | `classes5.dex` | `com.yc.pedometer.sdk.WriteCommandToBLE`, `com.yc.pedometer.utils.UUIDUtils` (**UTE/GTS path**) |

(`jadx/output/classes0` is a merged/duplicate output; `classes1` is `classes.dex`;
`uteif.java` carries a `classes6.dex` tag — the APK has 7 dex files.)

### 1.3 YES — a bridge exists. Here is the complete chain, with citations.

**Step 1 — native JNI shim** (`jadx/output/classes4/sources/com/realthread/persimwear/module/URPC.java`):

```java
13:    static {
14:        System.loadLibrary("persimwear");
15:    }
17:    public static native int init();
19:    public static native int portingInput(byte[] bArr);   // RX: BLE bytes -> uRPC
21:    public static native int setPortingCallback(WriteCallback writeCallback); // TX
23:    public static native int startServer(String str);
```

**Step 2 — service wires the callback and declares the link as "UART"**
(`.../persimwear/WearService.java`):

```java
57:    public void inBluetooth(final byte[] bArr) {      // RX path
61:                URPC.portingInput(bArr);
...
66:    public Promise noticeBluetoothConnected(final Integer num) {
72:                    URPC.setPortingCallback(WearService.this.b);   // TX path
77:                    jSONObject.put("type", "UART");                // link type
79:                    jSONObject.put("mtu", num);
80:                    ExecService.execPyLpc("daemon_connected", jSONObject);
```

`persimwear/impl/WriteCallback.java:3-5` — the single-method seam:
```java
public interface WriteCallback { int writeByte(byte[] bArr); }
```

**Step 3 — Python side confirms the frame is emitted to BLE**
(`assets/python/mcf/link/char_dev.py:83-119`, `:331-333`):
`MCFLinkDeviceChar.__send()` builds `FC … CF`, splits to MTU, and calls
`g_output_callback(sub_frame)`, installed by `porting_set_output_callback()`.

Note `daemon.py:47` registers the device with `BLE_GATT_DATA_FRAME_SIZE` as its MTU —
i.e. this code was **explicitly written for a BLE GATT data frame size**, even though
the link-type enum labels it `UART`.

**Step 4 — callback binding** (`classes2/.../RttManager.java`):
```java
118:        PersimWear.setWriteCallback(new WearCallbackHelper.WriteBluetooth() {
119:            public final int writeByte(byte[] bArr) {
120:                return RttManager.a(RttManager.this, bArr);
...
140:    public static final int a(RttManager rttManager, byte[] bArr) {
142:        OnProfileWriteListener onProfileWriteListener = rttManager.c;
145:            onProfileWriteListener.onWrite(bArr);
```
And RX (`RttManager.java:86-91`):
```java
87:            public void onRead(byte[] bArr) {
89:                PersimWear.readBluetooth(bArr);
```

**Step 5 — the actual `BluetoothGatt.writeCharacteristic`**
(`classes3/sources/com/qcteam/bt/BluetoothProfileBLE.java`):
```java
331:    public final void j() {                        // TX queue drain
358:            bluetoothGattCharacteristic2.setValue(command5.b);
363:            bool = Boolean.valueOf(bluetoothGatt.writeCharacteristic(command6.a));
...
415:    public void a(byte[] bArr) {                   // enqueue, writes to this.n (TX char)
421:            command.a = this.n;
422:            list.add(command);
```

`this.n` is the **TX characteristic**, resolved at service discovery
(`BluetoothProfileBLE.java:196-206`): `service.getCharacteristic(f)` where `f` = TX UUID.

**Conclusion for Q1:** A complete, working bridge exists —
`CPython/uRPC → 0xFC MCF framing → WriteCallback → OnProfileWriteListener →
BluetoothProfileBLE → bluetoothGatt.writeCharacteristic()`. This is **not**
"SDK assets nobody calls."

### 1.4 WHICH characteristic — the decisive finding

**The bridge does NOT use 33F1/33F2/34F1/34F2.** The UUIDs come from
`classes4/sources/com/qcymall/earphonesetup/v3ui/mamager/watchmodel/QcWearWatchManager.java:463-469`:

```java
463:        public final QcUuid getUuidInfo() {
465:            qcUuid.setServiceUuid("00000800-0000-1000-8000-00805f9b34fb");
466:            qcUuid.setRxCharacteristicUuid("00000813-0000-1000-8000-00805f9b34fb");
467:            qcUuid.setTxCharacteristicUuid("00000814-0000-1000-8000-00805f9b34fb");
468:        }
```

Propagated verbatim to the profile builder (`QcWearWatchManager.java:533-544`):
```java
539:        createDeviceBuilder.setType(ProtocolModeEnum.RT_THREAD.getType());
540:        createDeviceBuilder.setBleDevice(true);
541:        createDeviceBuilder.setServiceUuid(uuidInfo.getServiceUuid());
542:        createDeviceBuilder.setRxCharacteristicUuid(uuidInfo.getRxCharacteristicUuid());
543:        createDeviceBuilder.setTxCharacteristicUuid(uuidInfo.getTxCharacteristicUuid());
```
→ `BaseBluetoothProfile.Builder.build()` (`classes3/.../BaseBluetoothProfile.java:56-63`)
assigns `d=serviceUuid, e=rx, f=tx` → `BluetoothProfileBLE` writes to `f` = **`00000814`**.

| Path | Service | TX (write) | RX (notify) | Used by |
|---|---|---|---|---|
| **uRPC / RT-Thread** | `00000800` | **`00000814`** | `00000813` | `QcWearWatchManager` → `RttDevice` |
| UTE/Yucheng control | `000055ff` | `000033f1` | `000033f2` | `WriteCommandToBLE` (GTS path) |
| UTE/Yucheng dial/OTA | `000056ff` | `000034f1` | `000034f2` | `WriteCommandToBLE` (GTS path) |

UTE UUIDs — `classes5/sources/com/yc/pedometer/utils/UUIDUtils.java:10-15`:
```java
10:    public static String ONLY_READ_UUID      = "000033f2-0000-1000-8000-00805f9b34fb";
11:    public static String ONLY_READ_UUID_5    = "000034f2-0000-1000-8000-00805f9b34fb";
12:    public static String ONLY_WRITE_UUID     = "000033f1-0000-1000-8000-00805f9b34fb";
13:    public static String ONLY_WRITE_UUID_5   = "000034f1-0000-1000-8000-00805f9b34fb";
14:    public static String SIMPLE_SERVICE_UUID   = "000055ff-0000-1000-8000-00805f9b34fb";
15:    public static String SIMPLE_SERVICE_UUID_5 = "000056ff-0000-1000-8000-00805f9b34fb";
```
`WriteCommandToBLE.writeChara4()` (`:3854`) targets **only** `000033f1`;
`writeChara5()` (`:3898`) targets **only** `000034f1`. Neither ever considers `0814`.

### 1.5 And the GTS is never routed to that path

Device→manager dispatch, `classes4/.../QCYWatchManager.java:550-560`:

```java
550:            if ((this.curWatchBean.getModelId() & 61440) == 32768) {
551:                this.watchManagerInterface = UTEPedManager.getInstance();     // <-- UTE, 0x8000
552:            } else if ((this.curWatchBean.getModelId() & 61440) == 36864) {
553:                this.watchManagerInterface = EAWatchManager.getInstance();
554:            } else if ((this.curWatchBean.getModelId() & 61440) == 40960) {
555:                this.watchManagerInterface = JLWatchManager.Companion.getInstance();
556:            } else if ((this.curWatchBean.getModelId() & 61440) == 45056) {
557:                this.watchManagerInterface = UTEWatchManager.getInstance();
558:            } else if ((this.curWatchBean.getModelId() & 61440) == 49152) {
559:                this.watchManagerInterface = QcWearWatchManager.Companion.getInstance();  // <-- uRPC, 0xC000
560:            }
```

Guard predicates (family = `modelId & 0xF000`):

| Manager | Predicate | Family | Citation |
|---|---|---|---|
| `UTEPedManager` | `& 61440 == 32768` | `0x8000` | `UTEPedManager.java:426-428` |
| `QcWearWatchManager` | `& 61440 == 49152` | `0xC000` | `QcWearWatchManager.java:459-461` |

The GTS is `modelId 35572` (`35572 & 0xF000 == 0x8000`) — corroborated in-APK by
`BindWatchManager.java:48` `MODEL_ID_S2_V2 = 35572` and
`QCYWatchManager.java:6078` `modelId == 35569 || 35570 || 35572 || 35571` (the "S2" family),
and matching the ledger's "Model `35572` routes to UTE path"
(`docs/RE_EVIDENCE_LEDGER_2026-09-26.md:42`).

**→ The GTS dispatches to `UTEPedManager` (UTE). `QcWearWatchManager` (uRPC/`0800`)
is a mutually exclusive branch for `0xC000` devices. The uRPC bridge is never
constructed for this watch.**

The `ProtocolModeEnum` also has exactly one member — `RT_THREAD`
(`classes2/sources/com/qcteam/protocol/api/ProtocolModeEnum.java:8-9`) — confirming
`com.qcteam.protocol` is an RT-Thread-only subsystem, not a shared UTE layer.

---

## 2. Does any Java/Kotlin code write the 0xFC MCF marker to a GATT characteristic?

### **No. Explicitly none.**

Exhaustive scan of `jadx/output/classes5` and `classes4` (the task-specified modules),
extended to all six JADX output dirs, for every representation of byte `0xFC`:

- Java byte literal `-4` at array position 0 (`{-4, …}`)
- decimal `252`
- hex `0xFC`
- symbol `MCF_FRAME_HEAD`

**Result: 0 hits that construct an MCF frame.**

The 5 apparent matches are all false positives, enumerated for completeness:

| Location | Code | Why not MCF |
|---|---|---|
| `classes5/.../WriteCommandToBLE.java:929` | `writeChara(new byte[]{-4, -3});` | `-4`=`0xFC`, but it is a **UTE opcode 0xFC** (`turn-wrist calibration` request) on `33F1`; 2 bytes, no length/CRC/`CF` tail |
| `classes5/.../WriteCommandToBLE.java:3060` | `writeChara(new byte[]{-4, 1});` | same — start calibration |
| `classes5/.../WriteCommandToBLE.java:3094` | `writeChara(new byte[]{-4, 0});` | same — stop calibration |
| `classes5/.../BluetoothLeService.java:4155` | `case Opcodes.OP_UNUSED_FC` | Dalvik `switch` label on opcode `252`; a **receiver**, not a writer |
| `classes4/.../HttpSSLUtils.java`, `CRC8.java`, `DownloadingState.java` | `252` | unrelated constants (base64 tables, CRC, chunk size) |

**The 0xFC marker never appears in decompiled Java at all.** It exists only inside the
CPython interpreter: `assets/python/mcf/link/link.py:29` (`MCF_FRAME_HEAD`) and
`char_dev.py:28` (`MCF_UART_FRAME_HEAD`), injected into the native runtime by
`libpersimwear.so`. Java never sees, builds, or inspects an MCF frame — it only
moves opaque `byte[]` blobs across `WriteCallback.writeByte` / `URPC.portingInput`.

**Opcode path (for completeness):** the only characteristic reachable by uRPC frames
is `00000814` (write-without-response, `setWriteType(1)` at `BluetoothProfileBLE.java:206`),
inside service `00000800`, and it is only reached through
`QcWearWatchManager` → `RttDevice.connect()` (`RttDevice.java:107-114`).

---

## 3. Capture scan — 0xFC frames and uRPC/D2D signatures in `recon/snoop_sessions/**`

### Method

Reimplemented the repo's decoder semantics verbatim from `tools/parse_btsnoop.py:131-200`:
btsnoop v1 records → ACL (`0x02`) → require `L2CAP CID == 0x0004` (ATT) → ATT PDU;
payload = `att[3:]` for opcodes `0x12/0x52/0x1B/0x1D`, `att[1:]` for `0x0B`.
MCF match rule: `buf[i]==0xFC` ∧ `8 ≤ len ≤ n` ∧ `buf[i+4] ∈ {0x00,0x01}` ∧ `buf[i+len-1]==0xCF`.

**Scanner validated by positive control** — results reproduce the repo's own
`att_summary.md` exactly: `20260609_002616` → 4,224 `>>> WCMD h=0018` / 350 `<<< NOTIFY h=0014`
/ 42 `>>> WREQ h=0012`; top prefixes `2700…2710` (the 0x27 dial sections) and `2603` (ACKs).
No false negatives are possible from a parser that reproduces those counts.

### Results

| Capture (btsnoop) | ATT pkts | `33f1` | `33f2` | `34f1` | `34f2` | **0xFC frames** | **uRPC sigs** |
|---|---:|---:|---:|---:|---:|---:|---:|
| `20260608_223836_baseline_connect_idle` (4 files) | 0 | – | – | – | – | **0** | **0** |
| `20260608_225545_find_watch_from_app` | 0 | – | – | – | – | **0** | **0** |
| `20260608_234519_payload_validation_find_watch` | 177 | 42 | 124 | 1 | 6 | **0** | **0** |
| `20260609_000303_baseline_connected_idle_payload` | 181 | 44 | 126 | 1 | 6 | **0** | **0** |
| `20260609_001144_official_dial_gallery_open_payload` (×2) | 129 / 181 | 39 / 44 | 80 / 126 | 1 / 1 | 5 / 6 | **0** | **0** |
| `20260609_002616_official_dial_upload_small` | 4,629 | 42 | 350 | 4,224 | 5 | **0** | **0** |
| `20260926_014106_official_dial_upload` | 4,638 | 57 | 344 | 4,228 | 5 | **0** | **0** |
| **TOTAL** | **9,935** | 282 | 1,183 | 8,456 | 33 | **0** | **0** |

**Counts: 0xFC-framed ATT payloads = 0. `D2D`/uRPC signature strings = 0.**

Signatures searched (case-insensitive, in decoded ATT payloads): `_link_up`, `_dev_info`,
`_ping`, `fal_partition`, `ffi`.

Cross-checks:
- **Text artifacts** (`decoded_att*.txt`, 9,405 parsed payloads across 12 files): **0** 0xFC, **0** signatures.
- **`logs/*.log`** (4 more btsnoop files, 2,856 extra ATT packets): **0** 0xFC.
- **Raw `FC`…`CF` byte adjacency**: 20 raw-file coincidences, **none of which are decoded
  ATT frames** on any handle (they fall inside bulk dial-image bytes and HCI headers).

### Two important disambiguations

**(a) `D2D(...)` in `decoded_att.txt` is a PARSER ARTIFACT, not real D2D traffic.**
`tools/parse_btsnoop.py:67-71` emits a `D2D(s=…,d=…,id=…,t=…)` label on **every** ATT
payload ≥ 4 bytes, unconditionally:
```python
68:    if len(data) >= 4:
69:        src, dst, pid, attr = data[0], data[1], data[2], data[3]
70:        pkt_type = (attr >> 6)
71:        results.append(f"D2D(s={src},d={dst},id={pid},t={pkt_type})")
```
That is why `330201687519` is tagged `D2D(s=51,d=2,...)` — it is the **UTE bind command
`33 02 01 68 75 19`**, misread through an MCF-D2D template. **These labels must not be
cited as uRPC evidence.** My scan therefore tested raw bytes, not these labels.

**(b) `MCF` strings in `phone_logcat_all.txt` are Samsung's Multi-Channel Framework.**
Examples: `[MCFSDK_bluetooth_1.2.4010]_McfContext`, `[MCFServer]_McfMainController`,
`MCFQS :`, `MESSAGE_DO_BIND_WITH_MCFSERVER` — all from Samsung's Nearby/Share Live stack
on the phone. **Zero** RT-Thread MCF log lines appear.

### The GATT surface — service `0800` was never present

Every `01_preflight.txt` (13 sessions) contains the identical service inventory.
The token `00000800` / `00000813` / `00000814` **never appears in any of them.**
The only non-standard service exposed is:
```
Service: handle=0x002c, end_handle=0x0040, uuid=0000d0ff-3c17-d293-8e48-14fe2e4da212
```
(d0ff — the RealSil DFU service). The device simply **does not publish `0800`**, so the
uRPC bridge has nothing to connect to even if it were instantiated.

---

## 4. Comparison with historical negative probes

| Prior statement | Source | Status now |
|---|---|---|
| "APK Python assets include powerful uRPC-style FAL/file/shell services, but these appear to be **SDK-side tooling assets** rather than confirmed watch BLE services" | `docs/FIRMWARE_URPC_FAL_COMMUNICATION_RESEARCH.md:51` | **Refined, partly corrected.** They are *not* dead assets — they are **live, wired, production** (`URPC.setPortingCallback` at `WearService.java:72`). But they are bound to a **different device family and a different GATT service**, so the practical conclusion ("not a BLE service for this model") **stands and is now proven by routing + service-absence rather than inferred**. |
| "Existing tools and logs already tried MCF/uRPC-style traffic on `33f1`, `34f1`, `6101`, and encrypted-looking channels. Recurring result is timeout, silence, or non-useful responses" | `docs/FIRMWARE_URPC_FAL_COMMUNICATION_RESEARCH.md:55` | **Superseded by a stronger explanation.** The probes failed not because the watch silently ignores 0xFC, but because **0xFC frames were sent on the wrong characteristics**. The app never sends 0xFC on `33F1`/`34F1`; it sends raw UTE opcodes there and reserves 0xFC framing for `0814`. Retrying the same negative probes is pointless. |
| "uRPC/FAL-over-BLE should be treated as a **dead or internal-only path** unless a new official-app capture shows the missing handshake or routing layer" | `docs/FIRMWARE_URPC_FAL_COMMUNICATION_RESEARCH.md:57` | **Resolved without needing a new capture.** The routing layer was found in the APK: `0800/0813/0814` + `modelId & 0xF000 == 0xC000`. |
| "the exact Blue Dial flow … **no uRPC/FAL side-channel handles were used**" | `docs/FIRMWARE_URPC_FAL_COMMUNICATION_RESEARCH.md:49` | **Independently confirmed.** All 9,935 ATT packets across every capture are UTE `33F1/33F2/34F1/34F2`. Zero traffic on any other handle. |
| Ledger: "uRPC/FAL is reachable over BLE — **Unverified**" | `docs/RE_EVIDENCE_LEDGER_2026-09-26.md:68` | **Resolved → negative (confirmed).** See §1.4/§1.5/§3. |
| Ledger: "uRPC is definitely watch-internal-only — **Contradicted as established fact** … APK runtime evidence is phone-side; boundary is unresolved" | `docs/RE_EVIDENCE_LEDGER_2026-09-26.md:69` | **Boundary now resolved.** The uRPC runtime is phone-side and is genuinely BLE-capable, but it targets `0800`, which this watch does not expose and this model family never selects. The corrected claim is **"uRPC is phone-side, BLE-capable, and bound to the RT-Thread `0800` profile — not to the GTS's UTE `55ff/56ff` profile."** |
| Ledger: "`FFF1` is a uRPC write entry point — **Contradicted**" | `docs/RE_EVIDENCE_LEDGER_2026-09-26.md:62` | **Upheld.** No uRPC code references `d0ff`/`fff1`. The only DFU-adjacent class is the unrelated RealSil SDK. |
| AGENTS.md: "uRPC / FAL — BLE reachability is **unresolved**, not proven either way" | `AGENTS.md` (uRPC/FAL section) | **Now resolved.** Can be updated to "confirmed not reachable on WA22GTSA; phone-side stack targets RT-Thread `0800`, which this model does not expose." |

**Net effect: no historical finding is overturned. Two are refined, one is superseded
with a better explanation, and one open item is closed.**

---

## 5. Final verdict

### (a) uRPC/FAL is **not reachable over BLE** on this watch — **CONFIRMED**

**Confidence: High.** Three independent lines converge, all from primary sources:

1. **Routing (decisive, static).** The only code that emits 0xFC MCF frames onto a GATT
   characteristic lives under `QcWearWatchManager` → `RttDevice`, which is selected by
   `modelId & 0xF000 == 0xC000` (`QCYWatchManager.java:558-559`). The GTS is `0x8000`
   (`modelId 35572`) and therefore takes `UTEPedManager` (`:550-551`). Mutually exclusive.
2. **Characteristic mismatch (static).** That bridge writes `00000814` in service
   `00000800` (`QcWearWatchManager.java:465-467`). The GTS UTE writer targets only
   `000033f1` and `000034f1` (`WriteCommandToBLE.java:3854, 3898`). No code path connects
   an MCF frame to a UTE characteristic.
3. **GATT absence (empirical).** `00000800`/`0813`/`0814` appear in **zero** of the 13
   `01_preflight.txt` service inventories; only `d0ff` is exposed as a non-standard service.

Corroborating negative evidence: **0** 0xFC-framed ATT payloads and **0** uRPC signature
strings across **9,935** ATT packets in `recon/snoop_sessions/**` plus **2,856** more in
`logs/*.log`, with a positive-validated parser.

### Why this is "confirmed" and not "unreachable in tested paths only"

Because the negative is **not** merely observational. There exists a **complete static
proof of the route exclusion**: the app's model dispatch is a total, mutually exclusive
`else-if` chain over `modelId & 0xF000`, and the GTS's family value selects a different
manager whose write path provably never produces or accepts an MCF frame. No additional
BLE session could change the outcome — the code that would have to run is never reached
for this model, and the service it needs is absent from the device.

The only residual caveat, stated for honesty: this is a statement about **the official
QCY app + this watch's current firmware**. A different phone app, a firmware update that
adds `0800`, or the RT-Thread debug/`0800` transport being enabled over some
non-official path would change the picture. None is evidenced.

### Safe consequence for the project

The standing prohibition on probing FAL/shell/uRPC side channels over BLE
(`AGENTS.md` "uRPC / FAL" rules) is **now justified by positive evidence rather than
precaution**. The historical negative-probe scripts (`tools/test_fal_dump.py`,
`tools/test_6001_mcf.py`, `tools/test_new_channels.py`, `tools/test_protocol_final.py`)
targeted `33f1`/`34f1`/`6001`/`fd03-fd04` — channels that **cannot** carry uRPC per the
routing above. They should be treated as spent: a successful `_link_up` there would have
contradicted the routing proof, so re-running them has no informational value and carries
real risk (`fal_partition_erase`, `fal_partition_write`, `shell_exec`).

Recommended doc follow-ups (not performed here — read-only task):
1. `AGENTS.md` — replace "BLE reachability is unresolved" with the confirmed negative + `0800` rationale.
2. `docs/RE_EVIDENCE_LEDGER_2026-09-26.md:68-69` — promote uRPC/FAL to **Contradicted**, and restate the boundary precisely.
3. `docs/FIRMWARE_URPC_FAL_COMMUNICATION_RESEARCH.md:55-57` — annotate the probe history as superseded by the routing finding.
4. Retire or clearly mark the four `tools/test_*mcf*/fal*` probes as superseded.

---

## Appendix — evidence index

**APK Python (uRPC / MCF)**
- `recon/qcy_apk/qcy_unzipped/assets/python/mcf/link/link.py:29-35` — `FC`/`CF` markers, 5-byte header, tail/ACK lengths
- `recon/qcy_apk/qcy_unzipped/assets/python/mcf/link/link.py:208-233` — `pkt_to_frame`, reserved byte `0x00` at `:222`
- `recon/qcy_apk/qcy_unzipped/assets/python/mcf/link/char_dev.py:28-30` — char-device frame constants
- `recon/qcy_apk/qcy_unzipped/assets/python/mcf/link/char_dev.py:83-119` — `__send` → `g_output_callback`
- `recon/qcy_apk/qcy_unzipped/assets/python/mcf/link/char_dev.py:331-333` — `porting_set_output_callback`
- `recon/qcy_apk/qcy_unzipped/assets/python/mcf/trans/d2d.py:166-250` — `D2DPacket` pack/unpack (4-byte header)
- `recon/qcy_apk/qcy_unzipped/assets/python/mcf/mcf.py:34-37` — `ProtoType.D2D = 1`
- `recon/qcy_apk/qcy_unzipped/assets/python/urpc/src/urpc.py:29-33, 78-83` — `_link_up`, `_ping`, `_dev_info` service names
- `recon/qcy_apk/qcy_unzipped/assets/python/urpc/services/fal.py:45-52` — `fal_partition_find` over RPC
- `recon/qcy_apk/qcy_unzipped/assets/python/urpc/server/daemon.py:47` — `MCFLinkDeviceChar(..., BLE_GATT_DATA_FRAME_SIZE)`
- `recon/qcy_apk/qcy_unzipped/assets/python/wearable/__init__.py:14` — `BLE_GATT_DATA_FRAME_SIZE`

**APK Java/Kotlin**
- `jadx/output/classes4/sources/com/realthread/persimwear/module/URPC.java:13-23` — JNI `init/portingInput/setPortingCallback/startServer`
- `jadx/output/classes4/sources/com/realthread/persimwear/WearService.java:57-64, 66-97, 108-113`
- `jadx/output/classes4/sources/com/realthread/persimwear/PersimWear.java:240-262, 284-296`
- `jadx/output/classes4/sources/com/realthread/persimwear/impl/WriteCallback.java:3-5`
- `jadx/output/classes2/sources/com/qcteam/protocol/apiimpl/rtt/RttManager.java:86-91, 115-128, 140-149`
- `jadx/output/classes2/sources/com/qcteam/protocol/apiimpl/rtt/device/RttDevice.java:97-139, 222-233`
- `jadx/output/classes2/sources/com/qcteam/protocol/api/ProtocolModeEnum.java:8-9` — only `RT_THREAD`
- `jadx/output/classes3/sources/com/qcteam/bt/BluetoothProfileBLE.java:196-206, 331-369, 415-427`
- `jadx/output/classes3/sources/com/qcteam/bt/BaseBluetoothProfile.java:56-63`
- `jadx/output/classes4/sources/com/qcymall/earphonesetup/v3ui/mamager/watchmodel/QcWearWatchManager.java:463-469, 533-544`
- `jadx/output/classes4/sources/com/qcymall/earphonesetup/v3ui/mamager/watchmodel/UTEPedManager.java:426-428`
- `jadx/output/classes4/sources/com/qcymall/earphonesetup/v3ui/mamager/QCYWatchManager.java:550-560, 6078`
- `jadx/output/classes4/sources/com/qcymall/earphonesetup/v3ui/mamager/BindWatchManager.java:48` — `MODEL_ID_S2_V2 = 35572`
- `jadx/output/classes5/sources/com/yc/pedometer/utils/UUIDUtils.java:10-15`
- `jadx/output/classes5/sources/com/yc/pedometer/sdk/WriteCommandToBLE.java:3825-3950` — `writeChara4` (33f1) / `writeChara5` (34f1)

**Tooling / methodology**
- `tools/parse_btsnoop.py:60-86` — `decode_proto_msg`; `:67-71` is the **spurious** unconditional D2D label
- `tools/parse_btsnoop.py:131-200` — `parse_hci_acl` (CID `0x0004`, payload slicing) — reimplemented verbatim for this audit

**Captures**
- `recon/snoop_sessions/*/btsnoop*.log` — 12 files, 9,935 ATT packets on the ATT CID
- `recon/snoop_sessions/*/01_preflight.txt` — 13 sessions; service inventory (no `0800`)
- `recon/snoop_sessions/*/decoded_att*.txt` — 12 files, 9,405 payloads
- `logs/btsnoop_bugrep.log`, `btsnoop_hci.log`, `btsnoop_hci.last.log`, `btsnoop_wf.log` — 2,856 additional ATT packets

**Repository docs**
- `docs/FIRMWARE_URPC_FAL_COMMUNICATION_RESEARCH.md:11, 28, 49, 51, 55, 57, 151`
- `docs/RE_EVIDENCE_LEDGER_2026-09-26.md:42, 62, 68, 69`
- `AGENTS.md` — uRPC/FAL operational rules

---

## Reproduction

Scan scripts were run from a scratch directory outside the repository
(`%LOCALAPPDATA%\Temp\opencode\`) so that no repository file other than this report
was created or modified. No BLE connection was opened, no GATT write was issued, and no
firmware, APK, capture, or other protected artifact was altered.
