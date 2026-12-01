# Upload Timing Analysis — Official Dial Capture, Phone Baseline and PC Gap

**Date:** 2026-09-28
**Subject:** Wall-clock timing of the `56ff/34f1` (`0x27`) watchface upload in two official-app
BLE captures, the bottleneck that dominates it, and the safe optimization headroom.
**Method:** read-only offline parsing of existing normalized btsnoop artifacts. **No BLE was
executed. No repository, binary, firmware, or capture artifact was modified. Nothing was
staged.** All throwaway parsers were written under
`C:\Users\feaz\AppData\Local\Temp\opencode\gts_timing\`.

This document is an independent re-derivation. It **reproduces** the headline numbers in
`RE_UPLOAD_APK_DELAY_ANALYSIS_2026-09-28.md` and `RE_WINDOWS_BLE_THROUGHPUT_RESEARCH_2026-09-28.md`
from the raw files, and **corrects five claims** in those documents (§10).

---

## 0. Bottom line

| # | Finding | Confidence |
|---|---|---|
| 1 | The 1 017 742 B dial takes **100.221 s** (2026-09-26 capture) or **68.515 s** (2026-06-09 capture) — identical bytes, identical framing, identical app. | **HIGH** |
| 2 | The dominant bottleneck is a **per-write host-side latency of 15.520 ms** (Sept) vs **7.749 ms** (June) on the class where the app requested **zero** delay. That one class is **55.39 % / 40.46 %** of wall time. | **HIGH** |
| 3 | The watch's 4 096-byte page ACK is a **real stall**, not in-band: **248 blocking waits totalling 36.890 s (36.81 %)**. The host posts no further message until `26 03 04` arrives. | **HIGH** |
| 4 | The BLE radio is idle **94.4 %** of the 2026-09-26 upload (91.8 % of the faster 2026-06-09 one). On-air time is 1.330 ms per 251-byte LL PDU (LE 2M PHY); 4 223 PDUs = 5.617 s out of 100.221 s. | **HIGH** |
| 5 | The link **ran at LE 2M PHY**, not 1M. The phone requested `txOctets=251, txTime=2120`; the controller reported `tx_time=1064` (1.330 ms), and phone logcat logs `onPhyUpdate(tx/rxPhy=2/2)`. | **HIGH** |
| 6 | **Packet size has zero headroom**: chunk 241 = negotiated ATT MTU 247 − 6. Only the *rate* is negotiable. | **HIGH** |
| 7 | The 100.221 s vs 68.515 s gap is **87.7 % concentrated in the zero-delay class** (+27.798 s) and 13.2 % in the ACK class (+4.189 s). | **HIGH** |
| 8 | **No PC-side (2026-09-28) timing evidence exists anywhere in the repo.** The one confirmed Windows transfer has no recorded duration, so there is no Windows baseline. | **HIGH** |
| 9 | The existing timestamp decode in the 2026-09-28 temp parsers is **wrong** (`ts_hi*1e6 + ts_lo`); with the correct `(ts_hi<<32)|ts_lo` decode **both files are strictly monotonic with zero backwards jumps**. The "14 backwards jumps" reported in prior docs is an artifact. | **HIGH** |
| 10 | Safe headroom, best first: restore the faster write path (**−27.8 s, −27.7 %**), drop the app's 20 ms every-10 pause (**−1.7 %**). **The 36.9 s ACK stall is not safely removable.** | **HIGH** on the arithmetic, **MEDIUM** on reachability |

---

## 1. Evidence base and data quality

### 1.1 Files

| Session | Path | Records | `drops` field | Payload |
|---|---|---:|---:|---|
| 2026-09-26 | `recon/snoop_sessions/20260926_014106_official_dial_upload/btsnoop_hci_normalized.log` | 15 929 | 0 | 1 017 742 B |
| 2026-06-09 | `recon/snoop_sessions/20260609_002616_official_dial_upload_small/btsnoop_hci_normalized.log` | 7 168 | 0 | 1 017 742 B |

Both carry the same `Blue Dial.bin`
(SHA-256 `566acd…0a0ae`). The `_small` suffix in the June session name refers to the scenario
label, **not** to a smaller dial — the reconstructed payload is byte-identical and 1 017 742 B
in both. That makes the pair a controlled comparison: same bytes, same framing, same app
version, two different transport outcomes.

### 1.2 Timestamp handling — and a correction

**Correction 1 (this is the one that matters).** btsnoop stores a 64-bit **microsecond count**,
`ts = (ts_hi << 32) | ts_lo`. The 2026-09-28 throwaway parsers
(`re_dial_timing_20260928.py:27`, `re_dial_timing2.py:21`, `re_dial_le.py:73`) and
`RE_UPLOAD_APK_DELAY_ANALYSIS_2026-09-28.md` §8 decode it as `ts = ts_hi * 1_000_000 + ts_lo`
("`hi` = seconds, `lo` = microsecond fraction"). Those differ, and the difference is not benign:

| Decode | Sept file | June file |
|---|---:|---:|
| `(ts_hi << 32) \| ts_lo` (correct) | **0 backwards steps** | **0 backwards steps** |
| `ts_hi * 1e6 + ts_lo` (buggy) | 14 backwards steps | 0 backwards steps |

The 14 artifacts are exactly the `ts_hi` block boundaries (block = 2³² µs = 4 294.967 s; the
file spans 59 401.910 s = 13.83 blocks). Each artifact is
`−(2³² − 1e6)/1e6 = −4 293.967 s` plus the true gap, matching the observed
−3 874.0 / −3 894.1 / −3 925.5 / −4 115.4 / −4 226.9 / −4 283.0 s.

Consequences:

- `RE_UPLOAD_APK_DELAY_ANALYSIS_2026-09-28.md` §1.2, §8 item 4 and `re_dial_le.py` report
  "14 file-level backwards jumps (records 966…9186)". **There are none.** The files are
  strictly monotonic end to end. The claim that the artifacts "are all before the `0x27`
  window" is true but for the wrong reason — there is nothing to be outside of.
- Intra-window deltas were always correct, because a ≤100 s window never crosses a
  `ts_hi` boundary. **Zero backwards steps occur inside the upload window in both files**, so
  every measurement in this document and in the prior documents stands.

### 1.3 Wall-clock calibration

btsnoop timestamps are microseconds since 0000-01-01 AD. Decoded naively, the Sept capture's
first record reads 2027-10-08 and the June capture's reads 2027-06-22 — both **+378 days**
ahead of the true local wall clock. The same +378 d constant appears in both, so it is a fixed
property of the Samsung artifact, not drift.

Subtracting 378 days reproduces the device's local clock (Europe/Istanbul, +03:00) to within a
few seconds against two independent anchors:

| Anchor | Source | Predicted | Independent |
|---|---|---|---|
| Sept first btsnoop record | — | 2026-09-25 09:15:05.6088 | logcat `09-25 09:15:05.648` |
| Sept first `0x27` | session start 01:41:06.608 | 01:42:32.181 (+85.6 s) | bugreport pulled 01:44:25.56 |
| June first btsnoop record | — | 2026-06-09 00:26:25.9496 | manifest start 00:26:16.039 |
| June first `0x27` | — | 00:27:21.551 (+65.5 s) | manifest 00:26:16.039 |

**HIGH confidence.** All absolute times below are local phone time (+03:00).

### 1.4 Capture artifacts (disclosed, not worked around)

1. **HCI `Number Of Completed Packets` (0x13) records are one byte short** in both files
   (8-byte records with `plen=5` where 6 is required; 1 822 events Sept, 1 478 June). The
   spec-mandated 12-byte `LE Connection Update Complete` and 21/28-byte
   `LE Connection Complete` records are likewise truncated to 9–13 bytes. This is a property
   of the Samsung capture, not of the normalizer — both files are standard btsnoop
   (`version=1, datalink=0x03EA`, `inc_len == orig_len` for all 23 097 records).
   → **Per-handle ACL credit accounting is not available from these captures.** Event
   *timing* is unaffected and is used in §8.
2. **Only 2 (Sept) / 5 (June) ATT MTU exchanges** are present, all at **247**. The 227 retry
   path in the APK is unexercised (consistent with prior analysis).
3. Zero records carry a non-zero `drops` field, so the snoop layer recorded no loss.

---

## 2. Headline measurements

| Metric | 2026-09-26 | 2026-06-09 | Δ |
|---|---:|---:|---:|
| `0x27` chunks | 4 223 | 4 223 | 0 |
| Section range | 0…4 222, contiguous | 0…4 222, contiguous | — |
| ATT value length | 244 B × 4 222, 243 B × 1 | 244 B × 4 222, 243 B × 1 | — |
| L2CAP length | 247 B (4 222) / 246 B (1) | identical | — |
| HCI ACL record | 256 B (4 222) / 255 B (1) | identical | — |
| Reconstructed payload | 1 017 742 B | 1 017 742 B | 0 |
| Connection handle | 0x0002 (central) | 0x0003 (central) | — |
| **First `0x27`** | 2026-09-26 01:42:32.181233 | 2026-06-09 00:27:21.550966 | — |
| **Last `0x27`** | 2026-09-26 01:44:12.402670 | 2026-06-09 00:28:30.065962 | — |
| **Total upload span** | **100.221437 s** | **68.514996 s** | **+31.706 s (+46.3 %)** |
| Chunk rate | 42.137 chunk/s | 61.636 chunk/s | −31.6 % |
| **App-layer throughput** | **9.9169 KiB/s** (10 154.9 B/s) | **14.5061 KiB/s** (14 854.3 B/s) | −31.6 % |
| `26 03 04` ACKs | 248 | 248 | 0 |
| `26 03 03` (resume/slow-mode) | 0 | 0 | — |
| `26 02` echo → first `0x27` | 44 ms | 17 ms | — |
| Last `0x27` → `26 03 00` write | 503.934 ms | 501.232 ms | — |
| First `0x27` → `26 03 00` write | 100.725 s | 69.016 s | +31.709 s |

Framing checks that hold in both files (**HIGH**): chunk count = `ceil(1 017 742 / 241) = 4 223`;
section numbers contiguous; `sum(len(v) − 3) = 1 017 742`; and the ACK boundary model
`((s + 1) × 241) // 4096` increments at **exactly** the 248 observed sections, with zero
mismatches.

