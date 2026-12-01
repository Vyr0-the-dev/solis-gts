# QCY Watch GTS / WA22GTSA — Firmware and Protocol Audit

**Audit date:** 2026-09-25  
**Primary image:** `firmware/firmware_downloaded.bin`  
**Firmware label:** `RH303LDV002985`  
**Method:** offline inspection of repository artifacts only. No live BLE session, no watch writes, and no firmware or binary modifications were performed.

## Executive conclusion

The repository contains a real, reproducible firmware image and a strong official-app watchface upload capture. It does **not** contain enough evidence to identify the physical SoC variant or CPU core with the certainty asserted by the project documentation.

The defensible picture is:

1. **The firmware artifact is authentic to this project.** The primary, backup, extracted, and Ghidra copies are byte-identical: 1,748,504 bytes with SHA-256 `c6a360cd47c1492c30bd38783676a2b4bd41e56482624819e73dc2487912f13d`.
2. **The GTS application route is UTE/Yucheng.** Model `35572` is routed by the decompiled QCY app to `UTEPedManager`, and the observed BLE services are `55ff/33f1/33f2` and `56ff/34f1/34f2`.
3. **Eastapex is bundled in the APK, but it is a separate model-family route.** Describing the GTS route as “UTE/Yucheng (EastApex protocol)” is internally inaccurate.
4. **The exact SoC and CPU core remain unresolved.** The image contains structured metadata naming both `RTL8773E` and `RTL8763EWE`. It contains ARM Thumb-family code, but no `Cortex-M33` or `Cortex-M4F` self-identification. Both CPU claims currently overstate the evidence.
5. **uRPC/FAL is not demonstrated as an externally reachable BLE interface on this watch.** The Python/uRPC assets are bundled and executed by the Android-side SDK runtime; their presence is not proof of a matching daemon or FAL service inside the GTS firmware. The correct status is **unresolved / not product-ready**, not “proven impossible.”
6. **The official watchface upload path is high confidence.** The capture reconstructs `Blue Dial.bin` byte-for-byte from 4,223 `27` chunks, with 241-byte full payloads, contiguous sequence numbers, and an exact SHA-256 match.
7. **The watchface header, entry table, CRC, absolute picture offsets, and normal RGB565 serialization are high confidence.** Compression is an explicit alternate path in the APK, screen-type semantics are not established, and the claim that unsorted entries freeze the watch is not demonstrated.
8. **The OOB-read vulnerability claim is not confirmed.** The repository contains generators and generated payloads, but no durable watch observation or capture proving that a malformed `pic_start_addr` leaked memory or flash.

---

## 1. Scope, evidence hierarchy, and status vocabulary

### 1.1 Reviewed evidence

The audit compared the following classes of artifact:

- Raw firmware and its byte-identical copies:
  - `firmware/firmware_downloaded.bin`
  - `backup/firmware_RH303LDV002985_0b58f170.bin`
  - `firmware_extract/firmware_downloaded.bin`
  - `research/firmware_for_ghidra_0x00000000.bin`
- Firmware strings and generated slices under `firmware_extract/`.
- Decompiled APK code under `jadx/output/`, especially the `com.yc` UTE SDK and the separate `com.realthread.persimwear` runtime.
- Official-app Bluetooth captures under `recon/snoop_sessions/`.
- Read-only GATT and descriptor logs under `logs/` and `recon/`.
- Analysis utilities under `tools/`.
- Narrative claims in `PLAN.md`, `docs/FIRMWARE_MAP.md`, `research/JOURNAL.md`, and `diagrams/firmware_mindmap.md`.

### 1.2 Evidence hierarchy

Evidence was weighted in this order:

1. Raw bytes, hashes, and reproducible binary calculations.
2. Decompiled application routing and serialization code.
3. Official-app Bluetooth captures with decoded ATT payloads.
4. Repeated recorded GATT reads and passive logs.
5. Narrative documentation and heuristic parsers.

A later, stronger artifact can correct an earlier narrative claim. This is especially important for the research journal, which preserves superseded hypotheses as historical entries.

### 1.3 Status definitions

| Status | Meaning in this report |
|---|---|
| **Confirmed** | Directly observed in a strong artifact and reproducible from the cited bytes/code/capture. |
| **Speculative** | Plausible interpretation or experiment plan, but not directly demonstrated. |
| **Contradicted** | Conflicts with a stronger artifact or with another part of the repository. |
| **Unresolved** | Evidence is insufficient to choose between plausible explanations. Absence of a string or a failed probe is not, by itself, proof of impossibility. |

---

## 2. Firmware identity and package boundary

### 2.1 Artifact identity

The following copies were independently compared during this audit:

| Artifact | Length | SHA-256 |
|---|---:|---|
| `firmware/firmware_downloaded.bin` | 1,748,504 | `c6a360cd47c1492c30bd38783676a2b4bd41e56482624819e73dc2487912f13d` |
| `backup/firmware_RH303LDV002985_0b58f170.bin` | 1,748,504 | `c6a360cd47c1492c30bd38783676a2b4bd41e56482624819e73dc2487912f13d` |
| `firmware_extract/firmware_downloaded.bin` | 1,748,504 | `c6a360cd47c1492c30bd38783676a2b4bd41e56482624819e73dc2487912f13d` |
| `research/firmware_for_ghidra_0x00000000.bin` | 1,748,504 | `c6a360cd47c1492c30bd38783676a2b4bd41e56482624819e73dc2487912f13d` |

