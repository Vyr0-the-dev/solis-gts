# Live Device Verification — 2026-09-29

Read-only queries against `78:02:B7:E1:28:10` via the production `WinRtOnlineDial --query --confirm` path. No `26 02`, no `0x27`, no finish command.

## Results

| Query | Send (33F1, WriteWithResponse) | Response (33F2) | Decoded |
|---|---|---|---|
| config | `26 01` | 20 bytes | dialNumber=201101, 240×280, screenType=1, maxDialDataSize=1 MiB, compatibilityLevel=2, watchFaceCount=1 |
| dial slot 0 | `26 05 00` | 7 bytes | slot=0, dialId=201101, isEmpty=false |
| firmware | `A1` | 17 bytes | `RH303LDV002985` |
| battery (A2) | `A2` | 2 bytes | rawValue=12, percent=**null**, isReliable=false |

## Confirmed findings

1. **Dial ID → name mapping is phone-side (corrected 2026-11-22).** The watch echoes the 4-byte `sn_no` (`u32 LE`) from bytes `[0..3]` of the uploaded `.bin` header directly as `dialNumber` in `26 01` / `26 05 00`: `7495_Colorful_Kite.bin` carried `sn_no = 8d 11 03 00` (`201101`), while `G3_Digital.bin` (`sn_no = 00000000`) returned `0`. Assigning unique `sn_no` IDs to custom dials lets companion apps identify the installed watchface. The dial name itself is never transmitted to the watch.

2. **`26 05 <slot>` is a read-only query**, not a setter. APK proof: `WriteCommandToBLE.queryWhichWatchFaceInfo(int)` at line 1232-1233 writes `{38, 5, slot}`; `BluetoothLeService.utedayvoid` at line 5220-5221 handles the response by calling `OnlineDialUtil.getWatchFaceName`. The setter is `26 06 <slot>` (`setSerialNumber`, line 3005) — never sent.

3. **The `A2` battery channel is definitively not a percentage.** Live `A2` → rawValue=12. Earlier capture showed `A2 2B` = 43. The same sessions showed `e5 11 00 XX` = 81→64% and `0x2A19` = 100. Three channels, three different values. None is a reliable percentage. The `A2` payload is marked `percent: null, isReliable: false` in code.

4. **The watch currently holds exactly 1 dial** (`watchFaceCount=1`), slot 0 is non-empty, and its ID matches the config `dialNumber` (201101) — the active dial and the only dial are the same custom-uploaded dial.

## Battery conclusion

| Channel | Live/captured value | Verdict |
|---|---|---|
| `0x2A19` (GATT standard) | 100 | fake/non-authoritative |
| `A2` (APK `sendToReadBLEBattery`) | 12 / 43 | not a percentage; unknown semantics (voltage/state/counter?) |
| `E5 11 00 XX` (passive notify) | 81→64 | candidate percentage, not yet confirmed by controlled test |

The `e5 11` path is the only plausible percentage candidate. A controlled live test (charge/discharge correlation) is the next open item.

## Code impact

- `WinRtDialQueryPlan` now includes `dial-slot-0` (`26 05 00`).
- `WinRtDialQueryDecoder.DecodeDialSlot` reads the BE32 dial ID and treats `FFFFFFFF` as empty.
- Battery `A2` never claims a percentage.
- 128/128 C# tests pass; WinRT build 0 errors.
