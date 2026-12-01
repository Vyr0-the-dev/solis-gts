# Reverse-Engineering Evidence Ledger — 2026-09-26

## Scope and safety

Offline consolidation of repository artifacts, APK/JADX sources, historical snoop captures, and current C# code. No live BLE, OTA, DFU, firmware write, or protected-artifact modification was performed for this ledger.

## Confidence vocabulary

- **Confirmed** — directly reproducible from a primary artifact, source bytes/code, or repeated recorded observation.
- **Source-derived** — read from decompiled phone-app code; describes app behavior, not proven watch-firmware behavior.
- **Internal-only** — proven only by repository tests or in-memory fixtures; not device acceptance.
- **Unverified/Unknown** — plausible but unsupported.
- **Contradicted** — conflicts with stronger evidence.

Evidence priority: raw bytes/hashes > primary source > official capture > recorded GATT read > narrative docs.

## High-confidence confirmed evidence

| Area | Finding | Primary evidence |
|---|---|---|
| Firmware identity | `firmware/firmware_downloaded.bin` is 1,748,504 bytes, SHA-256 `C6A360CD47C1492C30BD38783676A2B4BD41E56482624819E73DC2487912F13D` | Artifact hash; `docs/RE_FIRMWARE_AUDIT_2026-09-25.md` |
| RealSil container | Pack signature `0x4D47`, version 3, target IC type 11, 10 enabled subfiles | `RealSilPackReader`, `f/a.java`, real artifact tests |
| Subfile layout | MP header 512 bytes; auth/header region 304; DFU header at relative offset 816; records use `record_size = 512 + MP_data_length` | `BaseBinInputStream.java`, `RealSilPackReader` |
| Manifest | UTF-16 filename + duplicated 512-byte MP header; MP header equality is checked | `RealSilPackReader`; `docs/RE_REALSIL_PACK_2026-09-25.md` |
| GATT channels | Live `33F1/33F2` and `34F1/34F2`; APK routing uses the same channels | Live scan + `UUIDUtils.java`, `WriteCommandToBLE.java` |
| D0FF | RealSil/DFU service; live FFD1 is write-without-response, FFF1/FFE0/FFF4 are read-only | `ConnectParams.java`, RealSil SDK, live preflight |
| Watchface container | 24-byte header, N×24 entries, 2-byte separator, LE fields | `WatchConfigInfo.java`, `PicTypeConfigInfo.java`, `Rgb.java`, 7-dial corpus |
| Watchface CRC | CRC32 over bytes `[24..EOF]`, initial `0xffffffff`, final complement | `Rgb.java:1086-1092`, corpus and Blue Dial hash |
| Watchface payload | Raw size `width*height*2*animationCount`; shared addresses are intentional | `Rgb.java:146-212`, `PicUtils.java`, corpus |
| Official upload reconstruction | `Blue Dial.bin` reconstructed byte-for-byte from the official capture (4,223 chunks; identical SHA-256) | `att_summary.md`, `QCY_APP_SNOOPING_PLAYBOOK_2026-06-08.md`, `SHA256SUMS.txt` |

## Source-derived, not yet device-proven

| Area | Finding | Limitation |
|---|---|---|
| Online-dial packet framing | `0x27`, big-endian u16 section, payload chunk `maxCommunicationLength-3`, finish `26 03 00` | Derived from `WriteCommandToBLE.java`; no new live write |
| Official capture chunking | 241-byte payload / 244-byte packet; 4,222 full plus one 243-byte packet | Historical capture, not a new session |
| ACK cadence | Rising `cumulativePayload/4096` boundary predicts the observed 248 `26 03 04` notifications | C# flow planner models the boundary, not retry/delay behavior |
| Watchface capability response | `26 01` reports 240×280, screen 1, max data 1,048,576, compatibility 2 | Live/official capture exists; semantics beyond those fields remain partial |
| Compressed wire framing | Each compressed frame begins with a 4-byte little-endian length; `30 10 ...` is compressor input only | Corrected from APK source; no real compressed dial has been observed |
| RealSil MP TLVs | `u16 LE type + u8 length + value`; types 1,2,3,4,17,18,19,20,21,22 | Source-derived; unknown TLVs are preserved |
| UTE routing | Model `35572` routes to UTE path; Eastapex is a separate `0x9000` family | APK routing, not firmware proof |

## Internal-only evidence

These results are reproducible but do **not** prove the watch accepts the data:

- C# parser/adapter tests and Rust FFI round trips.
- 76 `[Fact]` tests across the current C# suite.
- Rust crate builds; Rust behavioral test count remains zero.
- C# `WatchfaceBinaryParser` raw container and compressed-size tests.
- `OnlineDialPacketBuilder`, response parser, and flow planner.
- WPF export adapter/provider integration and editor/recent-project features.
- All green test suites and Git `fsck` results.