The same length and hash are also recorded in `docs/RH303LDV002985_FIRMWARE_WEB_API_RESEARCH.md:113-118` and `research/JOURNAL.md:723-735`.

**Finding — Confirmed:** the extracted/imported images are copies of the downloaded OTA image, not independent firmware variants.

### 2.2 Confirmed OTA header facts

At raw offset `0x000000` the image begins:

```text
47 4D F4 93 1A 00 00 00 00 00 00 00 00 00 00 00
```

Therefore:

- Bytes `0x00..0x03`: magic `47 4D F4 93` (little-endian u32 `0x93F44D47`).
- Bytes `0x04..0x07`: little-endian word `0x0000001A` (`26`).
- The remainder of the first 16 bytes is zero.

The magic and the `0x1A` word are stable and useful package identifiers. The exact semantic split of every subsequent header word is not independently established. The large table in `docs/FIRMWARE_MAP.md:87-126` is an interpretation, not a specification recovered from a parser.

**Finding — Confirmed at byte level:** this is an OTA/package-like image with a recognizable header.  
**Finding — Unresolved:** every field in the map’s multi-image header table has the exact meaning assigned to it by the current documentation.

### 2.3 The section map is a heuristic overlay, not a proven partition table

`tools/firmware_analyzer.py:51-75` calls its region list a section map “from entropy analysis,” but the boundaries and names are literal hard-coded tuples. The script does not discover boundaries, validate image records, or prove the semantic label of a region. It then slices the image using those assumptions at `tools/firmware_analyzer.py:131-141`.

This matters because the generated files under `firmware_extract/` inherit the same assumptions. They are useful working extracts, but they are not independent proof that the firmware package has those exact top-level partitions.

The raw image also contains repeated structured records with chip names, for example at `0x0000CF`, `0x15EE77`, `0x189CA7`, and later offsets. That pattern is more consistent with an OTA package containing multiple image/component descriptors than with a single flat memory map whose labels can be read directly from a section boundary.

**Finding — Confirmed:** the repository’s map is an analyst-generated overlay.  
**Finding — Speculative:** individual labels such as “Bootloader,” “UTE Application Layer,” and “LittleFS region” at the exact listed boundaries.

### 2.4 The claimed vector table at `0x000E00` is contradicted

`docs/FIRMWARE_MAP.md:180-203` labels `0x000E00-0x001000` as a standard Cortex-M4 vector table. The raw bytes at that range begin:

```text
00 F4 7F 40 06 43 44 F4 7F 44 00 BF 22 46 31 46
28 46 7A F5 3A F8 F8 BD AF F2 4D 00 0C 49 08 60
AF F2 C9 10 0B 49 08 60 AF F2 61 30 0A 49 08 60
...
```

This is Thumb-family code/metadata, not the expected initial stack-pointer/reset-vector sequence for the claimed vector table. The first word is `0x407FF400`, not a normal RAM stack pointer, and the following bytes decode as instructions rather than a conventional exception vector list.

This does **not** prove that the ROM or another image component has no vector table elsewhere. It does contradict the specific assertion that the bytes at `0x000E00` are the standard vector table shown in the map.

The same overclaim is propagated in `diagrams/firmware_mindmap.md:42-48`.

**Finding — Contradicted:** `0x000E00-0x001000` is a standard Cortex-M4 vector table.  
**Finding — Confirmed:** the range contains non-vector Thumb-family bytes.

### 2.5 The claimed erased-flash padding is wrong

The map labels `0x12BE00-0x138000` as erased flash and says it is all `0xFF` (`docs/FIRMWARE_MAP.md:61-62`; `diagrams/firmware_mindmap.md:67-71`).

A byte count over the raw image gives:

| Range | Length | `0x00` | `0xFF` | Other bytes |
|---|---:|---:|---:|---:|
| `0x12BE00-0x138000` | 49,664 | 49,402 | 7 | 255 |

The range is approximately **99.472% zero-filled**, not erased flash. It may be padding, an unused region, or a package alignment area, but “all `0xFF` erased flash” is contradicted by the artifact.

**Finding — Contradicted:** the range is all `0xFF`.  
**Finding — Confirmed:** it is overwhelmingly zero-filled with a small number of non-zero bytes.

---

## 3. SoC, CPU core, OS, and SDK claims

### 3.1 Raw chip-name evidence

The raw image contains six occurrences of each of these exact strings:

| String | Raw offsets |
|---|---|
| `RTL8773E` | `0x0000CF`, `0x189CA7`, `0x1A1CE7`, `0x1A949D`, `0x1AA6D1`, `0x1AAC27` |
| `RTL8763EWE` | `0x15EE77`, `0x1609AF`, `0x162BAF`, `0x1A9EF9`, `0x1AA1C3`, `0x1AA42D` |

The extracted string list corroborates the names at `firmware_extract/all_strings.txt:320-324`. The surrounding bytes are structured records rather than a CPU instruction that reads a hardware ID. For example, the `RTL8763EWE` records occur in the region that the map labels DSP/configuration material, while the first `RTL8773E` record is in the early package metadata.

This is strong evidence that the image contains Realtek RTL87x3-family component metadata. It is not evidence that every named variant is the retail watch’s main SoC, nor that the two names identify two possible retail SKUs.

### 3.2 CPU core cannot be selected from this image

