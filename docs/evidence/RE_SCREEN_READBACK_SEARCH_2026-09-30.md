# RE: Screen / Framebuffer Readback Search — QCY Watch GTS (WA22GTSA)

**Date:** 2026-09-30
**Scope:** Offline static analysis only. No BLE was run, no device was connected, no firmware
or source was modified.
**Question:** Does any BLE command in the QCY Watch GTS protocol return what the watch is
currently *displaying* (screenshot, thumbnail, framebuffer, rendered-dial readback)?

---

## VERDICT: (b) — No readback command exists in the APK.

There is **no** screen/framebuffer/screenshot readback command in the UTE/Yucheng protocol
surface shipped in the QCY app. The complete `0x26` (online-dial) command family is **5
phone→device commands and 0 device→phone data commands**. The one large-payload channel
(`0x27`, the dial data stream) is **strictly one-directional, phone→device**.

This is a strong negative, not a guess. Three independent lines of evidence agree
(§1 static API surface, §2 bytecode traffic analysis, §3 code-path tracing).

---

## 1. What was searched

All searches were run offline over `jadx/output/classes0..5` (~130 MB of decompiled Java,
6 dex shards) plus `docs/` and the snoop corpus.

### 1.1 Readback-vocabulary sweep (all negative)

| Term family | Hits | Assessment |
|---|---|---|
| `screenshot`, `screenShot`, `screen_shot`, `screencap`, `ScreenCap` | 13 | **All third-party noise.** `cn.sharesdk` `disableScreenCapture()` (FLAG_SECURE), `androidx.camera.view.SurfaceViewImplementation` (camera preview), `com.blankj.utilcode.ScreenUtils.screenShot(Activity)` (local phone screenshot), `com.mob`/`cn.fly` ShareSDK social-share screenshot cache. **Zero** in any watch/BLE package. |
| `snapshot` / `Snapshot` | 120+ | **All third-party noise.** `androidx.camera.core.processing.*` (camera `snapshot()`), `androidx.fragment` `FragmentManager` saved-state `Snapshot`, `Glide` `RequestTracker.getSnapshot`, `GoogleMap.snapshot()`, `ToastUtils.getToastViewSnapshot`, Material `mtrl_motion_snapshot_view` resource id. **Zero** in any watch/BLE package. |
| `framebuffer`, `frame_buffer`, `lcdData`, `lcd_data`, `readScreen`, `getScreen`, `dumpScreen`, `grabFrame` | **0** | No matches anywhere in the APK. |
| `thumbnail` / `缩略图` | 60+ | **All third-party noise.** `androidx.exifinterface` EXIF thumbnail parsing, `Glide` `ThumbnailRequestCoordinator`, `zxing` `renderThumbnail()`, `MediaStore.Images.Thumbnails`. **Zero** in any watch/BLE package. |
| `dialScreenshot`, `watchFaceScreenshot`, `watchFaceImage`, `screenData`, `readDialData`, `downloadDial`, `fetchDial`, `captureDial`, `getScreenData`, `dialPreview`, `watchFacePreview` | **0** | No matches anywhere in the APK. |
| Chinese readback phrasing: `(读取\|获取\|抓取\|截取).{0,6}(屏幕\|表盘\|画面\|显示内容)` | 26 | **All unrelated.** e.g. `获取手环的表盘配置` = "get the band's *dial configuration*" (metadata, see §3.3), `读取待机表盘` = "read *standby-dial setting*" (see §3.2), `读取数据` = generic BLE link read, `获取运动记录详情数据` = workout records. |

**Conclusion of §1: the vocabulary of screen readback does not exist in this APK at all.**
Had such a feature shipped, at least one of `screenshot` / `framebuffer` / `getScreen` /
`缩略图` would appear in the watch SDK. None does.

### 1.2 The `0x26` command surface is small and fully enumerable

`0x26` is written by the UTE SDK as the Java **int literal `38`** inside a byte array
(`new byte[]{38, sub, ...}`), not as a hex constant. Grepping `0x26` in source finds
essentially nothing (3 hits, all inside JADX `WARN` comment bytecode offsets). The
productive grep is the decimal form.

A whole-APK grep for `new byte[]{38` / `{ 38,` returns **exactly 5 matches, all in one
file**:

```
jadx/output/classes5/sources/com/yc/pedometer/sdk/WriteCommandToBLE.java
  :512    writeChara(new byte[]{38, 3, 0});
  :1107   writeChara(new byte[]{38, 2});
  :1233   writeChara(new byte[]{38, 5, (byte) r4});
  :1245   writeChara(new byte[]{38, 1});
  :3005   writeChara(new byte[]{38, 6, (byte) r4});
```