## Unverified or contradicted claims

| Claim | Status | Reason |
|---|---|---|
| Primary SoC / CPU | **Corrected and resolved** | **Realtek RTL8763E**, MCU = **Realtek "Real-M300" (CM33-like), 32-bit ARMv8-M Mainline @ 100 MHz, no FPU, no TrustZone**. Vendor part-number table (`realmcu.com/en/ProductsOverview/Dual-Mode-BT`) is decisive. The repo's historical "Cortex-M4F @ 160 MHz" is verbatim the **RTL8773D** column — a source mix-up, not our part. `RTL8773E` in our pack is boot/patch only. See `docs/RE_RTL8763E_CPU_CORE_RESEARCH_2026-09-29.md`. |
| `FFF1` is a uRPC write entry point | Contradicted as an established claim | Live FFF1 is read-only; no FFF1 write capture |
| FFE0/FFF4 are a verified flash partition map | Unverified | Raw bytes are real; a fresh 6-byte LE record parse is internally consistent (`0x97 = 0x0000a000`), but field semantics and relation to flash partitions remain unknown |
| `FFF1` bytes are firmware version/RAM/build fields | Unverified | RealSil X0000 fields are known; those semantic labels were guesses. Byte layout fully confirmed by clean decompile (`icType/specVersion/secureVersion/mode/maxBufferCheck/otaTempBufferSize/imageVersionIndicator`). |
| `e51100XX` is the real battery percentage | Unverified | Candidate only; no controlled correlation |
| `A2` response is a battery percentage | Contradicted | Live `A2`→12 and capture `A2 2B`→43 while `e5 11`→81-64 and `0x2A19`→100 in the same window; `A2` never claims a percentage |
| `0x2A19` universally always returns 100% | Overstated | Repeated sessions show 100%, but this is not an exhaustive state matrix |
| uRPC/FAL is reachable over BLE | Contradicted — **confirmed not reachable on this watch** | uRPC/MCF stack is **phone-side and BLE-capable** but bridges to GATT service `0800`/`0813`/`0814` (`BluetoothProfileBLE:363`, `QcWearWatchManager:465-467`) which the WA22GTSA does **not** expose (absent in all 13 GATT inventories). GTS routes to UTE/Yucheng (`33F1/34F1`) where no `0xFC` framing exists (0 hits in 9,935 captured ATT packets). See `docs/RE_URPC_FAL_REACHABILITY_AUDIT_2026-09-29.md` |
| uRPC is definitely watch-internal-only | Contradicted and **resolved** | Correct statement: the stack is **phone-side**, genuinely BLE-capable, but routed to a service this watch does not expose and a different model family (`modelId & 0xF000 == 0xC000`). Prior negative probes on 33F1/34F1/6101 were a routing artifact, not watch behaviour. |
| OOB read vulnerability is confirmed | Contradicted as completed work | Generators exist; no durable watch observation or leak proof |
| `26 03 00` is a battery query | Contradicted | Source/capture identify it as finish/apply command |
| Unsorted entries freeze the watch | Unverified | App sorting convention exists; no controlled device test |
| `screenType 0/1` is a stable LCD/AMOLED mapping | **Resolved for this device** | `screenType = 1` in **110/110** official dials, and the live `26 01` capability response also reports `1`. Emitting 0 is wrong for the GTS. |
| Custom type 1/2/3 analog hands render | **Unverified/negative — wrong suspected cause** | Type IDs are correct (`1/2/3` = hour/minute/second, `cmp r0,#1/#2/#3` in firmware; all three appear in official `Fresh_Clock`). The prior `fwtest_analog_hands_123.bin` also carried `screenType=0` **and** PNG frames, both of which are wrong. See the pixel-format census below. |
| Watchface frames are stored as PNG | **Corrected: no** | Frames are **raw 2 bytes per pixel, RGB565 big-endian**. `frame_bytes = width × height × 2`, proven by address-chain over **975 entries / 43 type IDs / 110 official dials with 0 violations**, and 0/975 frames begin with a PNG signature. **The WPF pipeline is not defective**: the editor emits base64 PNG, which the Rust compiler consumes and converts itself via `img::encode_rgb565_be` (`binary.rs:343`). An earlier claim that the pipeline was "structurally wrong" is **retracted** — it came from decoding the samples little-endian. See `docs/RE_WATCHFACE_PIXEL_FORMAT_CENSUS_2026-09-29.md`. |
| `hasBg` header flag semantics | **Resolved** | Non-zero in 110/110 official dials. Every shipping asset sets it. |
| Digit elements need exactly 14 frames | **New, confirmed** | Every digit-bearing type (4, 5, 11, 13, 15, 19, 21, 25, 27, 30, 33, 43–46, 57–59) uses `animation_cnt = 14` — 10 digit pairs plus separator slots. |
| The watch rotates hands at runtime | **New, confirmed** | Official hands are narrow centre-anchored vertical strips (hour 12×60, minute 12×83, second 10×102, all at x=120 y=140) holding only two values (`0x0000` background and one colour, e.g. `0xBE11`). Decoded visually: a clean vertical bar, nothing else. A hand entry is a strip the device rotates, **not** a pre-rotated bitmap. |
| Full compressed RLE pixels are decoded | Unimplemented | Current C# reader only validates block ranges. Independently, the census shows **no RLE**: frame sizes are exactly `w × h × 2`, so this "compression" claim looks unfounded. |
| RealSil per-image header has a verifiable CRC-16 | **Corrected: no** | Clean decompile + smali: the field the SDK *logs* as `crc16` (`this.r`) is **never validated** (all 12 bytecode references are writes or log-only reads). The SDK contains **no CRC-16 implementation at all** — `BaseDfuTask.a(byte[],int)` is a plain XOR-of-LE16-words checksum (`0x0000` init, no polynomial) computed over the just-written packet and compared against the *watch reply*, not the header. `CommonFuns.ffGetCrc16` is CRC-32>>16 with zero callers. |
| RealSil 32-byte field is a locally-verified SHA-256 | **Corrected: no** | There is **no SHA-256 anywhere in `classes4.dex`**. `parseImageHeaderEx()` copies the 32 bytes verbatim and ships them to the device via `CMD_CHECK_IMAGE (0x0610)`; the **watch** returns the verdict. See `docs/RE_REALSIL_CRC_SHA_CLEAN_DECOMPILE_2026-09-29.md`. |
| `26 03 00` from a notification is device-finished | Direction-ambiguous | Parser is direction-agnostic; capture shows app write plus echo |

