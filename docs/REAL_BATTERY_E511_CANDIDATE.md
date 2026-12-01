# Real Battery Candidate: `e5 11 00 XX`

Date: 2026-06-09

## Summary

The standard GATT Battery Level characteristic `0x2A19` is not reliable on the QCY Watch GTS / WA22GTSA. Prior reads repeatedly returned `100%` even when the watch/app showed a lower level.

The strongest current proprietary candidate is a passive notify packet:

```text
e5 11 00 XX
```

Interpretation hypothesis:

```text
XX as unsigned decimal = real battery percent, when `1 <= XX <= 100`
```

This should be treated as a candidate until we compare it against the QCY Android app and the watch UI in a dedicated battery capture.
Observed `e5110000` values during upload/apply traffic are treated as transient sentinel values, not as real `0%` battery.

## Evidence

Session:

```text
recon/snoop_sessions/20260609_000303_baseline_connected_idle_payload/decoded_att.txt
```

Observed values:

```text
e5110051 -> 81%
e5110053 -> 83%
e5110054 -> 84%
e511004f -> 79%
e5110044 -> 68%
e5110043 -> 67%
e5110042 -> 66%
e5110040 -> 64%
```

The same sequence appears in:

```text
recon/snoop_sessions/20260608_234519_payload_validation_find_watch/decoded_att.txt
```

Official dial upload session ends with:

```text
e511005f -> 95%
e5110060 -> 96%
e511005f -> 95%
```

This aligns with the user's observation that the QCY Android app shows a real battery value once Bluetooth is on and the watch is connected.

## Why Not `26 03 00`

Older notes included:

```text
26 03 00 -> 26 03 01
```

as a possible battery query. This is weak evidence because `26 03 00` is now confirmed as the official watchface upload finish/apply command. It should not be used as a battery probe unless a fresh official-app capture proves a separate non-upload context.

## Test Tool

Added:

```powershell
venv\Scripts\python.exe tools\read_real_battery.py
```

Behavior:

- Reads GATT `0x2A19` and labels it unreliable.
- Performs only safe `33 01` bind and `a3 ...` time sync unless `--no-handshake` is used.
- Starts notify on `33f2` and `34f2`.
- Prints `e51100XX` packets as real-battery candidates.

Recommended validation:

1. Turn phone Bluetooth off so the PC can connect.
2. Run:

   ```powershell
   venv\Scripts\python.exe tools\read_real_battery.py --listen-seconds 20
   ```

3. Note the candidate percentage.
4. Reconnect the QCY Android app and compare the app battery value.
5. Repeat once while charging and once after normal discharge.

If the values match within a few percent, FaceLab should use this path for the Device panel battery readout and keep GATT `0x2A19` visible only as a diagnostic/fake indicator.

## App Integration Plan

- Decode any `e51100XX` notify in the BLE service.
- Store the latest candidate as `RealBatteryLevel`.
- Show both values in the Device/Deploy panel:
  - `Real battery: NN%` from `e51100XX`
  - `GATT battery: 100% (unreliable)` from `0x2A19`
- Add confidence text until validated against the app/watch UI.
- Never send upload finish, OTA start, factory reset, FAL, shell, or raw file commands for battery reads.
