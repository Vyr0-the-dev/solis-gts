# Firmware / uRPC / FAL Communication Research

Date: 2026-06-08

Scope: QCY Watch GTS / WA22GTSA, firmware `RH303LDV002985`, Realtek RTL8773E, UTE/Yucheng BLE stack.

Latest live test report: `docs/CONNECTION_RESEARCH_TEST_RESULTS_2026-06-08.md`.

## Short conclusion

The watchface and control path we can actually use is the UTE/Yucheng BLE path, especially `56ff/34f1/34f2` for dial upload and selected read-only queries. The uRPC/FAL/file/shell stack exists in the APK Python SDK assets, but current firmware and live-probe evidence does not show it as an externally reachable BLE interface on this watch.

For "BLE harici" research, the best first targets are:

1. Phone-side collection: ADB app files, official-app cache, btsnoop, logcat.
2. QCY cloud/API firmware and dial catalog downloads.
3. Read-only GATT descriptor dumps on `d0ff`.
4. Passive official-app BLE capture to learn undocumented UTE commands.
5. Physical UART/SWD/SPI only on a sacrificial watch.

## Evidence summary

### Firmware-side evidence

- The firmware extract strongly points to LittleFS/FTL storage and Realtek BBPRO debug infrastructure.
- Existing firmware map places a LittleFS/compressed file-system region around `0x162E00-0x1AA000`.
- Firmware strings include LittleFS/FTL/debug-console style clues such as `littlefs`, `FTL`, `ftl_init_flow`, and `root@BBPRO:/#`.
- A raw firmware string search did not find strong direct evidence for APK-style uRPC/FAL names such as `_link_up`, `_dev_info`, `fal_partition_*`, `fs_read`, `fs_write`, or `shell_exec`.

Interpretation: the watch does have local storage and likely local debug/maintenance infrastructure, but the extracted firmware does not currently prove that APK uRPC/FAL services are exported over BLE.

### APK-side evidence

- APK/JADX confirms the real GTS path is UTE/Yucheng, not EastApex/QCTeam.
- UTE service/channels:
  - General UTE: `55ff`, write `33f1`, notify `33f2`
  - Dial/OTA: `56ff`, write `34f1`, notify `34f2`
- Official upload flow is clear enough for FaceLab/Kadran Studio:
  - Query dial config: `26 01`
  - Start dial upload: `26 02`
  - Send chunks: `27 [seq_hi] [seq_lo] [payload]`
  - Finish/apply: `26 03 00`
- Official upload capture
  `recon/snoop_sessions/20260609_002616_official_dial_upload_small`
  confirmed the flow with `Blue Dial.bin`:
  - `4,223` contiguous chunks, sequence `0..4222`
  - `241` payload bytes per full chunk; final chunk carried `240`
  - reconstructed BLE payload exactly matched the downloaded app file
  - no uRPC/FAL side-channel handles were used
- APK code parses useful capability data from `26 01`: current dial number, resolution, screen type, max data size, compatible level, and supported face count.
- APK Python assets include powerful uRPC-style FAL/file/shell services, but these appear to be SDK-side tooling assets rather than confirmed watch BLE services for this model.

### Probe history

Existing tools and logs already tried MCF/uRPC-style traffic on `33f1`, `34f1`, `6101`, and encrypted-looking channels. The recurring result is timeout, silence, or non-useful responses for `_link_up`, FAL partition operations, and file read attempts.

Interpretation: uRPC/FAL-over-BLE should be treated as a dead or internal-only path unless a new official-app capture shows the missing handshake or routing layer.

## Communication path matrix