This is provably the complete set, because the single write funnel
`writeChara(byte[])` (`WriteCommandToBLE.java:3825-3830`) forwards the caller's array
**verbatim** into a `Handler` message — it does not synthesise, mask, or rewrite command
bytes:

```java
public void writeChara(byte[] bArr) {
    Message message = new Message();
    message.what = 5;
    message.obj = bArr;          // passed through unmodified
    this.mHandler.sendMessage(message);
}
```

The same holds for `writeCharaBle5` (`:3941`) used by the `0x27` data path.

**No `0x26` write site is missing, and none of the 5 carries a read-back argument.**

---

## 2. Bytecode traffic analysis of a real official upload (strongest evidence)

The repository contains a full, user-operated official QCY app upload capture:
`recon/snoop_sessions/20260926_014106_official_dial_upload/` (the session analysed and
corroborated in `RE_LIVE_OFFICIAL_UPLOAD_2026-09-26.md` and
`RE_EVIDENCE_LEDGER_2026-09-26.md:144`).

Parsing every ATT event in `decoded_att.txt` by direction:

```
phone -> device : events=4287  totalBytes=34088
device -> phone : events= 351  totalBytes= 6752
```

**Device→phone payload size histogram (the entire reverse channel):**

```
d=1  x11      d=2  x1       d=3  x5       d=4  x5       d=5  x1
d=7  x8       d=8  x2       d=10 x1       d=15 x1       d=26 x9
d=40 x1       d=82 x2       d=170 x1      d=244 x1      d=250 x23
```

Interpretation:

* A 240×280 RGB565 framebuffer is **134,400 bytes** — roughly **558 packets of 241 B**.
  The *entire* reverse channel of a complete dial upload is **6,752 bytes across 351
  events** — about **5 % of one framebuffer**. A single screenshot readback is
  arithmetically impossible in this session.
* The 23 largest reverse packets (`d=250`, `h=0014`, `id=7`/`id=26`, opcodes `1a`/`fa`) are
  aggregate **sensor/history** records, not pixels — e.g.
  `34fa1a0608020200606060606060606060606060`.
* The largest single *dial-related* reverse packets are the `26` **ACKs** (`d=3..7`) and the
  `26 01` **capability response** (`d=20`, observed live as
  `26 01 01 51 11 77 00 f0 01 18 01 00 10 00 00 02 01 00 00 00`).
* The forward direction is where all bulk traffic lives (4,223 `0x27` packets in the
  documented session). **The asymmetry is ~5:1 by packet count and the reverse side is
  uniformly tiny** — the signature of a write-only data plane.

**Conclusion of §2: even if an undocumented readback command existed, the official app
never invokes it during a full dial lifecycle.** Either it does not exist, or the vendor
does not use it.

---

## 3. Code-path tracing of the three surviving candidates

### 3.1 `26 05 <slot>` — returns a dial *ID*, not pixels

`WriteCommandToBLE.java:1232-1234`

```java
public void queryWhichWatchFaceInfo(int r4) {
    writeChara(new byte[]{38, 5, (byte) r4});
}
```

Response is decoded by `OnlineDialUtil.getWatchFaceName` (`dial/OnlineDialUtil.java:175-181`),
which reassembles a **4-byte big-endian integer** and compares an 8-hex-char field against
`"FFFFFFFF"` ("表示当前没有显示的在线表盘" = "indicates no online dial is currently displayed"):

```java
public int getWatchFaceName(StringBuilder sb, byte[] bArr) {
    if (sb.substring(6, 14).equals("FFFFFFFF")) { ... return -1; }
    return (bArr[6] & 0xFF) | ((bArr[5] << 8) & 0xFF00) | ((bArr[4] << 16) & 0xFF0000) | ((bArr[3] << 24) & 0xFF000000);
}
```

This is a **metadata query**: it answers *"which dial ID is installed in slot N?"* — i.e.
*which* dial is active — never *what it looks like*. Live-verified 2026-09-29
(`RE_LIVE_DEVICE_VERIFICATION_2026-09-29.md:10`): `26 05 00` → `slot=0, dialId=201101,
isEmpty=false`, a **7-byte** response.

### 3.2 `readStandbyDial()` / `queryOffScreenDialParameter()` — a *setting*, not pixels