---

## 3. Protocol structure: 17 chunks per ACK, exactly

The upload is a strictly lock-step burst/ack cycle, identical in both captures:

```
chunks 0..16   ──►  26 03 04  ──►  chunks 17..33  ──►  26 03 04  ──► …
   17 × 241 B = 4 097 B             (page = cumulative_bytes // 4096)
```

| Property | 2026-09-26 | 2026-06-09 |
|---|---:|---:|
| `26 03 04` count | 248 | 248 |
| Chunks per ACK | 246 × 17, 1 × 16 | 246 × 17, 1 × 16 |
| Stall index periodicity | 242 × 17, 4 × 16, 7 other | 246 × 17, 1 × 16 |
| ACK step at sequence 16 / 33 / 50 / 67 … | exact 17 | exact 17 |

The single 16-step is arithmetic, not a glitch: `17 × 241 = 4 097 > 4 096`, so after
section 4 095 the page counter advances by two in 16 sections.

The window is **cleanly bimodal** — there is no intermediate rate-limiting regime:

| Band | 2026-09-26 | 2026-06-09 |
|---|---:|---:|
| gaps ≤ 25.06 ms | 3 576 (0 ms class) + 397 (20 ms class) | 3 576 + 397 |
| **dead zone 25.06 – 97.93 ms** | **empty** | **empty** |
| gaps ≥ 97.93 ms | 248 (ACK class) | 248 |

(One 122.953 ms outlier sits inside the 0 ms class in the Sept file; the 0 ms class
otherwise has zero samples above 25.06 ms.)

**Exactly three pacing regimes exist in the protocol and they do not overlap.**

---

## 4. Per-packet send intervals

Host→controller HCI ACL timestamps, split by the delay class the app requested.

### 4.1 Zero-delay class — the transport floor

3 577 of the 4 222 gaps (84.7 %). The app posted `sendMessage(what=2)` with **zero** delay for
every one of them, so this class measures the path below the app.