An exact ASCII search of the raw image found no `Cortex-M33`, `Cortex-M4F`, or `Cortex-M4` self-identification. It did find Thumb-family code, including the bytes at `0x000E00` discussed above. `tools/firmware_analyzer.py:162-184` detects regions using a simple `0xB5` prologue heuristic; that method identifies code-like regions but cannot distinguish an M33 from an M4F.

The project currently makes mutually inconsistent assertions:

- `AGENTS.md:19` and `AUDIT.md:11-15` call the chip an RTL8773E Cortex-M33.
- `docs/FIRMWARE_MAP.md:3-11` calls the chipset RTL8763E/RTL8773E and the CPU Cortex-M4F.
- `diagrams/firmware_mindmap.md:3-7` calls the hardware RTL8763E Cortex-M4F.

Neither CPU claim is supported by a CPU self-ID in the image.

**Finding — Confirmed:** the image contains ARM Thumb-family code and multiple Realtek component names.  
**Finding — Unresolved:** the exact physical SoC SKU.  
**Finding — Unresolved:** whether the core is Cortex-M33, Cortex-M4F, or another compatible Realtek variant.

A precise project statement would be: **“The image is a Realtek RTL87x3-family UTE application image; the primary component is plausibly RTL8773E, but the exact SKU and CPU core are not proven by the current artifacts.”**

### 3.3 OS and SDK status

The raw image contains Realtek/BBPRO-style clues, including:

- `root@BBPRO:%s` and `root@BBPRO:/#` at `firmware_extract/all_strings.txt:10982-10983`.
- `..\ute\thrid_lib\little_fs\lfs.c` at `firmware_extract/all_strings.txt:3353`.
- `FTL` at `firmware_extract/all_strings.txt:1476`.
- `UTE_DES_` at raw offset `0x1218A4`.

An exact search did not find `RT-Thread`, `MicroPython`, `FreeRTOS`, or `LVGL` in the raw image. Those strings could be stripped or compressed, so their absence is not a formal proof of the OS. It is sufficient to reject the old RT-Thread/MicroPython architecture as an evidence-backed conclusion, not to replace it with a new overconfident OS name.

`research/JOURNAL.md:737-741` records the later correction, but its wording should be read as a correction of an earlier hypothesis, not as proof of every positive OS label.

**Finding — Confirmed:** the image and app code support a Realtek/UTE application family.  
**Finding — Speculative:** the exact OS product name and the claim that no RTOS component can exist in any compressed image.  
**Finding — Unresolved:** the exact SDK build identity claimed as `UTE2023DP0074` (`docs/FIRMWARE_MAP.md:381-384`); that string was not independently found as raw ASCII in this image.

---

## 4. APK routing: UTE/Yucheng versus Eastapex

### 4.1 Model `35572` selects `UTEPedManager`

The decompiled app identifies model `35572` as `MODEL_ID_S2_V2` at `jadx/output/classes4/sources/com/qcymall/earphonesetup/v3ui/mamager/BindWatchManager.java:45-49`.

`QCYWatchManager` routes model groups by masking the model ID with `0xF000`:

- `0x8000` (`32768`) → `UTEPedManager`
- `0x9000` (`36864`) → `EAWatchManager`
- `0xA000` (`40960`) → `JLWatchManager`
- `0xB000` (`45056`) → `UTEWatchManager`
- `0xC000` (`49152`) → another manager

See `jadx/output/classes4/sources/com/qcymall/earphonesetup/v3ui/mamager/QCYWatchManager.java:546-560` and the equivalent connection path at `:822-845`. `UTEPedManager.checkDevice()` independently checks the `0x8000` group at `jadx/output/classes4/sources/com/qcymall/earphonesetup/v3ui/mamager/watchmodel/UTEPedManager.java:426-428`.

`35572 & 0xF000 = 0x8000`, so the GTS catalog entry is routed to `UTEPedManager` in this app build.

### 4.2 Eastapex is a separate bundled route

`EAWatchManager` imports the `com.apex.bluetooth` SDK and checks the separate `0x9000` model group at `jadx/output/classes4/sources/com/qcymall/earphonesetup/v3ui/mamager/watchmodel/EAWatchManager.java:1-25` and `:1101-1103`. The APK also contains Eastapex protobuf assets, as recorded in `research/JOURNAL.md:68-72` and visible under `recon/qcy_apk/qcy_unzipped/`.

That means:

- The APK is multi-OEM and contains more than one SDK/protocol family.
- The GTS model route is UTE.
- Eastapex code/assets in the APK do not make the GTS BLE route Eastapex.

`PLAN.md:17` says `UTE/Yucheng (EastApex protokolü)`, and `docs/READ_BEFORE_START.md:35-37` repeats the conflation. Those phrases should be corrected.

**Finding — Confirmed:** GTS model `35572` selects the UTE pedometer manager in the decompiled app.  
**Finding — Contradicted:** the GTS path is accurately described as “UTE/Yucheng using the Eastapex protocol.”  
**Finding — Confirmed:** Eastapex support is bundled for a different route; the repository does not show the GTS using its `0x8800` protobuf channel.

---

## 5. BLE/GATT evidence and the meaning of `d0ff`

### 5.1 Actual GATT map from the official-app cache

The strongest handle/UUID evidence is the preflight GATT cache, not the labels generated by the summary script. The cache records the following services and value handles at `recon/snoop_sessions/20260609_002616_official_dial_upload_small/01_preflight.txt:1155-1192`:

| Service | Characteristic | Value handle | Properties / observed role |
|---|---|---:|---|
| `55ff` | `33f1` | `0x0012` | `0x0A`: write-capable UTE control |
| `55ff` | `33f2` | `0x0014` | `0x10`: notify, UTE responses |
| `56ff` | `34f1` | `0x0018` | `0x06`: write-capable dial/upload path |
| `56ff` | `34f2` | `0x001A` | `0x10`: notify, dial/upload responses |
| `60ff` | `6001/6002` | `0x001E/0x0020` | candidate protected channel |
| `61ff` | `6101/6102` | `0x0024/0x0026` | candidate protected channel |
| `180f` | `2a19` | `0x002A` | standard Battery Level, read/notify |
| `d0ff` | `ffd1` | `0x002E` | write-without-response; forbidden exploratory plane |
| `d0ff` | `ffd2`, `fff1`, `ffe0`, `fff3`, `fff4` | `0x0030`, `0x0036`, `0x0038`, `0x003C`, `0x003E` | read-only characteristics |
| `6287` | `6387/6487` | `0x0043/0x0045` | DFU/SUOTA-like candidate |
| `02fd` | `fd03/fd04` | `0x0049/0x004B` | encrypted/alternate candidate |

The app’s UUID constants independently confirm the UTE channels at `jadx/output/classes5/sources/com/yc/pedometer/utils/UUIDUtils.java:10-15` and the RealSil `d0ff` UUID at `:28-30`. The older low-level SDK constants at `jadx/output/classes0/sources/uteif/uteif.java:6-38` show the same UTE UUID family and identify `d0ff` separately.

### 5.2 `d0ff` is a RealSil/DFU service, not the custom UTE service

`d0ff` is declared under `com.realsil.sdk.dfu` in the decompiled app. `ConnectParams.java:24-35` defaults its DFU service to:

```text
0000d0ff-3c17-d293-8e48-14fe2e4da212
```

and pairs it with the `6287` DFU service. The RealSil DFU interface also lists `d0ff`, `6287`, `6387`, and `6487` together at `jadx/output/classes4/sources/com/realsil/sdk/dfu/m/f.java:5-18`.

Therefore the following statement is incorrect:

> “Custom UTE (d0ff prefix).”

The safer description is:

> `d0ff` is a RealSil/Realtek-style DFU/device-descriptor service present alongside the UTE services. Its read-only descriptors are useful evidence, but it is not the `55ff`/`56ff` UTE application channel.

### 5.3 `d0ff` bytes are real; semantic labels are not all proven

The recorded read-only dump contains the following values at `logs/d0ff_dump.txt:5-31`:

```text
ffd2: 7802b7e128107802b7e12810
fff1: 0b011d00510100f70000000000
ffe0: 000a9027010000009127023014009327401020759427190100019527190100019727103d68009627000000009827000000009c2702b018009d270260
fff3: 1400
fff4: 09912700200000932700f01400942700000200952700000600972700a000009627002000009827002003009c2700a001009d2700900200
```

The UUIDs, handles, lengths, and raw bytes are **confirmed**. The interpretations “MAC storage,” “firmware version,” “partition count,” and named partitions are **not all confirmed**.

The repository’s own `tools/parse_d0ff.py:32-78` demonstrates the uncertainty: it tries incompatible 8-byte and 12-byte entry layouts, labels fields as “maybe,” and does not validate offsets, overlap, or a complete partition namespace. The journal’s stronger statements—“20 partitions,” named partitions, and exact partition sizes—are at `research/JOURNAL.md:588-631`; they should be treated as hypotheses, not a recovered partition table.

Likewise, `tools/summarize_decoded_att.py:22-35` hard-codes human labels for handles. Those labels make summaries readable but are not a substitute for the GATT cache. The same script’s signature search is explicitly a narrow byte search (`:258-285`); a negative result does not prove that a service is absent.

### 5.4 UTE control and official watchface flow

The official capture shows the active path clearly:

```text
33f1 / 33f2: bind and control traffic
56ff / 34f1 / 34f2: dial information and upload traffic
```

The decompiled app sends `26 02` to prepare an online-dial transfer at `jadx/output/classes5/sources/com/yc/pedometer/sdk/WriteCommandToBLE.java:1106-1108`, sends `26 03 00` at `:511-513`, and constructs `27 <seq_hi> <seq_lo> <payload>` chunks at `:2007-2072`.

The official capture’s decoded events begin with the same flow at `recon/snoop_sessions/20260609_002616_official_dial_upload_small/decoded_att.txt:139-142`; the readable consolidated account is `docs/QCY_APP_SNOOPING_PLAYBOOK_2026-06-08.md:464-501`.

**Finding — Confirmed:** the GTS official-app path is UTE `55ff`/`56ff`, not an Eastapex `0x8800` protobuf path.  
**Finding — Confirmed:** `d0ff` descriptors were readable in recorded sessions.  
**Finding — Speculative:** exact meanings and partition boundaries of every `d0ff` descriptor.

---

## 6. uRPC, FAL, shell, and the “open RCE” narrative

### 6.1 What the APK assets actually are

The APK contains substantial Python/uRPC source, including:

- `_link_up`, `_ping`, and `_dev_info` handling in `recon/qcy_apk/qcy_unzipped/assets/python/urpc/src/urpc.py:28-33`.
- D2D/uRPC packet generation and link-up sequencing at `:70-110`.
- FAL partition lookup/read/write/erase methods in `recon/qcy_apk/qcy_unzipped/assets/python/urpc/services/fal.py:45-52` and `:108-165`.