## Known C# / APK divergences to resolve

1. `WatchfaceBinaryParser` uses `Math.Max(animationCount, 1)` while APK loops use the raw animation byte. This is deliberate hardening for malformed files but is not identical to APK behavior; add an explicit contract test or document the choice.
2. `OnlineDialPacketBuilder` now matches the upstream `maxCommunicationLength < 40 -> 100` clamp from `WriteCommandToBLE.java:527-532`; regression-tested with a 97-byte chunk.
3. `OnlineDialFlowPlanner` models the 4096-byte ACK boundary only; it does not model 10-section delays, retries, timeouts, or write-failure recovery.
4. `OnlineDialResponseParser` is direction-agnostic. It cannot distinguish an app-written `26 03 00` from a device notification with the same bytes.
5. The online-dial flow slice is committed as `5aefe5e` plus the F1 correction; its tests remain internal, not device acceptance.
6. `compressedMode` is an explicit per-file opt-in, not a device-capability switch. The corpus audit shows that enabling it for type IDs 1–3/35–46 on ordinary vendor dials produces 20 hard failures and 7 silent wrong payloads.
7. F1 (trailing-partial ACK) and F4 (variable response frames) were corrected with regression tests; see the committed correction reports.
8. The C# online-dial classes are not connected to `BleService`; there is no C# MTU negotiation, `34F1` write, `33F2` subscription, or ACK wait.
9. F3 handshake bytes are observed in the official-app capture but are not modeled or sent by PC-side code; `tools/ble_worker.py` still has a trailing-ACK/MTU defect.

## Validation backlog (offline first)