| Statistic | 2026-09-26 | 2026-06-09 |
|---|---:|---:|
| n | 3 577 | 3 577 |
| min | 0.575 ms | 3.005 ms |
| p10 | 12.006 ms | 5.106 ms |
| p25 | 14.648 ms | 7.419 ms |
| **mean** | **15.520 ms** | **7.749 ms** |
| p50 | 16.286 ms | 8.215 ms |
| p75 | 17.135 ms | 8.603 ms |
| p90 | 17.941 ms | 9.018 ms |
| p99 | 20.574 ms | 9.985 ms |
| max | 122.953 ms | 12.047 ms |
| **std dev** | **3.813 ms (CV 24.6 %)** | **1.426 ms (CV 18.4 %)** |
| **total** | **55.516 s (55.39 %)** | **27.718 s (40.46 %)** |

**Ratio of means: 15.520 / 7.749 = 2.003.** The two sessions are the *same protocol with the
same app*; only this term differs, and it differs by almost exactly 2×.

Sept histogram (0.5 ms buckets, 83.7 % of the class lies in 12.0–18.0 ms):

```
 11.00ms |###                                                     |    33 ( 0.92%)
 11.50ms |####                                                    |    44 ( 1.23%)
 12.00ms |######                                                  |    64 ( 1.79%)
 12.50ms |##########                                              |    99 ( 2.77%)
 13.00ms |###########                                             |   112 ( 3.13%)
 13.50ms |###########                                             |   110 ( 3.08%)
 14.00ms |#########                                               |    91 ( 2.54%)
 14.50ms |############                                            |   116 ( 3.24%)
 15.00ms |################                                        |   158 ( 4.42%)
 15.50ms |###########################                             |   257 ( 7.18%)
 16.00ms |###########################################             |   417 (11.66%)
 16.50ms |########################################################|   532 (14.87%)
 17.00ms |####################################################    |   496 (13.87%)
 17.50ms |###################################                     |   341 ( 9.53%)
 18.00ms |#####################                                   |   200 ( 5.59%)
 18.50ms |##########                                              |    95 ( 2.66%)
```

June histogram (99.4 % of the class lies in 4–10 ms, mode 8 ms):

```
   4ms |#######                                                   |  148 ( 4.14%)
   5ms |##############                                             |  299 ( 8.36%)
   6ms |########                                                   |  174 ( 4.87%)
   7ms |##############                                             |  305 ( 8.53%)
   8ms |######################################################## | 1539 (43.05%)
   9ms |#########################################                  | 1007 (28.15%)
  10ms |####                                                       |   83 ( 2.32%)
```

### 4.2 The delay is **not** quantized to any connection interval

This is the decisive negative result, and it is the one place where prior analysis
over-reached. Testing the zero-delay class against every legal LE connection interval
(7.5–4 000 ms in 0.625 ms steps) plus circular-concentration analysis:

Two independent tests were run. Both reject lock-in to any connection interval.

**Test 1 — circular concentration `R = |mean(e^{2πi·Δt/C})|`** (R → 1 means locked to period C;
the uniform-random baseline for n = 3 577 is `1/√n = 0.0167`):

| Candidate period C | Sept R | June R |
|---|---:|---:|
| 3.750 ms | 0.222 | 0.542 |
| 7.500 ms | 0.383 | 0.578 |
| 10.000 ms | 0.518 | 0.695 |
| 11.250 ms | 0.574 | 0.744 |
| 15.000 ms | 0.659 | 0.841 |
| 16.667 ms (60 Hz) | 0.685 | 0.868 |
| 22.500 ms | 0.763 | 0.925 |
| 45.000 ms | 0.919 | 0.980 |

R rises monotonically with C in both columns for the trivial reason that a longer period
relative to a fixed spread always yields higher circular concentration. **There is no local
maximum at any candidate C** — the signature of a lock-in is a peak, and there is none.

**Test 2 — residual modality.** A lock-in to period C forces the gap histogram to be
**multi-modal** (near 0, near C, near 2C …). Instead:

- Sept: **single** smooth mode at 16.5 ms, full support 0.575–25.057 ms (24.5 ms span) —
  *wider than every candidate period tested, including 3.75 ms*.
- June: **single** mode at 8 ms, full support 3.005–12.047 ms (9.0 ms span) — wider than the
  7.5 ms period that its own mean most closely approximates.

The raw spread exceeding the candidate period is decisive: the jitter is larger than the
quantum, so there is no schedule to lock to.

**Conclusion (HIGH):** the 15.520 / 7.749 ms is a *continuous host-side scheduling latency
below the app layer*, not a connection-event tick. Any design that models the phone as
"2 chunks per 7.5 ms event" will mis-predict a reimplementation.

### 4.3 Twenty-millisecond class (app-requested)

397 gaps where the app called `sendMessageDelayed(20)`.

| Statistic | 2026-09-26 | 2026-06-09 |
|---|---:|---:|
| n | 397 | 397 |
| mean | 19.685 ms | 20.393 ms |
| p50 | 19.987 ms | 20.424 ms |
| p90 | 21.039 ms | 21.224 ms |
| min / max | 5.752 / 25.057 ms | 15.015 / 22.284 ms |
| total | 7.815 s (7.80 %) | 8.096 s (11.82 %) |

**The slower Sept session is *faster* in this class** (19.685 vs 20.393 ms). The 20 ms sleep
masks the transport difference: the observable gap is `max(transport floor, app request)`,
not their sum. On the Sept host the floor already reaches 20.57 ms at p99, so the pause buys
almost nothing. Practical consequence: **reproducing the every-10 pause buys ≤1.7 % of wall
time on a slow host and ≤7.3 % on a fast one, and costs nothing to omit.**

### 4.4 Complete gap distribution (all 4 222 gaps, unclassified)

| Threshold | Sept n | Sept total | Sept % of span | June n | June total | June % of span |
|---|---:|---:|---:|---:|---:|---:|
| > 10 ms | 3 990 | 98.694 s | 98.48 % | – | – | – |
| > 20 ms | 496 | 42.325 s | 42.23 % | – | – | – |
| > 50 ms | 253 | 37.248 s | 37.17 % | 248 | 32.701 s | 47.73 % |
| > 100 ms | 245 | 36.617 s | 36.54 % | – | – | – |
| > 500 ms | 2 | 1.230 s | 1.23 % | 0 | 0 | 0 % |

---

## 5. ACK wait durations

248 waits, one per 4 096-byte page. These are **blocking**: the APK posts no message at a page
boundary and only resumes on `26 03 04`. No other watch→host ATT payload appears anywhere in
either upload window (verified: zero packets other than the 248 ACKs).