It is tempting to interpret those files as a watch-side runtime. The decompiled Android integration shows why that inference is unsafe:

- `CheckFile` locates the assets under the Android application data directory at `jadx/output/classes4/sources/com/realthread/persimwear/common/checkfile/CheckFile.java:24-28`.
- `Utils.initPyLpcRuntime()` copies/validates the Python assets, starts the native `PyBridge`, and initializes `URPC` at `com/realthread/persimwear/common/Utils.java:120-147`.
- `URPC` is a JNI wrapper around a native library at `com/realthread/persimwear/module/URPC.java:3-24`.
- `WearService` feeds Bluetooth bytes into that runtime and configures its output callback at `com/realthread/persimwear/WearService.java:57-112`.

This establishes that the APK contains and runs an Android-side Python/uRPC SDK runtime. It does **not** establish that the GTS firmware contains the same runtime, exposes the same services, or routes those services over `55ff`/`56ff`.

The Python files contain RT-Thread copyright and service code, but that is provenance metadata for the SDK/runtime, not a self-identification of the watch’s firmware OS.

### 6.2 Negative firmware and capture evidence

A raw search of `firmware/firmware_downloaded.bin` found no ASCII strings for `_link_up`, `_dev_info`, `fal_partition_*`, `msh_exec`, `lsdir_svc`, `realthread`, or `persim`. The current cautious research note records the same limitation at `docs/FIRMWARE_URPC_FAL_COMMUNICATION_RESEARCH.md:23-30`.

The official upload capture used `55ff/33f1/33f2` and `56ff/34f1/34f2`; it used none of `6001/6002`, `6101/6102`, `ffd1`, `6387/6487`, or `fd03/fd04`, and no non-payload uRPC signature was found. See `docs/QCY_APP_SNOOPING_PLAYBOOK_2026-06-08.md:515-522` and the generated summary at `recon/snoop_sessions/20260609_002616_official_dial_upload_small/att_summary.md:70-82`.

Earlier probes also timed out or produced silence. The chronology is recorded at `research/JOURNAL.md:637-685`. Those probes are useful negative evidence, but they do not prove that no alternate routing or future firmware capability exists.

### 6.3 Correct uRPC/FAL classification

| Claim | Classification | Reason |
|---|---|---|
| APK assets implement uRPC/FAL-like operations | **Confirmed** | Directly visible in the bundled Python source. |
| Those assets run in the Android app runtime | **Confirmed** | Android asset extraction, JNI, and `WearService` integration show this. |
| The GTS firmware exports the same uRPC/FAL services over BLE | **Unresolved** | No matching firmware symbols, official GTS traffic, or successful link-up. |
| uRPC is impossible on this watch | **Unresolved** | The impossibility claim is unsupported; failed probes do not prove impossibility. |
| uRPC is proven to be watch-internal only | **Speculative** | The current negative evidence does not establish the daemon boundary. |
| FAL erase/write/shell is safe to productize | **Contradicted** | The repository explicitly prohibits these operations; no safe product path is evidenced. |

The correct product/research decision is: **do not build product features on BLE uRPC/FAL until an official capture or other strong evidence demonstrates a working link-up.** This is a risk-control decision, not a claim that the capability can never exist.

---

## 7. Battery evidence

### 7.1 Standard `0x2A19`

The standard Battery Level UUID is explicitly identified in `UUIDUtils.java:6` and the GATT cache at `01_preflight.txt:1171-1173`. Recorded reads in the research journal repeatedly returned `0x64` / 100% (`research/JOURNAL.md:497-502`).

The defensible statement is:

> In the recorded GTS sessions, standard `0x2A19` reads returned 100% even when the physical battery was believed to be lower.

“Always returns 100%” is too strong as a universal firmware law; the repository has a finite set of observations, not an exhaustive state matrix. The value should be treated as unreliable for this device family.

### 7.2 `e5 11 00 XX` is a candidate, not a confirmed battery protocol

The official/baseline summaries identify recurring notifications of the form:

```text
e5 11 00 XX
```

The baseline summary reports values corresponding to 64–84% at `recon/snoop_sessions/20260609_000303_baseline_connected_idle_payload/att_summary.md:55-69`. The official upload session reports `95`, `96`, and `95` at `recon/snoop_sessions/20260609_002616_official_dial_upload_small/att_summary.md:55-62`.

That is a useful hypothesis, but the repository does not contain a controlled comparison in which the same watch/app UI value, charging state, and `e511` value were recorded together. `docs/REAL_BATTERY_E511_CANDIDATE.md:15-22` correctly labels the interpretation as a candidate and treats `e5110000` during apply traffic as a transient sentinel.

The old journal’s `26 03 00 -> 26 03 01` battery interpretation is contradicted by the official upload capture: `26 03 00` is sent after the `27` stream and is echoed as the finish/apply command (`QCY_APP_SNOOPING_PLAYBOOK_2026-06-08.md:464-477`).

**Finding — Confirmed:** `0x2A19` was unreliable in recorded reads.  
**Finding — Speculative:** `e5 11 00 XX` is the real battery percentage.  
**Finding — Contradicted:** `26 03 00` is established as a battery query by the current evidence.

---

## 8. Watchface binary format and upload protocol