1. Compare the C# packet builder against the official capture byte-for-byte, including section numbering and final partial packet.
2. Compressed-file search is complete for the current repository: 110 vendor artifacts, zero genuine compressed files. Keep `compressedMode` opt-in and do not infer it from capability alone. If compressed custom-dial data is later captured, test that artifact separately; an APK compressor round-trip remains source-consistent, not device-proven.
3. FFF4 record re-parse completed: count 9 plus nine 6-byte records; sizes are `0x2000, 0x14f000, 0x20000, 0x60000, 0xa000, 0x2000, 0x32000, 0x1a000, 0x29000`; the alleged `0x0a00` discrepancy is not present. The record grammar/field semantics are still unverified.
4. Chip-offset re-check completed: `fw[0xCF:0xCF+8] == b'RTL8773E'`; the analyzer’s `fw[0xCE:0xCE+8]` slice begins with a space and truncates the final `E`, so its printed chip label is off by one byte. The multi-variant string table remains the stronger evidence.
5. **SoC identified**: the running app image is **Realtek RTL8763E**, MCU = **Real-M300 (CM33-like), ARMv8-M Mainline @ 100 MHz, no FPU, no TrustZone** (vendor part-number table). The historical "Cortex-M4F @ 160 MHz" claim in `FIRMWARE_MAP.md` / `diagrams/` is the **RTL8773D** column copied into the wrong row. `RTL8773E`/`RTL8773` in our pack are boot/patch subfiles only. See `docs/RE_SOC_IDENTITY_OFFLINE_2026-09-29.md` and `docs/RE_RTL8763E_CPU_CORE_RESEARCH_2026-09-29.md`.
6. **Per-subfile framing corrected**: `subfile = [512 MP][304 auth][12 DFU][mpDataLength − 828]`; the post-DFU payload begins with a **1,024-byte Realtek image header**, not an ARM vector table. `DFU[8:11]` is `mpDataLength − 1024` (body size after that header), **not** `imageVersion`; the real version is MP TLV22 (duplicated at payload+0x54). The ISR/vector table lives in SRAM, not in flash (`Can not move ISR to flash!` at 0x6D390).
5. F1 is fixed and regression-tested; F4 is fixed and regression-tested. Do not reopen them without a failing capture.
6. F3 handshake is captured and documented, but PC-side modeling/execution remains intentionally deferred because `26 02` is prohibited.
7. F2 real write transport remains open; the separate read-only WinRT probe is live-validated for GATT/identity, with no write path. Keep protocol classes orphaned until a write adapter is designed, and never wire them to the mock BLE service.
8. Update stale narrative docs only after these checks; do not rewrite history or claim device acceptance.

## Current repository/testing state

- Code baseline: `ec8b0b0 feat: add throughput connection parameter probe` plus `2f88273 perf: pipeline online dial writes`; documentation-only commits may follow. Post-commit verification completed with 96 C# tests passed, 3 stdlib parser tests passed, WinRT probe build 0 errors/0 warnings, and firmware hash unchanged.
- A hardware-independent `IOnlineDialTransport` seam and in-memory recording adapter are committed; the separate read-only WinRT probe is live-validated, but no WinRT/Bleak write transport is connected.
- `OnlineDialUploadCoordinator` is committed; it sends only data/finish steps and never generates the `26 02` handshake.
- F1 trailing-partial ACK deadlock and F4 variable response-frame rejection were corrected in committed slices.
- F3 handshake (`26 01`/`26 02`) is confirmed in the official-app capture, but no PC-side handshake model or command is implemented/sent.
- Firmware hash remained unchanged throughout all committed slices.
- No live BLE write has been performed in this validation phase.

## Live read-only WinRT probe

The standalone WinRT probe was run against exact MAC `78:02:B7:E1:28:10` with `--read-identity`. It returned `QCY Watch GTS-2810`, enumerated the full GATT surface, and read the Generic Attribute `1800/2A00` name plus battery `180F/2A19` (100, marked unreliable). No write/CCCD/handshake path exists in the probe. An initial identity null was traced to the probe looking for `2A00` under `180A`; the live watch exposes it under `1800`, and the probe was corrected and rerun successfully. The unsupported `--read` spelling fails during argument parsing before device I/O; the supported flag is `--read-identity`.

## Live read-only query verification (2026-09-29)

The production `WinRtOnlineDial --query --confirm` path was run against `78:02:B7:E1:28:10`. It sent only four read-only getters (`26 01`, `26 05 00`, `A1`, `A2`) with `33F1` WriteWithResponse. Results:

- **config**: dialNumber=201101, 240×280, screenType=1, maxDialDataSize=1 MiB, compatibilityLevel=2, **watchFaceCount=1**
- **dial slot 0** (`26 05 00`): slot=0, dialId=201101, isEmpty=false
- **firmware** (`A1`): `RH303LDV002985`
- **battery** (`A2`): rawValue=12, percent=null, isReliable=false

Two corrections to earlier notes:

1. `26 05 <slot>` is a **read-only query** (`WriteCommandToBLE.queryWhichWatchFaceInfo`, line 1232-1233 writes `{38,5,slot}`; `BluetoothLeService:5220-5221` handles the response). The **setter** is `26 06 <slot>` (`setSerialNumber`, line 3005) and was never sent. Earlier ledger text calling `26 05` a setter was wrong.
2. `A2` is **not** a battery percentage: live 12, capture 43, versus `e5 11` 81→64 and `0x2A19` 100. Three channels, three values; `A2` semantics unknown.

Dial ID → name mapping is **phone-side**: store dials occupy IDs 7486–7585 (`manifest.json`); the watch returned 201101, outside that range — the custom upload assigned the watch its own internal ID. The watch never stores the dial name. See `docs/RE_LIVE_DEVICE_VERIFICATION_2026-09-29.md`.