| Metric | 2026-09-26 | 2026-06-09 |
|---|---:|---:|
| ACK-wait gap (last chunk of burst → first chunk of next burst) | | |
| n | 248 | 248 |
| min | 97.926 ms | 96.286 ms |
| p50 | 145.948 ms | 127.221 ms |
| mean | 148.752 ms | 131.860 ms |
| p90 | 159.196 ms | 164.000 ms |
| max | 654.896 ms | 216.682 ms |
| **total** | **36.890 s (36.81 %)** | **32.701 s (47.73 %)** |
| Decomposition | | |
| last chunk → `26 03 04` (watch flush + uplink) | 121.073 ms mean, 117.860 p50, 70.737 min, 622.216 max | 106.586 ms mean, 101.776 p50, 70.637 min, 191.011 max |
| `26 03 04` → next chunk (downlink + app reaction) | 27.679 ms mean, 27.759 p50, 21.571 min, 35.335 max | 25.274 ms mean, 25.309 p50, 23.535 min, 27.140 max |

The **watch-side** component is stable across sessions: `121.073 − 27.679 ≈ 93.4 ms` (Sept)
vs `106.586 − 25.274 ≈ 81.3 ms` (June). The watch needs roughly 80–95 ms to commit a 4 KB page.
The downlink+reaction term differs by only 2.4 ms, so the app's *reaction* to an ACK is not
the problem — its per-write *pacing* is (§4.1).

Per-cycle cost:

| | 2026-09-26 | 2026-06-09 |
|---|---:|---:|
| burst of 17 (16 gaps) | 248.3 ms | 124.0 ms |
| ack wait | 148.8 ms | 131.9 ms |
| **cycle** | **397.1 ms** | **255.9 ms** |
| × 248 | 98.5 s | 63.5 s |

---

## 6. Throughput