### 8.1 High-confidence container layout

The decompiled app defines the global header and entry fields directly:

- `WatchConfigInfo.java:3-12` defines the 24-byte global header fields.
- `PicTypeConfigInfo.java:3-12` defines the 24-byte picture-entry fields.
- `Rgb.java:67-227` parses the global record, entry records, dimensions, addresses, animation fields, and payload boundaries.
- `Rgb.java:1057-1081` reconstructs the header/table/data stream.
- `Rgb.java:1086-1092` computes CRC32 starting at byte 24.

The resulting layout is:

| Offset | Size | Field | Endianness / interpretation |
|---:|---:|---|---|
| `0x00` | 4 | `snNo` | 4-byte app field; not necessarily printable text |
| `0x04` | 4 | file/data size | little-endian in the app serializer |
| `0x08` | 4 | CRC32 | little-endian stored value; CRC covers bytes from offset 24 onward |
| `0x0C` | 2 | width | little-endian |
| `0x0E` | 2 | height | little-endian |
| `0x10` | 1 | screen/type byte | semantic mapping unresolved |
| `0x11` | 1 | background flag | app field |
| `0x12` | 1 | valid/flag byte | app field named `isWatchVaild` |
| `0x13` | 5 | reserved/tail | preserve unless a stronger format proof exists |
| `0x18` | 24 each | picture entries | repeated records |
| after table | 2 | separator/reserved gap | present in the official sample and serializer layout |
| thereafter | variable | picture data | offsets in entries are absolute file offsets |

The app’s `stitchingArrays()` adds a two-byte tail when placing the final entry at `Rgb.java:1063-1069`; `PicUtils.assignedAddress()` begins data allocation at `((entry_count + 1) * 24) + 2` at `PicUtils.java:98-121`.

### 8.2 Entry fields

Each 24-byte entry contains:

```text
+0x00  u16 type
+0x02  u16 width
+0x04  u32 pic_start_addr
+0x08  u16 height
+0x0A  u16 x
+0x0C  u16 y
+0x0E  u16 animation_time
+0x10  u8  animation_count
+0x11  7 bytes reserved
```

The absolute-address interpretation is supported by the parser and by the official sample. The earlier journal layout at `research/JOURNAL.md:345-372` omits the two-byte separator and should not be treated as the complete container specification.

### 8.3 `Blue Dial.bin` cross-check

The official capture’s downloaded file and reconstructed ATT payload are identical. The file has:

- Length: `1,017,742` bytes.
- SHA-256: `566ADCD58545ADADD4E1021FEC103EAC2DBC1F4A30D9692F4D52C953C0E2A0AE`.
- Stored header size field: `1,017,718` bytes (total minus the 24-byte global header).
- Stored CRC32: `0xB327113B`.
- Recomputed CRC32 over bytes `[24:]`: `0xB327113B`.
- Width/height: `240 x 280`.
- 18 entries.
- Entry table ending at `0x1C8`.
- Two zero bytes at `0x1C8..0x1C9`.
- First picture offset: `0x1CA`.

The exact file hash appears in `recon/snoop_sessions/20260609_002616_official_dial_upload_small/SHA256SUMS.txt:14` and `:29`; the reconstruction proof is summarized at `docs/QCY_APP_SNOOPING_PLAYBOOK_2026-06-08.md:493-501`.

The sample’s entry types are in ascending order, and the spans between its unique picture addresses match raw `width * height * 2 * frame_count` sizes; duplicate entries intentionally share an address. That confirms a normal uncompressed RGB565 path for this sample. It does not prove that every valid watchface uses only that path.

### 8.4 RGB565 and compression

The normal serializer converts Android pixels to RGB565 and writes the high byte followed by the low byte at `Rgb.java:485-496`. The parser reverses that byte order for Android `RGB_565` bitmaps at `Rgb.java:613-624`.

The app also contains an explicit alternate compression path:

- `addHeadBeForeCompress()` adds a small compression header at `Rgb.java:374-379`.
- `picDataCompress()` emits length-prefixed compressed records at `Rgb.java:866-946`.
- The parser has a branch that reads four-byte compressed lengths instead of calculating only `width * height * 2` at `Rgb.java:146-165` and `:196-212`.

Therefore the claim that watchface pixel data is universally uncompressed RGB565 is too broad. The correct statement is:

> RGB565 is the normal/observed path, and the APK explicitly supports a compressed representation for applicable entries or modes.

### 8.5 Upload packet format

The official capture establishes the wire format more strongly than older notes:

```text
26 02                         start/prepare
27 <seq_hi> <seq_lo> <data>  data chunks
26 03 04                      progress/sector ACK
26 03 00                      finish/apply
```

The capture summary reports:

- 4,223 upload chunks.
- Sequence range `0..4222`, contiguous.
- 4,222 full packets of 244 bytes: 1 command byte + 2 sequence bytes + 241 payload bytes.
- One final packet of 243 bytes carrying 240 payload bytes.
- Reconstructed payload length `1,017,742` bytes.

These values are recorded at `recon/snoop_sessions/20260609_002616_official_dial_upload_small/att_summary.md:73-78` and explained at `docs/QCY_APP_SNOOPING_PLAYBOOK_2026-06-08.md:464-501`.

The older journal statement that the format uses 240-byte chunks at `research/JOURNAL.md:242-247` is stale for this official capture. The decompiled app has a dynamic communication-length preference (`SPUtil.java:355-357`, `:893-895`), so a fixed 240-byte assumption in an older tool or default should not override the observed packet lengths.