The most promising false positive. `QCYWatchManager.java:2407-2415` logs
`"读取待机表盘"` ("read standby dial") and calls `watchManagerInterface.readStandbyDial()`.
For the UTE pedometer (the GTS path) this resolves to:

`watchmodel/UTEPedManager.java:1951-1954`
```java
@Override
public void readStandbyDial() {
    this.mWriteCommand.queryOffScreenDialParameter();
}
```

`WriteCommandToBLE.java:1200-1202`
```java
public void queryOffScreenDialParameter() {
    writeChara(new byte[]{100, -86});     // 0x64 0xAA — a DIFFERENT command family
}
```

Its response (`BluetoothLeService.java:3637-3710`) populates `OffScreenDialInfo` with only
scalar settings: `switchStatus`, `index`, `startHour`, `startMinute`, `endHour`,
`endMinute`. **No bitmap, no pixel data.** "Standby dial" here means *which dial to show
when the screen is in standby mode*, not its rendered content.

### 3.3 Dial preview bitmaps are all phone-local

Every "preview"/"background" bitmap in the dial pipeline is read from **phone storage or
APK assets**, never from the watch:

* `dial/PicUtils.getDialDefaultPreview(Context)` — `PicUtils.java:1466-1476` → dispatches to
  `getDefaultPreviewSDPath(...)` (phone SD card) or `getDefaultPreviewAssetPath(...)` (APK assets).
* `dial/PicUtils.getDialBackgroundSDPath(String)` — `PicUtils.java:966-986` — walks
  `new File(str).listFiles()` looking for `background/1.png` etc.
* `dial/PicUtils.getPreviewBgAssetPath(Context)` — `PicUtils.java:1486+` — `context.getResources().getAssets()`.
* `dial/acts/open/WatchFaceUtil.java:381` — `PicUtils.getInstance().getDialDefaultPreview(mContext)`.

The preview shown in the app's dial editor is rendered **on the phone from the source image
the user picked**. It is not a readback of the watch.

### 3.4 The newer `nadalsdk` stack has no readback either

The APK also bundles a second, newer UTE SDK (`com.yc.nadalsdk`). It defines
`ServiceIds.WATCH_FACE = 39` (`constants/ServiceIds.java:37`) and
`NotifyType.GET_WATCH_FACE_DEVICE_REPORT = 9989` (`constants/NotifyType.java:49`) — but
that "device report" is a **status/result report**, not pixel data. Its
`com.yc.nadalsdk.watchface.*` package is entirely HTTP/JSON + local-file oriented
(`WatchFaceUtil.getServerWatchFace`, `getWatchFaceOnlineInformation`, `HttpDownloader`).
`com.yc.pedometer.info.ApplyWatchFace` and `WatchFaceInfoActs` enumerate only
`APPLY / DELETE / PRESET / PHOTO / GOOGLE_PRESET` — an **apply/manage** verb set with no
"get pixels" verb anywhere.

Note the GTS uses the **older `com.yc.pedometer`** stack (the `0x26` path), not `nadalsdk`;
`nadalsdk` is checked here only for completeness.

---

## 4. Complete enumerated `0x26` sub-command table

All rows are **phone→device commands written by the app**. Source: `WriteCommandToBLE.java`
(write) and `BluetoothLeService.utedayvoid(StringBuilder, byte[])` at
`classes5/sources/com/yc/pedometer/sdk/BluetoothLeService.java:5208-5266` (response handler).

### 4.1 Commands the app actually SENDS (5 total)

| Bytes | Method | File:Line | Direction | Semantics |
|---|---|---|---|---|
| `26 01` | `readDeviceOnlineDialConfiguration()` | `WriteCommandToBLE.java:1244-1246` | out | **Capability query.** Returns 20 B: dialNumber, width, height, screenType, maxDataSize, compatibleLevel, watchFaceCount. Decoded by `OnlineDialUtil.parsingDdialInformation` (`:183-198`). |
| `26 02` | `prepareSendOnlineDialData()` | `WriteCommandToBLE.java:1106-1108` | out | **OTA/upload trigger.** Arms the device to accept `0x27`. ⚠️ `AGENTS.md` prohibits PC-side send. |
| `26 03 00` | `utedayelse()` | `WriteCommandToBLE.java:511-513` | out | **Finish / apply.** Sent after the last `0x27` packet. |
| `26 05 <slot>` | `queryWhichWatchFaceInfo(int)` | `WriteCommandToBLE.java:1232-1234` | out | **Read-only slot query.** Returns slot, 4-byte dialId, isEmpty, and a name string resolved *phone-side*. |
| `26 06 <slot>` | `setWhichWatchFace(int)` | `WriteCommandToBLE.java:3004-3006` | out | **Setter.** Selects/activates dial slot. Never sent by our tooling. |