## PC-side official-sequence upload (confirmed transport)

With explicit one-time user authorization and accepted `26 02` risk, a temporary one-shot uploader executed the official-capture sequence for the verified Blue Dial: bind `33 02 01 68 75 19`, time sync, `26 01`, 14 `d1 0c 02/d1 0c 00` exchanges, one `26 02`, 4,223 `34F1/0x27` packets, 248 `26 03 04` ACKs, and one `26 03 00`. No retry/timeout occurred. A post-send WinRT read-only probe reconnected successfully. Transport completion is confirmed; visual watchface application remains a human observation.

## New official-app capture (confirmed)

The user-operated QCY app capture at `recon/snoop_sessions/20260926_014106_official_dial_upload` independently confirms one real upload session: 4,223 contiguous `0x27` packets, 241-byte payloads plus a 240-byte final payload, 248 `26 03 04` ACKs and one `26 03 00`, byte-identical Blue Dial reassembly (`566adcd58545adadd4e1021fec103eac2dbc1f4a30d9692f4d52c953c0e2a0ae`). The phone app sent the observed `26 02`; the agent did not send it. This upgrades the historical framing from source-derived to confirmed for one session, while generalization to other firmware remains open. The collection parser’s truncated-ATT crash and UTF-16 redirection were fixed offline; 3 stdlib parser regression tests pass.

## Real capture validation result

`docs/RE_ONLINE_DIAL_CAPTURE_AUDIT_2026-09-26.md` independently parsed the historical official-dial session `recon/snoop_sessions/20260609_002616_official_dial_upload_small/`:

- 4,223 contiguous `0x27` packets, sections `0..4222`; 241-byte payload for 4,222 packets and 240 bytes for the final packet.
- Reassembly is byte-identical to `Blue Dial.bin` (SHA-256 prefix `566adcd5…`).
- 248 `26 03 04` ACKs, exactly matching `(section + 1) * 241 / 4096` boundary changes.
- ATT MTU observed as 247; ACK notifications arrive on `33F2`, not `34F2`.
- This upgrades the observed transfer framing/ACK cadence to **Confirmed for this capture**, while leaving untested transfer sizes and directions unproven.

The same audit found and the validation pass fixed the C# F1 trailing-partial ACK deadlock and F4 variable-response-frame rejection. The C# protocol classes remain orphaned from the mock `BleService`; the `26 01`/`26 02` handshake is now observed in the official-app capture but is intentionally not modeled or sent by PC-side code. `tools/ble_worker.py` still has a similar trailing-ACK/MTU issue. These remain open transport/tooling gaps, not completed device support.

## Compressed corpus validation result

A read-only audit of 223 unique `.bin` artifacts (110 unique vendor files, including 101 official store dials) found **zero genuine compressed-mode watchface files**. All 110 vendor artifacts tile gaplessly to EOF under the raw RGB565 model. `7534_Blue_Dial.bin` is byte-identical across store download, ADB pull, BLE ATT reassembly, and normalized HCI extraction; the watch actually received that raw payload.

108 vendor entries carry type IDs inside the APK compressed class, but all are raw: 72 would overrun a compressed-length walk and 36 would silently return 4-byte false positives. The APK’s `z` flag is a whole-file/per-path compatibility mode obtained from the watch `26 01` response, not a reliable type-ID classifier. Therefore `WatchfaceBinaryParser.Parse(..., compressedMode: true)` must not be enabled merely because the device advertises compression; doing so breaks 27 of 110 real vendor dials. The parser has no production caller, so the issue is latent. The current synthetic compressed tests validate the source-derived framing but do not prove real compressed-device compatibility; the test asserting raw compressed-class rejection must be treated as a contract test for explicit mode, not as evidence that such files exist.

## Independent recheck performed during validation

A separate read-only parser of `logs/d0ff_dump.txt` confirmed that FFF4 is 55 bytes: one count byte `0x09` followed by nine 6-byte records. The `0x97` record is `0x0000a000` (40,960), not `0x00000a00`; the earlier “16× discrepancy” hypothesis was a parsing error and is withdrawn. This does **not** prove the records are flash partitions; only the byte layout is confirmed.

The same check confirmed the chip string starts at raw offset `0xCF` (`b'RTL8773E'`), while the analyzer’s `0xCE` slice includes a leading space and drops the final `E`. The analyzer’s chip label must not be cited as independent confirmation.
## Deferred repository/security decision