### 8.6 Entry ordering, screen type, and complication meanings

The app’s `PicTypeConfigInfo.compareTo()` sorts by decoded type ID at `PicTypeConfigInfo.java:14-17`, and `generationSortArrays()` inserts/replaces entries according to numeric type order at `Rgb.java:627-805`. The official `Blue Dial.bin` sample is also sorted.

This confirms an app serialization convention. It does **not** prove the firmware requires sorted entries or that an unsorted file freezes the watch. The current repository has no controlled, durable unsorted-entry experiment with a reproducible observation. The statement at `research/JOURNAL.md:395` should therefore be downgraded from invariant to hypothesis.

The app parses a screen-type byte at `OnlineDialUtil.java:75-77` and stores it, but the examined source does not establish the claimed universal mapping “0 = LCD, 1 = AMOLED.” In fact, `SPUtil.setDialScreenType()` normalizes a value of zero to `2` at `SPUtil.java:816-820`. The semantic meaning of the values is **unresolved**.

The strongest complication evidence is still the focused mapping in `docs/FIRMWARE_WATCHFACE_TYPE_EVIDENCE.md:37-72` and `docs/OFFICIAL_WATCHFACE_ENTRY_MAPPING.md:20-49`: steps, temperature, heart rate, calories, weather, and battery-related entries have varying confidence. A numeric ID registry should not be presented as complete merely because the app has a generic type field.

### 8.7 OOB `pic_start_addr` claim

The repository contains tools that mutate `pic_start_addr` and recalculate CRC:

- `tools/craft_oob_watchface.py:9-66` creates a file-end-relative out-of-bounds candidate.
- `tools/craft_oob_watchface.py:68-92` can set an absolute address.
- `tools/sweep_oob.py:8-40` generates a sweep of such files.
- `designssweep/` contains generated `oob_000` through `oob_034` payloads.

Those artifacts prove that a test generator exists. They do not prove that the watch dereferenced an invalid address, displayed bytes from another memory region, or disclosed flash. The project nevertheless marks the vulnerability as confirmed in `PLAN.md:29` and `docs/READ_BEFORE_START.md:18`.

No durable watch observation, paired before/after screenshot, decoded leaked address, or btsnoop artifact in the repository establishes the claimed leak.

**Finding — Speculative/unresolved:** malformed `pic_start_addr` may expose an out-of-bounds read or other malformed-watchface behavior.  
**Finding — Contradicted as a completed result:** “OOB read vulnerability confirmed.”  
**Finding — Confirmed:** generated test payloads exist.

This area should remain lab-only and should not be used as a firmware-extraction or product capability until a controlled, non-destructive observation is preserved.

---

## 9. Cross-document reconciliation

The main documentation files are useful research history, but they currently mix confirmed observations, stale hypotheses, and overclaims. The following are the corrections that should be carried forward.

| Claim | Current strongest evidence | Status | Correction |
|---|---|---|---|
| GTS is exactly RTL8773E Cortex-M33 | Raw image names multiple Realtek variants; no CPU self-ID | **Unresolved** | Say RTL87x3-family / likely RTL8773E application image; do not assert M33. |
| GTS is RTL8763E Cortex-M4F | `docs/FIRMWARE_MAP.md:3-11` and `diagrams/firmware_mindmap.md:3-7` | **Unresolved** | Do not assert M4F or exclusive RTL8763E. |
| Firmware contains RT-Thread/MicroPython | Historical journal entries 003/004; no matching raw strings; later correction at `JOURNAL.md:737-741` | **Unresolved** | Retain as a rejected/unsupported hypothesis, not a system fact. |
| GTS uses UTE/Yucheng | Model routing, UUIDs, capture | **Confirmed** | Keep as the selected GTS path. |
| UTE/Yucheng is the Eastapex protocol | `PLAN.md:17`, `READ_BEFORE_START.md:35-37` | **Contradicted** | Separate UTE from Eastapex; APK contains both SDK families. |
| `d0ff` is custom UTE | UUID source and RealSil DFU package at `ConnectParams.java:24-35` | **Contradicted** | Call it a RealSil/DFU/device-descriptor service. |
| `d0ff` descriptors prove a complete partition map | `logs/d0ff_dump.txt` plus speculative `parse_d0ff.py:32-78` | **Speculative** | Preserve raw bytes; label semantics provisional. |
| uRPC/FAL is externally reachable | Android-side Python runtime, failed probes, no official GTS traffic | **Unresolved** | Treat as unavailable for product work until positively demonstrated. |
| `0x2A19` is always 100% | Finite recorded reads at `JOURNAL.md:497-502` | **Confirmed for captures; universal claim unsupported** | Display as unreliable, not as an absolute firmware law. |
| `e5 11 00 XX` is real battery | Repeated candidate values, no controlled comparison | **Speculative** | Keep candidate label. |
| `26 03 00` is a battery query | Official upload finish flow | **Contradicted** | Treat as finish/apply in this context. |
| Upload chunks are 240 bytes | Older `JOURNAL.md:242-247`; official capture | **Contradicted for captured official flow** | Use observed 241-byte full payloads and 240-byte final payload. |
| Watchfaces are universally uncompressed RGB565 | Normal serializer plus explicit compression path in `Rgb.java:866-946` | **Contradicted as universal** | Distinguish normal raw path from optional compressed path. |
| Unsorted entries freeze the watch | App sorting convention and sorted sample only | **Speculative** | Do not encode as a proven firmware invariant. |
| OOB read is confirmed | Payload generators only; no observation | **Unresolved** | Remove “confirmed” wording. |

