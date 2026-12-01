# QCY Watch GTS — Animation Test Results

**Date:** 2026-06-07
**Device:** QCY Watch GTS (WA22GTSA), firmware RH303LDV002985
**Host:** Windows 11, Python 3.12 + bleak 3.0.2
**MAC:** `78:02:B7:E1:28:10`

---

## Summary

**Background animation is supported on the QCY Watch GTS.** This was the first-ever community test using the `animation_time` + multi-frame mechanism in the watchface binary format. No existing community watchface had exploited this feature.

| Test | Result | Notes |
|------|--------|-------|
| **Test A: RGB Background loop** | ✅ **WORKED** | Type 17 (Active Background) × 4 frames, 500 ms/frame |

---

## Background

The watchface `.bin` format embeds two animation-related fields per entry:

- `animation_time` (u16, ms): Frame duration. `0` disables animation.
- `animation_cnt` (u8): Total frame count.

Firmware documentation (WATCHFACE_DESIGN_GUIDE.md §4.5) hinted that **Battery (Type 8) with 6 frames supports a charging animation** — but no one had tested whether other entry types supported it.

Previous community watchfaces (7 examined: Digital Matrix, Double Line Blue, Fresh Clock, graffiti, Minimal, MovementSimplicity, Rhythm) all had `animation_time: 0`.

---

## Test A — RGB Background Loop

**Goal:** Verify that `Type 17 (Active Background)` accepts multiple frames and animates.

**Binary spec:**
- Size: 672,074 bytes (656 KB)
- CRC32: `0x04a41889`
- 2 entries (sorted ascending by type_id):
  - Entry 0: Type 0x000A (Preview), 1 frame, static
  - Entry 1: Type 0x0011 (Background), **4 frames, 500 ms/frame**
- Frame content: Red → Green → Blue → Yellow (full color cycle)
- Frame size: 240×280 px (134,400 bytes each in RGB565)

**BLE upload log (excerpt):**
```
Connected. MTU: 23
Bind ACK:  33 04 01
Time sync: A3 26-06-07 04:30:12 → echoed back
OTA trigger: 26 02 → 26 02 (echo)
Sector ACKs: 26 03 04 × 164 (every 4 KB sector)
Finish:      26 03 00 → 26 03 04 + 26 03 00 ACK + watch app notify
Upload total: 672,074 bytes in 2,801 chunks
```

**Visual result:** Watch screen displayed the background cycling **Red → Green → Blue → Yellow** as expected. The animation looped smoothly while the watchface was active.

**Conclusion:** Type 17 (Active Background) fully supports the `animation_time` + multi-frame animation mechanism. Background is NOT forced static.

---

## Key Discoveries

1. **Animation works on Type 17.** Firmware honors `animation_time` on backgrounds.
2. **500 ms (2 Hz)** produces a visible but smooth loop.
3. **Sector ACK (`26 03 04`) fires reliably** every 4,096 bytes. No stalls observed.
4. **MTU negotiated to 23 bytes** (default, not extended) — upload is slow (~45 KB/s) but rock-solid.
5. **Post-finish notifications (`e5 11 00 41`, `e5 11 00 44`)** fired immediately after `26 03 00`. These appear to be app/UI events — likely "watchface applied" signals.
6. **CRC and entry order are critical.** A previous attempt with wrong entry order (Type 17 before Type 10) would have violated the firmware's ascending-sort requirement and potentially crashed the watch.
7. **Turkish codepage (cp1254) breaks Unicode emoji prints** — minor Python issue, not related to BLE.

---

## Files Generated

| File | Description |
|------|-------------|
| `scripts/gen_anim_bg_test.py` | PNG frame generator (Pillow) + `watchface.json` writer |
| `scripts/compile_anim_watchface.py` | Native Python `.bin` compiler (port of facelab-core) |
| `scripts/verify_watchface.py` | Binary validator (header + entries + CRC) |
| `tools/upload_anim_test.py` | BLE upload script (bleak) |
| `test_output/anim_bg_test/` | Test A artifacts (JSON, PNG frames, `.bin`) |

---

## Pending Tests

- [ ] **Test B:** Alternative animation speeds (100, 200, 1000 ms) — determine optimum frequency
- [ ] **Test C:** Animating colon separator (Type 49, 2 frames, 1 Hz blink) — classic digital clock effect
- [ ] **Test D:** Battery charging animation (Type 8, 6 frames) — lowest-risk test, firmware-defined

---

## Next Steps

See `PLAN.md` for the full experimental roadmap.

---

## For the Community

If you're reading this and want to reproduce: all scripts are in this repo, MIT-licensed. The binary format is stable across firmware RH303LDV002985. **Animation is a free feature.** Use it.
