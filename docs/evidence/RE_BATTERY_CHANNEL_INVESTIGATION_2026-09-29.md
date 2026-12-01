# Battery Channel Investigation — 2026-09-29

## Three channels, three different values (same session window)

| Channel | Request | Live value | APK interpretation | Verdict |
|---|---|---|---|---|
| GATT `180F/2A19` | standard read | **100** | — | fake / non-authoritative |
| `A2` | write `A2` on 33F1 | **12** → later **14** | `DataProcessing.getBleBattery` = `Math.min(bArr[1], 100)` → **percentage** | **CONFIRMED — user verified watch UI shows 14%** |
| `E5 11 00 XX` | none (passive) | **0 occurrences in 300 s** | — | not observed live |

## Key source finding

`BluetoothLeService.java:1767-1774` handles the `A2` response:
```java
int bleBattery = this.utedaytry.getBleBattery(bArr);
LogUtils.i("read battery=" + bleBattery);
SPUtil...setBleBatteryValue(bleBattery);
intent.putExtra(GlobalVariable.INTENT_BLE_BATTERY_EXTRA, bleBattery);
```

`DataProcessing.java:556-558`:
```java
public int getBleBattery(byte[] bArr) {
    return Math.min(bArr[1] & 0xFF, 100);
}
```

So the APK **does** treat `A2` byte[1] as a battery percentage (clamped to 100). This corrects the earlier assumption that `A2` might be voltage/state/temperature.

## Live measurement

- First read-only query (2026-09-29): `A2` → **12**
- 300-second observation, start: `A2` → **14**
- `E5 11 00 XX` frames: **0** during the whole 300 s window
- `0x2A19`: 100 throughout

The watch reports **12–14 %** real battery while GATT `2A19` lies with 100.

## E5 11 status change

The historical capture contained 41 `E5 11 00 XX` frames (81→64 %). The 300 s live observation saw **zero**. This candidate is **not a periodic push** — it appears only under specific conditions (likely during a phone-initiated sync, or only in the original app session). It cannot be used as a live battery source without a trigger.

## Corrected conclusions

1. **`A2` is the real battery percentage** — confirmed by both APK source (`Math.min(bArr[1], 100)`) and the user's live observation (watch UI showed **14%**, `A2` returned **14**). This is now a **confirmed** channel.
2. **`0x2A19` = 100 is fake.** Confirmed again — the watch is at 14% while `2A19` reports 100.
3. **`E5 11 00 XX` is not a live periodic push** — the 300 s observation produced zero frames. It appears only in specific sessions (likely official app sync). It is **not** usable as a live battery source.

## Screen timeout finding

`A9` device-parameter writes (byte[5] = offScreenTime) were accepted (`a9` ack) but the effective timeout clamped to ~25 s regardless of value (60 or 240). The watch screen turns off quickly either way. A `--keep-alive-seconds` option (periodic benign `A1` firmware read) was implemented as the non-invasive alternative. The screen timeout value should be restored to its original `5` after testing (the restore write failed while the watch was asleep; retry while it is awake).