`docs/REPO_LAYOUT_DECISION_2026-09-26.md` records the decision to keep the current physical layout unchanged until active work is complete. The repository also contains a credential-looking plaintext value in tracked `opencode.json`; the value is intentionally not reproduced here. Rotation/untracking is a deferred security task and must precede any future history rewrite or repository publication.

## Upload speed findings

Independent capture timing (`docs/RE_UPLOAD_TIMING_ANALYSIS_2026-09-28.md`) measured the same 1,017,742-byte Blue Dial in 100.221 s (September capture) and 68.515 s (June capture). The app has no per-packet delay, but the zero-delay class has a 15.520 ms / 7.749 ms per-write floor, and the 248 ACK boundaries are real stalls of 148.752 ms / 131.860 ms mean. The every-10-section 20 ms pause is minor (1.7–7.3%); MTU 247 leaves no packet-size headroom. The link ran LE 2M PHY. The previously claimed “ACKs are in-band/no stall” interpretation was corrected.

The Windows `ThroughputOptimized` read-only probe was attempted with user approval; the current runtime returned `unsupported`, so no Windows connection-interval improvement is claimed. The production WinRT path was then benchmarked with depth 4 and completed in 49.21 s (21.23 KiB/s), versus the 100.221 s official-app capture baseline.

## Transfer-speed research and benchmark status

- Windows/official capture research measured the official app at 68.5–100.2 seconds for Blue Dial, with MTU 247, 241-byte chunks, LE 2M PHY, and 132–149 ms ACK-boundary stalls in direct gap analysis. The earlier “ACKs are in-band/no stall” wording was corrected in `docs/RE_WINDOWS_BLE_THROUGHPUT_RESEARCH_2026-09-28.md`.
- `PipelinedOnlineDialTransport` and the standalone WinRT adapter are now integrated for the approved benchmark; the pipeline remains bounded and flushes at ACK/finish boundaries.
- The explicitly approved depth-4 PC benchmark stopped during the control handshake after 9.514 s; ACK/data phase was never reached, so it is not a throughput result. An isolated bind matrix also received no response to `33 01` or `33 02 01 68 75 19`; read-only GATT remained reachable. A corrected Write Request/Write Command attempt then failed before any write with `BleakDeviceNotFoundError` because the watch was not discoverable. See `docs/RE_PC_BLUE_DIAL_SPEED_BENCHMARK_2026-09-28.md`.
- The opt-in WinRT `ThroughputOptimized` probe was run read-only and returned `unsupported` on this runtime; it sent no GATT write or handshake.
- A standalone WinRT online-dial transport is now implemented and built offline: control `33F1` uses WriteWithResponse, data `34F1` uses WriteWithoutResponse, notifications are queued, and a safe session/CCCD check reported `writesPerformed: 0`. Full C# suite is 115/115 after the process-runner slice; no automatic trigger is generated in the transport layer.
- `WinRtOnlineDialCoordinatorAdapter` now maps the portable session to the existing coordinator interfaces: data → `34F1` no-response, `26 03 04` → `33F2` SectionReady, `26 03 00` → `34F2` Finished. It never generates control handshake bytes. Full C# suite is 115/115; WPF upload wiring remains deferred.
- A temporary direct WinRT handshake harness then succeeded with response-bearing `33F1` writes: bind, time sync, `26 01`, and 14× `d1 0c` all completed; no `26 02`/data was sent. This confirms the production transport split before code integration.
- The approved production WinRT benchmark completed two Blue Dial transfers at 49.21 s and 49.43 s (21.15–21.23 KiB/s), 4,223 packets, 248 ACKs, depth 4, trigger/finish once, no retry; post-upload read-only reconnect succeeded. This is approximately 2.04× the 100.221 s official-app capture baseline.
- The real WPF Deploy button then completed `7495_Colorful_Kite.bin` through the production process path (779,586 bytes, 3,235 packets, 190 ACKs, 37.400 s, 21.659 KiB/s), and the post-upload read-only probe reconnected. The old DeviceScreen mock upload was disabled after its fake 65,536-byte success was observed.

## Source reports