| Rank | Path | Confidence | Risk | What it can give us | Next safe step |
|---:|---|---|---|---|---|
| 1 | ADB phone extraction | High | Low | Downloaded dials, app cache, official app files, btsnoop/logcat artifacts | Automate collection from `/sdcard/Android/data/com.qcymall.googleearphonesetup/files/` and archive each pull |
| 2 | QCY cloud/API | High | Low | Firmware packages, dial catalog metadata, possibly older/newer assets | Re-query API variants and store responses/hashes |
| 3 | Read-only `d0ff` descriptors | High | Low | MAC/info/partition descriptors, device metadata | Build a read-only probe for `ffd2`, `fff1`, `ffe0`, `fff3`, `fff4`; never write `ffd1` |
| 4 | UTE/Yucheng BLE queries | Medium-high | Medium | Watchface capability info, firmware-ish info, control-plane ACK behavior | Add a strict read-only capability preflight using `33 01`, time sync, `26 01`, `44 0F`, maybe `AF AA`/`BE 01` |
| 5 | Passive btsnoop/HCI capture | High as method | Low | Official app command sequences for battery, pairing, upload, music, settings | Capture one official app action at a time and diff against our tools |
| 6 | Classic BT / AVRCP / SPP check | Medium | Low-medium | Music/call/contact behavior, possible non-GATT profile clues | Passively capture music/call flows; only then check whether SPP is actually exposed |
| 7 | `fd03/fd04` encrypted channel | Medium-low | Medium | Possibly auth/pairing or encrypted app channel | Capture official app traffic first; do not brute force |
| 8 | Goodix/FN-Link/DFU services | Low for tooling | High | Firmware update surface only | Passive capture only unless we have a recovery plan |
| 9 | Physical UART debug console | Medium | High | Boot logs, BBPRO shell/debug commands, possible local filesystem view | Sacrificial watch only; RX/GND first, no TX input until boot log is understood |
| 10 | SWD/JTAG/SPI flash | Medium | Very high | Full flash extraction, recovery, firmware patching | Sacrificial watch only; PCB photos and passive probing first |
| 11 | Watchface OOB visual side channel | Experimental | Medium-high | Possible leak primitive via malformed watchface assets | Keep as lab-only, tiny reversible tests only |

## uRPC/FAL safety classification

If a working uRPC link is ever discovered, start with read-only calls only:

- `_ping`
- `_dev_info`
- `_link_up`
- `fal_partition_find`
- Tiny bounded `fal_partition_read`
- `fal_crc32_calculate`
- File-service read-only probes such as access/stat/hash/read-by-offset if the service is confirmed.

Never run these during exploratory testing:

- `fal_partition_erase`
- `fal_partition_write`
- `fal_partition_write_file`
- file write/mkdir/remove/rename operations
- shell execution
- reboot/factory-reset/shutdown commands

## FaceLab / Kadran Studio additions

### Add now

1. Capability preflight panel
   - Query and display watch resolution, max dial size, current dial slot/index, compatible level, supported face count.
   - Source: UTE `26 01` parsing from the official app.

2. Read-only device snapshot
   - Dump safe descriptors and read-only BLE query results to a timestamped report.
   - Include `d0ff` descriptor values and UTE capability responses.

3. Upload recorder / trace viewer
   - Record our own `34f1/34f2` upload packets and ACK timing.
   - Make it easy to compare with official-app btsnoop captures.

4. Firmware-aware watchface validator
   - Validate payload size, CRC, entry table, type IDs, picture offsets, separator, and animation budget before upload.
   - Warn when size approaches known safe limits.

### Add as lab tools

1. Passive btsnoop import and diff
   - Parse official app captures and label `26`, `27`, ACK, descriptor, and unknown command families.

2. Read-only GATT descriptor explorer
   - Strict allowlist only.
   - Store before/after snapshots around uploads.

3. Hidden entry-type test lab
   - Generate controlled watchfaces for firmware-dispatched but undocumented entry types such as `0x0030-0x0035` and `0x00E0-0x00E3`.

4. uRPC negative-control tester
   - Only send `_ping`/`_dev_info`/`_link_up`.
   - Stop immediately unless link-up succeeds.
   - Keep it separate from normal FaceLab features so it cannot be run accidentally.

### Keep research-only

1. Physical UART/SWD/SPI extraction.
2. Firmware patching, including animation timer patches.
3. FAL writes/erases.
4. Any exploit-style OOB watchface leak attempts.

## Suggested next experiments

1. Official-app btsnoop: upload one small known dial and parse `34f1/34f2` traffic.
2. Official-app btsnoop: open battery/settings/weather/music screens one at a time and identify command families.
3. PC read-only snapshot: collect `d0ff` descriptors plus UTE read-only query responses before and after a FaceLab upload.
4. APK/JADX deep dive: port `OnlineDialUtil` capability parsing into the WPF app.
5. Offline firmware/Ghidra: xref LittleFS/FTL/debug-console strings and build a map of local storage functions.
6. Only after the above: consider a sacrificial-unit UART boot-log capture.

## Current decision

Do not invest product work into BLE uRPC/FAL until a working link-up is observed. Invest product work into UTE/Yucheng capability parsing, safer uploads, official-app capture analysis, descriptor snapshots, and firmware-aware validation. Those are directly useful for FaceLab and also improve the next reverse-engineering loop.