### 4.2 Sub-commands the DEVICE returns inside `26 03` (device→phone)

Handled at `BluetoothLeService.java:5227-5264`; `r6 = bArr[2] & 0xFF`:

| Bytes | Handler line | Semantics |
|---|---|---|
| `26 03 00` | `:5229-5232` | Finish echo → `onlineDialStatus(2)`. |
| `26 03 01` | `:5233-5234` | → `onlineDialStatus(3)`. (Historically mis-read as a battery query — see `REAL_BATTERY_E511_CANDIDATE.md:61-69`; **contradicted**, it is upload-state traffic.) |
| `26 03 02` | `:5235` | No-op. |
| `26 03 03` | `:5236-5245` | **Breakpoint/resume.** Sets `NOsectionOnline = (b[4]<<8\|b[3]) - 1` ("断点序号" = breakpoint index) and throttles send rate. |
| `26 03 04` | `:5246-5258` | **Section ACK** ("发送数据段OK，发下一段" = "section sent OK, send next"). Fires every 4096 cumulative payload bytes. |
| `26 03 <other>` | `:5262-5265` | → `onlineDialStatus(4)` then `stopOnlineDialData()`. |

### 4.3 The data channel (not `0x26`, but part of the same family)

| Bytes | Method | File:Line | Direction | Semantics |
|---|---|---|---|---|
| `27 <seq_hi> <seq_lo> <payload>` | `sendSectionOnlineDialData(int)` | `WriteCommandToBLE.java:2007-2072` (packets built at `:2041-2049` and `:2058-2069`, `bArr[0] = 39`) | **out only** | Dial `.bin` payload, 241 B per packet, big-endian section index. **Strictly write-only — there is no `0x27` read path.** |

### 4.4 Explicit gaps

* **`0x26 04` does not exist** in the APK — the family skips from `03` to `05`.
* **No `0x26 07` or higher.** The response handler's `else` branch terminates; there is no
  catch-all that would route an unknown sub-command to a bulk transfer.
* **No `0x26` sub-command carries a length/offset/section argument that would be required
  to request pixel ranges.** `26 01`, `26 02`, `26 03 00` take no arguments at all; only
  `26 05`/`26 06` take a single slot byte. This is the strongest structural argument: a
  framebuffer readback *must* be parameterised (which slot, which x/y/w/h, or which
  section), and **no such parameterised query exists**.

---

## 5. Corroboration from prior repository findings

The existing evidence ledger independently reached the same conclusion, though it never
posed the question in exactly these terms:

* `docs/FIRMWARE_MAP.md:495` — "Watchface data is **write-only** (cannot read back from watch)"
* `docs/FIRMWARE_MAP.md:1175` — same statement
* `docs/FIRMWARE_APP_INTEGRATION_ROADMAP.md:27` — "Watchface upload | Works, but upload is write-only."
* `docs/FACELAB_UI_STRATEGY.md:90` — "Do not imply the app can read back the installed face from the watch."
* `AGENTS.md` → "Watchface Upload — Upload is **write-only**; `.bin` data cannot be read back from the watch"

**No prior document claims a screenshot/framebuffer readback exists.** The ledger's
open-item list (§"Gaps") contains no such pending hypothesis.

---

## 6. What this means for programmatic render verification

Because uploads are write-only, **verifying what the watch actually renders still requires
a human looking at the screen** (or a camera pointed at it). Specifically:

* The APK's own "preview" is a **phone-side re-render** of the *source* image, not a
  readback of the *device's* output. It therefore **cannot** catch a device-side rendering
  divergence, a truncated upload, a wrong pixel format, or a rejected dial.
* `26 05 <slot>` **can** verify *acceptance* programmatically: after an upload, if
  `26 05 00` returns the new dialId and `isEmpty=false`, the watch accepted a dial into
  that slot. It returns a **7-byte** response and cannot verify pixels.
* This is a **bounded, honest fallback**, not equivalent verification: it proves
  "a dial exists in slot 0", not "slot 0 is rendering the image I designed".

---

## 7. Honest limitations — what this search could NOT establish