- `docs/RE_FIRMWARE_AUDIT_2026-09-25.md`
- `docs/RE_REALSIL_PACK_2026-09-25.md`
- `docs/RE_REALSIL_SUBFILE_INSPECTOR_2026-09-25.md`
- `docs/RE_CSHARP_WATCHFACE_PARSER_2026-09-25.md`
- `docs/RE_CSHARP_COMPRESSED_WATCHFACE_2026-09-26.md`
- `docs/RE_CSHARP_ONLINE_DIAL_PROTOCOL_2026-09-26.md`
- `docs/RE_UPLOAD_TIMING_ANALYSIS_2026-09-28.md`
- `docs/RE_UPLOAD_APK_DELAY_ANALYSIS_2026-09-28.md`
- `docs/RE_WINDOWS_BLE_THROUGHPUT_RESEARCH_2026-09-28.md`
- `docs/RE_WINRT_ONLINE_DIAL_TRANSPORT_2026-09-28.md`
- `docs/RE_WINRT_COORDINATOR_ADAPTER_2026-09-28.md`
- `docs/RE_WINRT_CONNECTION_PARAMETER_PROBE_2026-09-28.md`
- `docs/RE_CSHARP_ONLINE_DIAL_RESPONSES_2026-09-26.md`
- `docs/RE_COMPRESSED_CORPUS_AUDIT_2026-09-26.md`
- `docs/RE_ONLINE_DIAL_COORDINATOR_2026-09-26.md` (committed as `ab51140`)
- `docs/RE_ONLINE_DIAL_LENGTH_CLAMP_2026-09-26.md` (committed as the communication-length clamp fix)
- `docs/RE_WINRT_READONLY_PROBE_2026-09-26.md` (committed as `d731e2e`)
- `docs/RE_PC_BLUE_DIAL_UPLOAD_2026-09-28.md` (one-shot authorized PC upload)
- `docs/RE_CSHARP_ONLINE_DIAL_FLOW_2026-09-26.md` (committed as `5aefe5e`)
- `docs/RE_LIVE_OFFICIAL_UPLOAD_2026-09-26.md` (committed as part of `ad51b83`)
- `docs/REPO_LAYOUT_DECISION_2026-09-26.md` (current layout frozen; migration deferred)
- `docs/AGENTS_REWRITE_PLAN_2026-09-26.md` (deferred AGENTS.md corrections)
- `docs/RE_REALSIL_BIT21_AUTH_SHA_2026-09-29.md` (TLV254 resolved as 1/2 variant selector; auth blob characterised)
- `docs/RE_REALSIL_CRC_SHA_CLEAN_DECOMPILE_2026-09-29.md` (header "crc16" never validated; no SDK CRC-16 and no SDK SHA-256 — both are device-side checks)
- `docs/RE_URPC_FAL_REACHABILITY_AUDIT_2026-09-29.md` (uRPC/FAL confirmed **not** reachable on this watch: phone-side stack uses GATT `0800/0813/0814`, absent on the GTS)
- `docs/RE_SOC_IDENTITY_OFFLINE_2026-09-29.md` (SoC = Realtek **RTL8763E**/BB2; 1,024-byte image header, no vector table in flash; core M4 vs M33 open, M0/M0+ excluded)
- `docs/RE_LIVE_DEVICE_VERIFICATION_2026-09-29.md` (live read-only query results: config, `26 05 00` slot, `A1`, `A2`)
- `docs/RE_WATCHFACE_PIXEL_FORMAT_CENSUS_2026-09-29.md` (**frame format is raw 2-byte/pixel, not PNG** — 975 entries / 43 types / 110 dials, 0 violations; `screenType=1` and `hasBg` 110/110; digits need 14 frames)
- `docs/RE_BATTERY_CHANNEL_INVESTIGATION_2026-09-29.md` (`A2` confirmed as the real battery percentage; `0x2A19` fake; `E5 11` not a live periodic push)
- `docs/evidence/RE_READ_ONLY_DIAL_COMMANDS_2026-09-26.md`
- `docs/evidence/RE_DIAL_GALLERY_CAPTURE_ANALYSIS_2026-09-26.md`

---

## Live Addendum (2026-11-22 — Final Corrections)

Consolidated into `docs/HARDWARE_AND_PROTOCOL.md` and `docs/WATCHFACE_FORMAT.md`:

1. **`A2` battery percentage — CONFIRMED LIVE TWICE:** `A2` returned `0x23` (**35%**) matching the user's watch display, while GATT `180F/2A19` still reported fake `100%`. Earlier ledger rows claiming "`A2` is contradicted / not a percentage" (lines 65, 134) are superseded.
2. **`26 01` / `26 05 00` `dialId` equals header `sn_no`:** The earlier `201101` value was `7495_Colorful_Kite.bin`'s own header `sn_no` (`8d 11 03 00` LE32 = `201101`), not a watch-assigned ID. `G3_Digital.bin` (`sn_no = 00000000`) returns `dialId = 0`.
3. **GATT Read `55FF/33F1` and `56FF/34F1` live-verified (zero writes, no bind):** `34F1[0..1]` is **BE u16 `0x00F4` = `244` bytes** (`maxCommunicationLength`, 241 B chunk payload). `33F1` returned the 20-byte `functionList1..7` bitmap.
4. **Type 6 (`CONFIG_MIAONUM_TYPE` seconds) — LIVE-VERIFIED TICKING WITH ANIMATION TRIGGER:** `0/117` official/downloaded dials use Type 6, and `G3_Digital.bin` (which has no animated entry) froze on screen. However, live test `exp_type6_live_sec_tick_rle.bin` (2026-11-22, `74,710 B`, `sn_no=0x00F000F7`, SHA-256 `E904F94B…`, `4.22 s` @ `23.46 KiB/s`) paired Type 6 with a 2-frame `8×8` Type 18 entry (`anim_time=100`): **user visually confirmed seconds tick live every second!** Moreover, the user's observation that the red/green Type 18 dot blinked only intermittently matched firmware `0x04A886` (`bl #0x188f4` HR-measurement gate resets `[r1, #0x702] = 0` when PPG is idle), whereas Types `17, 24, 29, 51` have no HR gate.
5. **Screen timeout (`A9`) — CONFIRMED CLAMPED:** Live user testing confirmed screen timeout stays ~22–25 s regardless of `A9` writes.
6. **`screen_type` corpus count corrected:** Across all 110 official store dials, `byte[16]` (`screen_type`) is `{0: 75, 1: 35}`; the `110/110 = 1` field is `byte[17]` (`has_bg`).
7. **APK `ConfigType.java` definitive IDs:** `19 (0x13) = CONFIG_HEARTNUM_TYPE` (Heart Rate), `25 (0x19) = CONFIG_STEPNUM_TYPE` (Steps). Weekday Type 15 (`0x0F`) is `SUN..SAT` (`0..6` Chinese, `7..13` English).
8. **Silent-Mode DFU safety boundary (`00006287`):** `6287/6387/6487` is `OTA_SERVICE_RK_SLIENT_MODE_UUID` (RealSil Silent-Mode DFU OTA). `D0FF/FFE1` is empty (0 B) → confirmed **single-bank OTA**. Both `D0FF/FFD1` and `6287/6387/6487` are strictly prohibited write surfaces.
9. **6 additional live read-only getters verified (no bind):** `AF AA` (language id `2`), `BE 01`/`BE 02` (quick switches `9a 60` / `62 40`), `DB AA` (push msg mask), `34 AA` (SpO2 `0xFF` idle), `37 AA` on `34F1→33F2` (SOS contacts `1`).
10. **Firmware watchface renderer disassembly (`0x04A740` + `0x024B8A`):**
    - **Type 16 (AM/PM) works** (`0x04AEAA`) — skipped only when watch is in 24-hour mode (`is_12h == 0`).
    - **Type 6 (Seconds)** is coded at `0x04ABD4` using static bitmap blit `0x31d9a` (not dynamic clock `0x3263e`), explaining why it froze without an animated tick layer and why it ticks live once an animated entry triggers redraws.
    - **Hardware compression (`header[19] = 2` or `3`)** is live in firmware (`0x04A78C` + `0x024B8A` 4-byte LE frame-length walker).
    - **Animation speed threshold (`0x04A7C6`):** `< 100 ms` divides ticks by 10 (`tick % 10 == 0`); `>= 100 ms` runs 1 frame/tick. Types `17, 18, 24, 29, 51` share the animation engine (`Type 18` additionally gated by HR-measurement check `0x04A886: bl #0x188f4`; `17/24/29/51` unconditional). `entry.reserved[0]` (`+17`) is actively read at `0x04BA58`.
11. **Live Hardware RLE Verification (2026-11-22 — CONFIRMED ON DEVICE):**
    - `watchfaces/experimental/exp_rle_compressed_feazos.bin` (`79,310 B` vs `331,042 B` raw, **76.0% smaller**, `header[19]=2`, `sn_no=0x00F000F2`, SHA-256 `F6C1582F…`) uploaded via `WinRtOnlineDial --benchmark --depth 4 --confirm` in **`3.25 s` data / `5.54 s` total (`23.85 KiB/s`)**, `330` packets / `19` ACKs, zero retries.
    - Post-upload read-only `WinRtOnlineDial --query --confirm` reconnected cleanly (`RH303LDV002985`, `A2=32%`, `DialNumber=Slot0=15728882=0x00F000F2`). User visually confirmed clean, glitch-free rendering on watch screen.
12. **Live `watch_probe.py --deep` Verification (2026-11-22 — CONFIRMED READ-ONLY):**
    - Verified end-to-end against `78:02:B7:E1:28:10` (`RSSI=-52 dBm`, `MTU=247`, `A2=32%`, `DFU 6287` present, `FFE1` empty single-bank, `BLE=BT3` dual MAC, `PPCP 2A04` all-zero, language `id=2`, `QuickSw 9a 60 / 62 40`, `SpO2 0xff`, `SOS 1`).