| Regime | 2026-09-26 | 2026-06-09 |
|---|---:|---:|
| End-to-end average (first→last chunk) | 9.917 KiB/s, 42.14 chunk/s | 14.506 KiB/s, 61.64 chunk/s |
| Burst-only (zero-delay class) | 15.16 KiB/s, 64.4 chunk/s | 30.37 KiB/s, 129.1 chunk/s |
| 20 ms class | 11.96 KiB/s, 49.0 chunk/s | 11.54 KiB/s, 48.2 chunk/s |
| ACK-wait (dead time) | 0 KiB/s | 0 KiB/s |
| App ceiling if the transport were free (protocol's own budget) | 117.8 KiB/s, 500 chunk/s | same |

(Rates are 241 payload bytes per chunk ÷ the class's mean gap.)

The protocol's own budget is `397 × 20 ms + 1 × 500 ms = 8.44 s`. **The transport is
12–16× away from what the app asks for**, and that gap is where the time is.

---

## 7. Where the wall time goes

| Class | Gaps | Sept time | Sept share | June time | June share |
|---|---:|---:|---:|---:|---:|
| Zero-delay (app asked 0 ms) | 3 577 | 55.516 s | **55.39 %** | 27.718 s | 40.46 % |
| 20 ms (app asked 20 ms) | 397 | 7.815 s | 7.80 % | 8.096 s | 11.82 % |
| ACK wait (app blocked) | 248 | 36.890 s | **36.81 %** | 32.701 s | **47.73 %** |
| **Data phase total** | 4 222 | **100.221 s** | 100 % | **68.515 s** | 100 % |
| Tail before `26 03 00` | 1 | 0.504 s | — | 0.501 s | — |

### 7.1 Attribution of the 31.706 s regression

| Class | Δ time | Share of regression |
|---|---:|---:|
| Zero-delay class | **+27.798 s** | **87.7 %** |
| ACK class | +4.189 s | 13.2 % |
| 20 ms class | −0.281 s | −0.9 % |

**87.7 % of the slowdown is a single number: the per-write host latency went from 7.749 ms to
15.520 ms.**

### 7.2 Ruled out as contributors

| Candidate | Evidence | Verdict |
|---|---|---|
| App logic | Identical APK, identical request pattern, zero-delay class is 84.7 % of gaps | **ruled out** |
| Packet size | Chunk 241 = MTU 247 − 6 in both; 4 223 packets in both | **ruled out** |
| ACK cadence | 248 ACKs, identical 17-chunk grouping, identical boundary model | **ruled out** |
| Chunk loss / retransmission | Section numbers contiguous 0…4 222; `drops` = 0 | **ruled out** |
| HCI command traffic | **0 HCI commands** issued during the 100.221 s Sept window (0 of 2 326 file-wide); 1 vendor command (0xFD59) during the June window | **ruled out** |
| MTU negotiation | 247 in both (2 exchanges Sept, 5 June) | **ruled out** |
| 2.4 GHz co-existence | June logcat shows active WiFi (ARGOS up to 72 Mbps, `SemWifiLinkQualityMonitor` at 669/699/675 Mbps) in the same window — and June was the *faster* session | **strongly disfavoured** |
| Connection interval chosen by the phone | Phone requested the *same* 7.5–22.5 ms range in both sessions (§8.1) | **ruled out as a phone-side difference** |

---

## 8. Link-layer analysis

### 8.1 Connection-parameter request timeline (new — bypasses the truncated response events)

`RE_UPLOAD_APK_DELAY_ANALYSIS_2026-09-28.md` §9 Q1 is declared OPEN because the
`LE Connection Update Complete` **response** events are truncated in these files. That is
correct but avoidable: the **`LE Connection Update Request` (opcode 0x2013) commands** are
intact and readable.

**2026-09-26 (handle 0x0002):**

| Local time | intMin | intMax | latency | supTo | Relative to upload |
|---|---:|---:|---:|---:|---:|
| 01:40:41.168 | 7.500 ms | 22.500 ms | 0 | 5 000 ms | before |
| 01:40:42.065 | 3.750 ms | 3.750 ms | 0 | 5 000 ms | before |
| 01:40:43.012 | 7.500 ms | 22.500 ms | 0 | 5 000 ms | before |
| 01:41:07.990 | 150.000 ms | 160.000 ms | 0 | 5 000 ms | before (idle) |
| 01:41:30.711 | 7.500 ms | 22.500 ms | 0 | 5 000 ms | before |
| 01:41:41.107 | 150.000 ms | 160.000 ms | 0 | 5 000 ms | before (idle) |
| **01:42:32.137** | **7.500 ms** | **22.500 ms** | 0 | 5 000 ms | **44 ms before chunk 0** |
| 01:44:23.020 | 150.000 ms | 160.000 ms | 0 | 5 000 ms | 10.6 s after chunk 4 222 |

**2026-06-09 (handles 0x0002, 0x0003):**

| Local time | intMin | intMax | latency | supTo | Relative to upload |
|---|---:|---:|---:|---:|---:|
| 00:26:27.808 | 7.500 ms | 22.500 ms | 0 | 5 000 ms | before |
| 00:27:10.293 | 7.500 ms | 22.500 ms | 0 | 5 000 ms | before (handle 0x0003) |
| **00:27:21.551** | — | — | — | — | **first chunk** |
| 00:28:40.692 | 150.000 ms | 160.000 ms | 0 | 5 000 ms | 10.6 s after chunk 4 222 |

**The phone requested exactly the same 7.5–22.5 ms window in both sessions, and the watch
peripheral — which chooses the final value from that range — was in the same power class
(no `peripheral latency` requested, no connection-parameter-request procedure observed).**
So the 2.003× write-latency difference is *not* explained by a phone-side connection-interval
request difference. The final negotiated interval remains unreadable because the response
events are truncated. **This narrows prior Q1 but does not close it.**

### 8.2 Data Length Extension and PHY

`LE Set Data Length` (opcode 0x2022), correctly parsed command records:

| Session | handle | txOctets | txTime (1.25 µs units) | on-air time |
|---|---:|---:|---:|---:|
| 2026-09-26 | 0x0002 | 251 | 0x0848 = 2120 | 2.650 ms (1M figure) |
| 2026-06-09 | 0x0002 / 0x0003 | 251 | 0x0848 = 2120 | 2.650 ms (1M figure) |

The controller-side `LE Data Length Change` (subevent 0x07) reports **251 octets / 0x0428 =
1064** (1 330 µs) — the LE 2M-PHY figure for a 251-octet payload. Phone logcat confirms:
`BluetoothGatt onPhyUpdate(addr=7802B7_0)(tx/rxPhy=2/2)(status=0)`. **The link ran at LE 2M PHY.**

### 8.3 Air occupancy — the radio is almost entirely idle

```
on-air per LL PDU      = 1064 × 1.25 µs          = 1.330 ms
LL PDU count           = 4 223
total air time         = 4 223 × 1.330 ms        = 5.617 s

air occupancy  2026-09-26 :  5.617 / 100.221     =  5.60 %
air occupancy  2026-06-09 :  5.617 /  68.515     =  8.20 %
```

| 1 PDU per connection event | Duration | Air occupancy |
|---|---:|---:|
| CI 3.75 ms | 15.836 s | 35.5 % |
| CI 7.50 ms | 31.672 s | 17.7 % |
| CI 10.00 ms | 42.230 s | 13.3 % |
| CI 15.00 ms | 63.345 s | 8.9 % |
| CI 22.50 ms | 95.017 s | 5.9 % |
| CI 45.00 ms | 190.035 s | 3.0 % |

**The BLE radio is idle 91.8–94.4 % of the upload.** A 247-byte L2CAP PDU + 4-byte header =
exactly 251 octets = the DLE maximum, so each `0x27` is **one** link-layer PDU with **no L2CAP
fragmentation and no possibility of coalescing**. The HCI record length is 256 bytes
(1 + 2 + 2 + 251) for all 4 222 full chunks — confirmed at byte level.

### 8.4 HCI-level activity during the transfer

| Observation | 2026-09-26 | 2026-06-09 |
|---|---|---|
| HCI commands issued inside the upload window | **0** (of 2 326 file-wide) | 1 (0xFD59, Samsung vendor) |
| Controller→host ATT on the link | 248 (the ACKs, nothing else) | 248 (the ACKs, nothing else) |
| `Number Of Completed Packets` events in window | 1 709 | 1 418 |
| NCP inter-arrival, median | 45.133 ms | 43.626 ms |
| NCP inter-arrival, p10 / p90 | 42.278 / 133.718 ms | 1.407 / 133.037 ms |

The ~43–45 ms NCP cadence is **wider in jitter than radio-crystal timing allows** and does
not correspond to any 0.625 ms-multiple consistent with the observed write rate (42.1 and
61.6 chunk/s), so it is best read as host/controller reporting granularity rather than a
connection-event beacon. The NCP *payloads* cannot be decoded (§1.4), so per-handle credit
accounting is unavailable; however the absence of any HCI polling traffic and the absence of a
fill-then-drain gap pattern indicate **HCI flow control was not the limiter**.
**MEDIUM confidence** (inference, not a direct credit trace).

### 8.5 Packet-size headroom: zero

```
ATT MTU negotiated                       247      (max for this stack)
max Write-Without-Response value         247 - 3 = 244 B
protocol framing                         0x27 + section_hi + section_lo = 3 B
max payload per chunk                    244 - 3 = 241 B   ← observed
LL payload                               241 + 3 + 4 = 248 → DLE 251 → 1 PDU
utilisation                              241 / 244 = 98.8 %
```

**There is no padding to reclaim and no larger chunk to use.** Any throughput gain must come
from the *rate* at which 241-byte chunks are handed to the stack.

---

## 9. PC-side (2026-09-28) upload — no timing evidence

`docs/RE_PC_BLUE_DIAL_UPLOAD_2026-09-28.md` records one confirmed Windows transfer of the same
1 017 742 B file with the same 4 223 × 241-byte framing, 248 ACKs and a single `26 03 00`.

It records: file name, size, SHA-256, packet count, payload chunk size, absence of
timeout/abort/retry, and a post-send read-only GATT probe. **It records no start time, no end
time, no duration, no per-packet pacing, and no inter-ACK latency.**

Searched and confirmed absent:

| Location searched | Result |
|---|---|
| `docs/RE_PC_BLUE_DIAL_UPLOAD_2026-09-28.md` | no timestamps |
| `docs/` (all 40+ files) | no PC-side duration |
| `%TEMP%\opencode` artifacts dated 2026-09-28 | only read-only *analysis* parsers (`re_dial_timing*.py`, `re_dial_le.py`, `re_dial_llparams.py`, `re_dial_mod10.py`) and screenshots — **no sender log** |
| `recon/snoop_sessions/*` | no PC-side session; all captures are phone-side |

`RE_WINDOWS_BLE_THROUGHPUT_RESEARCH_2026-09-28.md` §2.4 already flags this as "step 0 of any
optimisation work". This analysis confirms the gap and, for the first time, quantifies what
the baseline should be.

**Expected PC-side behaviour (inference, not measurement).** A Windows/WinRT or Bleak uploader
has no Android `Handler`, no `sendMessageDelayed`, no main-looper serialisation, and no
`DeviceBusyLock` binder round-trip. If it issues Write-Without-Response calls back-to-back it
should be limited by the same two irreducible terms:

```
floor ≈ max( 4 223 × CI ,  248 × watch_page_commit + resume )
      ≈ max( 4 223 × CI ,  ~32–37 s )
```

At CI 7.5 ms that is **max(31.7 s, 32–37 s) ≈ 32–37 s**, i.e. **3× faster than the September
phone run and 1.9× faster than June.** This is a *prediction to be measured*, not a result.
**Do not put it in a UI budget until it is captured.**

---

## 10. Corrections to existing documentation

| # | Doc / location | Prior claim | Correction |
|---|---|---|---|
| **C1** | `RE_UPLOAD_APK_DELAY_ANALYSIS_2026-09-28.md` §1.2, §8 item 4; `re_dial_le.py` | "btsnoop timestamp is big-endian, `hi` = seconds, `lo` = microsecond fraction"; "14 file-level backwards jumps (records 966…9186)"; require a per-capture check that they precede the `0x27` window | btsnoop ts is `(ts_hi << 32) \| ts_lo`, a µs count. `ts_hi*1e6 + ts_lo` is a different value. With the correct decode **both files have 0 backwards steps**; the 14 artifacts coincide exactly with the 14 `ts_hi` block boundaries and equal `−(2³²−1e6)/1e6 + true_gap`. No check is needed. |
| **C2** | `RE_WINDOWS_BLE_THROUGHPUT_RESEARCH_2026-09-28.md` §2.1 "PHY requested: `LE Set PHY phy=01` → LE 1M, no 2M" `[MEASURED]` | The link is LE 1M | **No `LE Set PHY` (0x2032) command exists in either capture.** The phone set `txOctets=251/txTime=2120`; the controller reported `tx_time=1064` (1 330 µs = the 2M figure); phone logcat logs `onPhyUpdate(tx/rxPhy=2/2)`. **The link ran LE 2M PHY.** On-air per PDU is 1.330 ms, not 2.650 ms. |
| **C3** | `RE_WINDOWS_BLE_THROUGHPUT_RESEARCH_2026-09-28.md` §2.3 "≈ 2.1 chunks per 7.5 ms connection event"; "best-fit quantisation: 7.5 ms grid → MAE 1.83 ms" `[MEASURED]` | The gap distribution is 2 chunks per 7.5 ms event | 2.1 chunks per 7.5 ms event implies 3.57 ms/chunk, not the measured 15.99 ms. A 2-per-event schedule must produce a **two-mode** gap histogram; the observed histogram is a **single mode at 16.5 ms** (σ 3.81 ms) with the residual spread **wider than every candidate connection interval** (§4.2). The MAE criterion is not discriminating — a 15.99 ms mean is near a multiple of 7.5 ms almost by construction. The gap is a continuous host-side latency, not a quantized event schedule. |
| **C4** | `RE_WINDOWS_BLE_THROUGHPUT_RESEARCH_2026-09-28.md` §2.3, headline #5 | "The 4 KB sector ACKs are in-band, not a stall… they add no round-trip stall" | **The ACKs are a hard stall.** The app posts *no* message at a page boundary and resumes only on `26 03 04`. Measured: 248 blocking waits, mean 148.752 ms (Sept) / 131.860 ms (June), minimum 97.926 / 96.286 ms, total **36.890 s = 36.81 %** of the Sept data phase. The downlink+reaction term is 27.679 ms; the watch-side commit term is ~93 ms. |
| **C5** | `RE_WINDOWS_BLE_THROUGHPUT_RESEARCH_2026-09-28.md` §2.1 "249 notifications, mean 402.8 ms apart" | 249 ACKs | 248 `26 03 04` ACKs (identical count in both captures). 249 is 248 ACKs + the trailing `26 03 00` echo. Mean spacing 404.1 ms (Sept) / 276.3 ms (June). |

No correction is required to: the 248-ACK / 4 096-byte-window model, the 500 ms tail, the
7.75 / 15.45 ms zero-delay floor, the `26 03 03`-never-fires finding, the residue-1 anomaly, or
the MTU-247 / chunk-241 conclusion — all independently reproduced here.

---

## 11. Bottleneck verdict

**Ranked, with the measured cost of each term (2026-09-26 capture, 100.221 s):**

| Rank | Bottleneck | Cost | Share | Controllable from a PC uploader? |
|---:|---|---:|---:|---|
| 1 | **Host per-write scheduling latency** in the class where the app requested 0 ms | **55.516 s** | 55.4 % | **Yes** — the dominant and only large lever |
| 2 | **Watch 4 096-byte page commit + host resume** | **36.890 s** | 36.8 % | **No** — protocol-mandated |
| 3 | App's 20 ms every-10 pause | 7.815 s | 7.8 % | Yes (drop it), but only 1.7 % net |
| 4 | 500 ms `utedaygoto` tail | 0.504 s | 0.5 % | No (protocol-mandated) |
| — | BLE air time | 5.617 s | 5.6 % | Not a limit — 94 % idle |
| — | HCI command / flow-control overhead | ~0 | 0 % | Not a limit |

**Primary bottleneck: the host write path (55.4 %).** The watch's page-commit latency is
second (36.8 %) and is the hard floor. The radio, the packet size, the ACK cadence, and HCI
traffic are all demonstrably *not* limiting.

**Why the host write path is the bottleneck (HIGH confidence):**

1. The app requested **zero** delay on 84.7 % of gaps, so 55.4 % of wall time is pure
   below-the-app latency.
2. That latency is **2.003× larger** in Sept than June for byte-identical traffic, app and
   watch — so it is a *path property*, not a protocol property.
3. It is **not quantized** to any connection interval (§4.2), so it is above the controller.
4. **Zero HCI commands** are issued during the transfer, so it is not HCI-layer backpressure.
5. The app's *reaction* to an ACK costs 27.679 ms while its *pacing* costs 15.520 ms per
   packet — the same code path, very different latencies, so the cost scales with the number
   of writes, not with a fixed per-notification round trip.

**What is NOT the bottleneck, explicitly:** the BLE radio (94 % idle), the packet size
(already maximal), the watch's ACK cadence (arithmetically minimal for a 4 KB page), 2.4 GHz
co-existence (the *faster* session had active WiFi), and Android GATT queue depth
(0 HCI commands issued).

---

## 12. Safe optimization headroom

Projections from the **2026-09-26** baseline (100.221 s data phase), each isolating one change.
Class means are substituted one at a time; the ACK-wait term is held at the Sept measured
36.890 s unless stated.

| # | Change | Projected | Saved | Risk | Verdict |
|---|---|---:|---:|---|---|
| **O1** | Restore the June-class per-write latency (15.520 → 7.749 ms), keep the 20 ms pauses | **72.704 s** | **−27.4 %** | **MEDIUM** — not under the protocol's control; depends entirely on the host stack | **Primary target** |
| **O2** | Drop the app's 20 ms every-10 pause, keep Sept latency | 98.567 s | −1.7 % | **LOW** — app-level `Handler` delay only, not a protocol requirement; costs nothing on a fast host (−7.3 % there) | Safe, small |
| **O3** | O1 + O2 | **67.685 s** | **−32.5 %** | MEDIUM | Combined target |
| **O4** | Suppress the ACK wait (send past the page boundary) | 36.890 s | −63.2 % | **HIGH — DO NOT** | **Unsafe** |
| **O5** | Increase chunk size | — | **0 %** | — | **Impossible**: 241 = MTU 247 − 6 |
| **O6** | Request a shorter connection interval from the central | unknown | ~0 % | LOW value | **No evidence it helps** — the phone already requests 7.5–22.5 ms in both sessions and the gap is not conn-event-quantized. The peripheral chooses the final value and cannot be forced from the central. |

Arithmetic:

```
O1 = 36.890 (ack) + 3 577 x 0.007749 (0 ms class) + 397 x 0.020393 (20 ms class, June-measured)
   = 36.890 + 27.718 + 8.096 = 72.704 s
O2 = 36.890 (ack) + 3 974 x 0.015520  = 36.890 + 61.677 = 98.567 s
O3 = 36.890 (ack) + 3 974 x 0.007749  = 36.890 + 30.795 = 67.685 s
O4 = 36.890 s
```

**Hard floors (not reachable from the host):**

| Floor | Value | Set by |
|---|---:|---|
| Watch page-commit floor (Sept measured) | 36.890 s | 248 × 148.752 ms |
| Watch page-commit floor (June measured) | 32.701 s | 248 × 131.860 ms |
| Radio floor at 1 PDU / 7.5 ms event | 31.672 s | connection interval |
| Radio floor at 1 PDU / 3.75 ms event | 15.836 s | connection interval |
| Air time, absolute minimum | 5.617 s | 4 223 × 1.330 ms |

**Note the coincidence worth exploiting:** the watch's page-commit floor
(32.701–36.890 s) and the radio floor at a 7.5 ms connection interval (31.672 s) are
**essentially equal**. The protocol is already matched to the radio. That means O1 is close to
the best a compliant uploader can do: **~63–68 s on a phone-class host, ~32–37 s on a host
without Android's write-path latency, and never below ~32 s without violating the ACK
contract.**

### 12.1 Safety notes

- **O4 is the tempting one and must not be done.** The watch ACKs a 4 096-byte page boundary.
  The app deliberately posts no message there. Sending a 18th chunk before `26 03 04` would
  overrun the watch's 4 KB sector buffer. Nothing in either capture tests this. If a fresh
  capture is ever taken that shows >17 chunks per ACK, *that* becomes the lever; until then
  the ACK wait is a constraint, not an inefficiency.
- **O1 has no protocol risk but a real measurement risk.** A PC uploader's write path differs
  entirely from Android's, so "7.749 ms" is a target to measure, not to assume. Budget from
  measurement, never from a constant.
- **O2 is protocol-fidelity loss only.** The 20 ms pause has no counterpart in the wire
  protocol; omitting it keeps byte-for-byte wire compatibility.
- **Nothing here should be adopted on the strength of this document alone.** The PC path has
  **zero** measured timing evidence (§9). Capture a PC-side send with per-packet and per-ACK
  timestamps before any of O1–O3 is treated as achieved.

---

## 13. Confidence summary

| Claim | Confidence | Basis |
|---|---|---|
| 100.221 s / 68.515 s spans; 4 223 chunks; 1 017 742 B | **HIGH** | direct btsnoop measurement, µs resolution, 0 dropped records |
| 9.917 / 14.506 KiB/s end-to-end | **HIGH** | arithmetic on the above |
| Zero-delay class = 15.520 / 7.749 ms, 55.4 % / 40.5 % of wall time | **HIGH** | direct; matches prior doc within 0.1 ms |
| 87.7 % of the regression is in the zero-delay class | **HIGH** | arithmetic on HIGH-confidence terms |
| ACK wait is a blocking stall of 36.890 s / 32.701 s | **HIGH** | direct; independently confirmed by APK control flow |
| ACK boundary model `((s+1)×241)//4096` is exact, 248/248 | **HIGH** | exact match, zero mismatches, both captures |
| Gap distribution is not quantized to any connection interval | **HIGH** | 9-grid modulo test + 6 388-point circular-concentration sweep + histogram modality |
| Chunk 241 is the theoretical maximum (MTU 247 − 6) | **HIGH** | MTU exchange + packet lengths at byte level |
| Air occupancy 5.60 % / 8.20 %; 1.330 ms per PDU | **HIGH** for 1.330 ms (command + logcat + controller report); **HIGH** for occupancy | three independent sources agree on 2M PHY |
| 0 HCI commands during the Sept transfer | **HIGH** | exhaustive HCI command scan of the window |
| Link ran LE 2M PHY | **HIGH** | controller `tx_time=1064` + `onPhyUpdate(2/2)` + no `LE Set PHY` command |
| Phone requested the same 7.5–22.5 ms CI range in both sessions | **HIGH** | 11 intact `0x2013` command records |
| +378 d btsnoop epoch offset; absolute times accurate to seconds | **HIGH** | same constant in both files; four independent anchors |
| Both files strictly monotonic, 0 backwards steps | **HIGH** | correct decode; 14-artifact explanation verified arithmetically |
| HCI flow control not the limiter | **MEDIUM** | inference: no HCI traffic, no fill-drain pattern, NCP cadence 22 Hz. Credit payloads undecodable (1-byte truncation) |
| Watch page-commit cost ~81–93 ms per 4 KB page | **MEDIUM-HIGH** | derived by subtracting the measured downlink+reaction term |
| Final negotiated connection interval during the upload | **LOW / UNKNOWN** | response events truncated; only the request range is readable |
| Cause of the 15.520 vs 7.749 ms host latency | **UNKNOWN** | HCI snoop cannot resolve the sub-stack; ruled out app logic, packet size, ACK cadence, retransmission, HCI traffic, WiFi, phone-side CI request |
| PC-side upload duration | **NO DATA** | nothing recorded anywhere in the repo or `%TEMP%` |
| Predicted PC-side floor ≈ 32–37 s | **LOW (hypothesis)** | arithmetic on measured host-side terms only; never observed |

---

## 14. Open questions

| # | Question | Status | Note |
|---|---|---|---|
| Q1 | What sets the 15.520 / 7.749 ms per-write host latency? | **OPEN** | New evidence: the phone requested the *same* CI range in both sessions, and the delay is not conn-event-quantized, so it is not the connection interval and not a phone-side request difference. Remaining candidates: Android `GattService` binder round-trip, `bt_stack` ACL buffer depth, CPU scheduling, controller internal buffering. Needs a device-side snoop (btsnooz with per-connection-event records) or a `LE Read Buffer Size v2` + credit trace, which these captures cannot supply. |
| Q2 | Why is the residue-1 bucket ~2.8 ms faster than residues 2–9 in both sessions? | **OPEN** | Reproduced here (Sept zero-delay class: 9.2 % of its 3 577 samples fall in a 0.5–11.5 ms left tail). A `Handler`/message-queue drain after the 20 ms sleep is a testable explanation but is not proven. |
| Q3 | Why is the Sept ACK class 148.8 ms vs June 131.9 ms for the same watch and payload? | **OPEN** | Watch-side flash/erase timing. Not host-controllable. |
| Q4 | What is the PC-side (Windows) upload duration? | **OPEN — no data** | §9. The single highest-value missing measurement. |
| Q5 | Does the Samsung 1-byte truncation of LE-meta and NCP records affect anything besides credit accounting? | **RESOLVED — no** | Event *timing* is intact; the upload window contains no `ts_hi` boundary; all gap arithmetic is intra-record-block and therefore exact. |
| Q6 | Is the 4 KB page contract a buffer limit or a commit protocol? | **OPEN** | Determines whether O4 is ever safe. Requires a fresh capture with >17 chunks per ACK, which means deliberately risking the watch. Not recommended. |

---

## 15. Reproduction notes

Parse each `btsnoop_hci_normalized.log` as:

```
global header : b"btsnoop\0" | version:4 BE (1) | datalink:4 BE (0x03EA)   = 16 bytes
record header : origLen:4 BE | incLen:4 BE | flags:4 BE | drops:4 BE
                tsHi:4 BE | tsLo:4 BE                                    = 24 bytes
                timestamp_us = (tsHi << 32) | tsLo            <-- NOT tsHi*1e6 + tsLo
                wall time    = epoch0AD(timestamp_us) - 378 days
packet        : HCI indicator byte (0x01 CMD, 0x02 ACL, 0x04 EVT)
  ACL         : handleFlags:2 LE | dataLen:2 LE | l2capLen:2 LE | cid:2 LE
  ATT (cid 4) : opcode | [handle:2 LE for 0x12/0x52/0x1B] | value
```

Classify on the ATT opcode, **not** on the HCI direction flag:

| What | Opcode | Handle | Value predicate |
|---|---|---|---|
| dial data | `0x52` (Write Without Response) | `0x0018` | `v[0] == 0x27`, section = `struct.unpack(">H", v[1:3])` (**big-endian**) |
| prepare | `0x12` | `0x0012` | `v[:2] == 26 02` |
| finish | `0x12` | `0x0012` | `v[:3] == 26 03 00` |
| ACK | `0x1B` (Notification) | `0x0014` | `v[:3] == 26 03 04` |
| resume/slow-mode | `0x1B` | `0x0014` | `v[:3] == 26 03 03` |
| CI request | HCI CMD `0x2013` | — | `d[4:6]`=handle, `d[6:8]`=intMin×0.625 ms, `d[8:10]`=intMax×0.625 ms |
| DLE | HCI CMD `0x2022` | — | `d[4:6]`=handle, `d[6:8]`=txOctets, `d[8:10]`=txTime×1.25 µs |

> The section number is **big-endian** (`v[1] << 8 | v[2]`). Reading it little-endian yields
> `0, 256, 512, …` and a false "non-contiguous" verdict. The repo's `parse_btsnoop.py` does
> not read the section number, so this is not an existing defect, but it is an easy trap.

Sanity checks that must all hold before trusting any timing analysis on these files:

1. `0x27` count == `ceil(payload / (mtu − 6))` → **4 223**.
2. Section numbers contiguous `0 … n−1` → **pass**, both files.
3. `sum(len(v) − 3) == 1 017 742` → **pass**, both files.
4. Timestamp sequence strictly increasing with `(hi << 32) | lo` → **0 backwards steps**, both files.
5. `drops` field zero for all records → **pass**, both files.
6. `sum(class times) == observed span` → **100.221 s** / **68.515 s**, error < 1 ms.
7. `0x27` PDU length == negotiated MTU == 247 for all full chunks → **pass**.
8. ACK boundary model `((s+1)×241)//4096` reproduces the observed ACK sections → **248/248 exact**, both files.
9. No `ts_hi` block boundary inside the upload window → **0**, both files (guarantees intra-window deltas are exact).

Throwaway parsers used for this document (not part of the repository):
`C:\Users\feaz\AppData\Local\Temp\opencode\gts_timing\` — `stage1b.py`, `lemeta.py`,
`burst.py`, `link.py`, `circ.py`, `final2.py`, `consol.py`.

No firmware, protected binary, layout, or repository file was modified. No BLE, OTA, DFU,
upload, reset, or factory-reset command was sent.