1. **Absence in the APK is not proof of absence in the firmware.** The RTL8763E firmware
   (`RH303LDV002985`) could implement an undocumented `0x26 07`-style readback that the
   vendor app simply never calls. Static analysis of the app can only prove the app never
   uses it. (See §8 for what would settle this.)
2. **Decompiler gaps exist but are not in the dial path.** `WriteCommandToBLE.java` has 1
   `Method not decompiled` marker — `utedaydo(BluetoothGattCharacteristic):boolean` (`:501`),
   a low-level GATT helper that receives an already-built array and does not synthesise
   command bytes. `BluetoothLeService.java` has 2. Two further gaps are in
   `UTESQLOperate.queryAllCustomDial(String,String)` (`:689`) and
   `UTESQLOperate.saveCustomDial(DialZipPreInfo)` (`:3685`) — both **local SQLite** methods,
   not BLE. So the dial command path is effectively fully decompiled.
3. **No native (`.so`) layer was analysed for this question.** A JNI shim could in
   principle construct command bytes below the Java layer. This was **not** examined and
   remains an open avenue. The APK's watch protocol is otherwise fully Java
   (`WriteCommandToBLE` is the sole GATT command emitter found).
4. **Non-UTE watch families in the same APK were not the target and are not claimed.**
   `com.szabh.smable3.BleKey` (a different `BleKey` protocol with keys like
   `WATCH_FACE_SWITCH`, `STANDBY_WATCH_FACE_SET`, `GET_WATCH_FACE_MAX_SIZE`),
   `com.jieli.jl_rcsp`, `com.apex.bluetooth`, `com.bluetrum`, `com.bestmafen` are separate
   stacks for other devices. Their `case 38:` hits (e.g. `BleKey.java:1447`,
   `PicUtils.java:1179`) are **enum ordinals and pixel-format IDs, not `0x26` commands**,
   and none were found to be a screen readback either — but they are out of scope for the
   GTS and are not asserted here.
5. **One snoop session was quantitatively analysed** (`20260926_014106`). The 13 other
   sessions in `recon/snoop_sessions/` were not all re-parsed, but
   `RE_DIAL_GALLERY_CAPTURE_ANALYSIS_2026-09-26.md:7` already records that the gallery
   session contains **zero** `0x27`, **zero** `26 02`, and **zero** `26 05`/`26 06`.

---

## 8. What evidence would settle the firmware-side question

If it becomes necessary to prove the *device* has no hidden readback (rather than just
"the app never uses one"), the offline-to-online ladder is:

1. **Firmware string/command-table sweep.** Search `firmware_extract/` and
   `ghidra_project/` for the `0x26` dispatch table and enumerate implemented sub-codes.
   A `26 07`/`26 08` handler with a pixel-copy loop would be decisive. The `Rgb`/`data565`
   conversion routines already seen in `PicUtils` have firmware counterparts worth locating.
2. **Ghidra on the `0x26` dispatcher** — determine whether the firmware's handler writes
   into an LCD/framebuffer DMA region or only into a response buffer.
3. **Gated live probe (NOT authorised by this document).** Per `AGENTS.md`, any BLE
   experimentation requires explicit per-run user approval, phone BT off, >200 ms settle,
   no retries, and a read-only post-probe. A disciplined `26 07`/`26 08` sweep would be a
   *deliberate, single-shot, read-only* probe — but it is **out of scope here** and must not
   be run from a background or automatic UI flow.

Until one of those is done, the correct statement is: **no readback command exists in the
APK, and the official app demonstrably does not use one during any observed dial
lifecycle.** The firmware itself is unproven either way.

---

## 9. Summary

| Question | Answer |
|---|---|
| Does a screen/framebuffer readback command exist in the APK? | **No** (verdict **b**) |
| Complete `0x26` sub-command count | **5 outbound** (`01, 02, 03 00, 05, 06`), **6 inbound status sub-codes** under `03` |
| Is `0x27` bidirectional? | **No** — write-only (`WriteCommandToBLE.java:2041-2069` builds it; no read counterpart exists) |
| Largest device→phone burst observed in a real upload | **6,752 B / 351 events** vs. the **134,400 B** one framebuffer would need |
| Can rendering be verified programmatically today? | **No.** Only dial *acceptance* via `26 05 <slot>` (7-byte reply). Visual confirmation still needs a human. |
| Is the *firmware* ruled out? | **No** — the APK is ruled out; the firmware is unexamined (§7.1, §7.3). |

---

*Investigation was read-only. No BLE traffic was generated, no device was contacted, no
source, firmware, or protected artifact was modified, and nothing was staged.*