The same corrections should be propagated to `diagrams/firmware_mindmap.md`, which repeats the M4F, vector-table, erased-padding, d0ff, and “uRPC internal-only” claims at `:3-71`, `:86-91`, and `:346-369`.

---

## 10. Corrected working model for future work

For product and research planning, use the following model:

1. **Primary GTS BLE path:** UTE/Yucheng `55ff/33f1/33f2` for control and `56ff/34f1/34f2` for dial/upload traffic.
2. **Read-only device metadata:** selected `d0ff` descriptors (`ffd2`, `fff1`, `ffe0`, `fff3`, `fff4`) may be collected, but their meanings must be corroborated before being treated as a flash map.
3. **Forbidden exploratory plane:** do not write `d0ff/ffd1`; project rules prohibit reset/kick and other dangerous writes.
4. **No product dependency on uRPC/FAL:** Android-side source demonstrates an SDK capability, not a GTS BLE capability. Require an official capture or equivalent strong evidence before revisiting it.
5. **Battery:** show standard `0x2A19` as an unreliable diagnostic; keep `e51100XX` labeled as a candidate until correlated with the app/watch UI.
6. **Watchface compiler:** preserve unknown header/tail fields, use the 24-byte header/entry model, include the two-byte table gap, validate absolute offsets, CRC32, frame counts, and the device-reported `26 01` size limit. Do not assume every entry is raw RGB565.
7. **Firmware map:** treat section names as hypotheses until supported by image records, code references, or a validated parser. In particular, do not label `0x0E00` a vector table or `0x12BE00-0x138000` erased flash.
8. **Security testing:** malformed watchface and uRPC/FAL experiments remain isolated lab work. No exploit claim should be published from generated payloads alone.

---

## Appendix A — High-value artifact references

| Artifact | What it establishes |
|---|---|
| `firmware/firmware_downloaded.bin` | Primary OTA image; raw offsets and strings cited in this report. |
| `docs/RH303LDV002985_FIRMWARE_WEB_API_RESEARCH.md:103-118` | Download URL, length, and recorded hashes. |
| `firmware_extract/all_strings.txt:320-324,1476,3353,7721,10982-10983` | Realtek, FTL, LittleFS, firmware label, and BBPRO string evidence. |
| `jadx/output/classes4/sources/com/qcymall/earphonesetup/v3ui/mamager/BindWatchManager.java:45-49` | Model ID `35572`. |
| `jadx/output/classes4/sources/com/qcymall/earphonesetup/v3ui/mamager/QCYWatchManager.java:546-560,822-845` | Model-family manager routing. |
| `jadx/output/classes5/sources/com/yc/pedometer/utils/UUIDUtils.java:6,10-15,28-30` | Battery, UTE, and `d0ff` UUIDs. |
| `jadx/output/classes4/sources/com/realsil/sdk/dfu/utils/ConnectParams.java:24-35` | `d0ff`/`6287` as RealSil DFU defaults. |
| `recon/snoop_sessions/20260609_002616_official_dial_upload_small/01_preflight.txt:1155-1192` | Actual GATT UUID/handle/property map. |
| `logs/d0ff_dump.txt:5-31` | Raw read-only `d0ff` values. |
| `recon/snoop_sessions/20260609_002616_official_dial_upload_small/att_summary.md:73-82` | Official upload chunk counts, sequences, and no side-channel use. |
| `recon/snoop_sessions/20260609_002616_official_dial_upload_small/SHA256SUMS.txt:14,29` | Blue Dial and reconstructed-payload hashes. |
| `jadx/output/classes5/sources/com/yc/pedometer/dial/Rgb.java:67-227,374-379,485-496,627-805,866-946,1057-1092` | Watchface parser, serializer, compression, ordering, and CRC behavior. |
| `jadx/output/classes5/sources/com/yc/pedometer/sdk/WriteCommandToBLE.java:1106-1108,1791-1816,2007-2100,511-513` | App-side dial start, data, progress, and finish behavior. |
| `jadx/output/classes4/sources/com/realthread/persimwear/common/Utils.java:120-147` and `jadx/output/classes4/sources/com/realthread/persimwear/WearService.java:57-112` | Android-side extraction and execution of Python/uRPC assets. |

## Appendix B — Reproducibility notes

All findings in this report can be rechecked offline from the repository. The most useful independent checks are:

```powershell
Get-FileHash firmware\firmware_downloaded.bin -Algorithm SHA256
Get-FileHash backup\firmware_RH303LDV002985_0b58f170.bin -Algorithm SHA256
Get-FileHash firmware_extract\firmware_downloaded.bin -Algorithm SHA256
Get-FileHash research\firmware_for_ghidra_0x00000000.bin -Algorithm SHA256
```

For the watchface reconstruction, compare the two files recorded in the official session’s `SHA256SUMS.txt`:

```text
Blue Dial.bin
reconstructed_upload_from_att.bin
```

For descriptor semantics, preserve the raw hex first. Do not promote a value to a named partition or battery field until an independent source explains its layout.

**Audit disposition:** the report is an evidence audit, not an implementation change. No live protocol behavior was tested and no protected artifact was modified.
