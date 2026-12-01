# RE — RTL8763E CPU Core: Web Research

**Date:** 2026-09-29
**Scope:** web research only (no firmware edits, no BLE, no device access)
**Question:** what CPU core does the Realtek RTL8763E use — Cortex-M33, Cortex-M4F, Cortex-M7, or something else?
**Local reference doc:** `docs/RE_SOC_IDENTITY_OFFLINE_2026-09-29.md`

---

## 1. Verdict

> **RTL8763E = an ARMv8-M Mainline core, Realtek-branded "Real-M300", which Realtek
> itself documents as "CM33-like" (Cortex-M33-like), running at up to 100 MHz, with
> NO FPU, NO TrustZone, and no documented cache.**
>
> **Verdict label: M33-class (CM33-like), not M4F, not M7.**

| Candidate | Verdict | Basis |
|---|---|---|
| Cortex-M4 / M4F | **Excluded** | Vendor puts "ARM Cortex-M4F@160MHz" in a *different* column (RTL8773D). RTL8763E is documented as "Real-M300 (CM33-like), 32-bit ARMv8M mainline". Also contradicted by our own firmware analysis (no FPU instructions, §5). |
| Cortex-M7 | **Excluded** | Cortex-M7 is ARMv7E-M. Vendor says ARMv8-M Mainline. |
| Cortex-M0 / M0+ | **Excluded** | Already excluded offline; vendor says ARMv8-M. |
| Cortex-M33 | **Best match, stated as "CM33-like"** | Realtek's own wording. Note the hedge: "like", and the core is sold under the Realtek name "Real-M300", not an Arm Cortex name. |
| Cortex-M23 | Unlikely | M23 is ARMv8-M **Baseline**, not Mainline. Vendor says Mainline. |
| Cortex-M35P / M55 / M85 | **Excluded** | M35P is ARMv8-M Mainline in theory, but M55/M85 are ARMv8.1-M and are explicitly reserved in the vendor table for the *later* RTL8763G/RTL8773G and RTL8773J parts at 200 MHz. RTL8763E is 100 MHz with no anti-tamper/multi-core security features. |

**Confidence**

| Claim | Confidence |
|---|---|
| Not Cortex-M4 / M4F / M7 / M0 / M0+ | **High** — primary vendor doc, unambiguous, corroborated by our offline firmware evidence |
| ARMv8-M Mainline ISA | **High** — verbatim "32-bit ARMv8M mainline processor" on two vendor pages |
| "Cortex-M33-like" (architecture family) | **Medium-High** — vendor's own words, but hedged with "like" and rebranded; could be a licensed Cortex-M33 with optional features stripped, or a custom ARMv8-M Mainline implementation |
| Max clock 100 MHz | **High** — vendor part-number table + independent Japanese SoC reference |
| No FPU | **High** — vendor lists no FPU (contrast: sibling column is explicitly "Real-M300 **+ FPU**") and our firmware has zero FPU instructions |
| No TrustZone | **High** — vendor marks TrustZone "N" for RTL8763E in two independent tables |
| No cache | **Medium** — no source mentions a cache; ARMv8-M cache is optional; consistent with a 100 MHz MCU with 532 KB shared SRAM. Not positively documented as absent. |

**Does the web evidence resolve the M4-vs-M33 question?**
**Yes — it resolves *against* M4/M4F and *for* an M33-class ARMv8-M core.** This is the
single authoritative lookup that `docs/RE_SOC_IDENTITY_OFFLINE_2026-09-29.md` §9.1
listed as item (1) "what would settle M4 vs M33". It is now settled by vendor
documentation, not by firmware inference.

---

## 2. Primary sources (exact URLs + verbatim quotes)

### S1 — Realtek/RealMCU "Dual-Mode BT → Overview → Product Comparison" (THE decisive source)
<https://www.realmcu.com/en/ProductsOverview/Dual-Mode-BT>

This is a side-by-side selection table with the part numbers as **column headers**, so
part→core attribution is unambiguous (no guessing which column belongs to which chip):

| | **RTL8763E & RTL8773ESL** | **RTL8773E** | **RTL8773D** | **RTL8763G & RTL8773G** | **RTL8783G** | **RTL8773J** |
|---|---|---|---|---|---|---|
| **MCU** | **Real-M300 (CM33-like), 32-bit ARMv8M mainline processor@100MHz** | Real-M300 + FPU (CM33-like), 32-bit ARMv8M mainline processor@100MHz | **ARM Cortex-M4F@160MHz** | ARM Cortex-M55 + FPU + MVE @200MHz | ARM Cortex-M55 + FPU + MVE @200MHz | ARM Cortex-M33 + FPU @200MHz / ARM Cortex-M55 + FPU + MVE @200MHz |
| DSP | Tensilica HiFi mini@200MHz | Tensilica HiFi mini@200MHz | Tensilica HiFi mini@320MHz + Tensilica HiFi4@320MHz | Tensilica HiFi mini@260MHz | Tensilica HiFi mini@260MHz | Dual Tensilica HiFi 1s@360MHz |
| Flash | MCM 4MB/External | External | MCM 8MB/16MB | MCM 4MB/External | MCM 10MB | MCM 4MB/8MB/16MB |
| SRAM | 532KB shared SRAM | 800KB shared SRAM | DSP + MCU total 3MB | 928KB shared SRAM | 1.3MB SRAM | total 2MB, 1MB configurable |
| TrustZone | **N** | **N** | **N** | N | N | N |
| Security Boot | Y | Y | Y | Y | Y | Y |
| Bluetooth | 5.4 | 5.4 | 5.4 | 6.0 | 6.0 | 6.0 |
| Display IF | I8080 (RTL8763EWE/RTL8763EW series), QSPI (50MHz) | I8080, QSPI (60MHz), RGB888 | N | I8080, QSPI (70MHz), RGB888 | I8080, QSPI (70MHz), RGB888 | QSPI (50MHz) |
| Display res. | 454×454, 16-bit, 60fps | 466×466 … 800×480 | N | 466×466 … 800×480 | 466×466 … 800×480 | 640×480, 4-bit |
| SHA-256 | N | Y | Y | Y | Y | Y |
| SDIO | ×1 (RTL8763EWE/RTL8763EW series) | ×1 | ×1 | ×2 | ×2 | ×2 |
| SPIC | ×2 (RTL8763EWM, RTL8763EWE), ×4 (RTL8763EW) | ×2 | ×3 | ×4 | ×4 | ×3 |
| SDIO/I8080/SPIC | — | — | — | — | — | — |
| Package | QFN50 4×6, QFN40 4×6, QFN68 7×7, aQFN76 6×8, BGA149 7×7 | QFN68 7×7, QFN88 10×10 | BGA184 4.9×6 | QFN68 7×7 | BGA180 6.8×8.8 | QFN52 4.1×6.4, BGA108 4.2×5.9 |

Cross-checks that the RTL8763E column is the right column for our part:
* `532KB shared SRAM` and `MCM 4MB` match the S2 product page exactly.
* `I8080 (RTL8763EWE / RTL8763EW series)` and `SPIC ×2 (RTL8763EWM, RTL8763EWE)` name
  exactly the SKUs our firmware headers report (`RTL8763E`, `RTL8763EO`, `RTL8763EWE`).
* `SDIO ×1 (RTL8763EWE…)` matches `docs/FIRMWARE_MAP.md`'s observed "SDIO 1-bit mode" and
  the repo's memory map.
* The sibling column labelled `ARM Cortex-M4F@160MHz` is **RTL8773D**, not RTL8763E.

### S2 — Realtek/RealMCU RTL8763E product page
<https://www.realmcu.com/en/Products/RTL8763E-Series> (zh mirror: <https://www.realmcu.com/zh/Products/RTL8763E-Series>)

Verbatim, under "MCU Platform":

> **"RealM300, 32-bit ARMv8M mainline processor, maximum frequency, max rate 100MHz"**
> "532KB embedded shared SRAM"
> "AES 128/256, SHA256, RSA-2048 security engine"
> "embedded Flash 4MB (depends on part number)"
> "Embedded PSRAM 4MB (depends on part number)"

Verbatim, part-number comparison table, `MCU` row (all nine SKUs):

> `RTL8763ESE | RTL8763EAU | RTL8763EFL | RTL8763EWM | RTL8763EWE | RTL8763EWE-VP | RTL8763EW-VC | RTL8773ESL | RTL8763EWS`
> `MCU: 40MHz/80MHz/100MHz` (identical for all nine)

Note: this page's "SHA256" claim contradicts S1 and S3, which both mark SHA-256 as "N" for
RTL8763E. Minor Realtek inconsistency; does not affect the core question. See §6.

### S3 — Realtek "Realtek SoC Security Solutions" (part-number comparison table)
<https://www.realmcu.com/en/Technologies/Solutions/Realtek-SoC-Security-Solutions>

Columns: `RTL87x2C | RTL87x2D | RTL87x2E | RTL87x2H | RTL87x2G | RTL8763E | RTL8773C | RTL87x3D | RTL8773E | RTL87x3G`

> `Trustzone | ✗ | ✗ | ✗ | ✗ | ✓ | ✗ | ✗ | ✗ | ✗ | ✗`

→ **RTL8763E = no TrustZone.** (Only `RTL87x2G` in this table has it.) This independently
confirms the S1 `TrustZone: N` for RTL8763E, and independently contradicts the local doc's
"TrustZone as a Cortex-M33 marker" line (§7 below).

### S4 — Realtek/RealMCU RTL8773E product page
<https://www.realmcu.com/en/Products/RTL8773E-Series>

> "MCU/DSP Platform — `RM300F, 100MHz` / `HiFi Mini, 200MHz` / `800kByte SRAM` / `0/4/8MByte PSRAM`"

`RM300F` = the **same** Real-M300 core **with an FPU**. This is the internal proof that
"Real-M300" is a Realtek core brand and that the bare "Real-M300" on RTL8763E means
**no FPU** — the `F` suffix is the differentiator.

### S5 — Realtek/RealMCU RTL8773D product page (the M4F sibling)
<https://www.realmcu.com/en/Products/RTL8773D-Series>

> "MCU Platform — `Cortex-M4F, 32-bit ARMv8M mainline processor, maximum frequency 160MHz`"
> "Total of 532KB MCU/DSP shared SRAM"
> "HiFi-4 DSP, 32-bit, maximum frequency 320MHz"

This is almost certainly the origin of the "Cortex-M4F @ 160 MHz" label in our repo. Note
that this Realtek line is itself internally inconsistent ("Cortex-M4F" is ARMv7E-M, not
ARMv8-M), and it re-uses RTL8763E's "532KB shared SRAM" figure — clear copy-paste
lineage. **The 160 MHz Cortex-M4F belongs to RTL8773D / RTL8773DO, not to RTL8763E.**

### S6 — Realtek application pages (independent restatement of the M4F sibling)
<https://www.realmcu.com/en/Applications/Smart-Glasses>
<https://www.realmcu.com/en/Applications/TWS>

> "MCU: ARM Cortex-M4F@160MHz" — in the context of `RTL8773DO-VAI-CG`

### S7 — Realtek COMPUTEX 2022 award entry for RTL8763E (primary, RTL8763E-specific)
<https://bcaward.computex.biz/download/2022/winnerPdf/8786.pdf>

> "Bluetooth Dual Mode Audio Watch Solution (RTL8763E) — Realtek Semiconductor Corp."
> "Dual core × low power consumption × high computing power × high capacity wearable platform"
> "AMOLED display (454x454), supporting various physiological health and sport data collection"
> "3rd Generation Watch Solution for Personal Assistant Watch"
> "Latest BT5.3 Logo supports the latest BLE Audio (LC3/CIS/BIS)"

Confirms RTL8763E is the dual-core (MCU + DSP) **watch** SoC — the right family for QCY
Watch GTS. The 454×454 @60fps figure matches S1. Does **not** name the CPU core.

### S8 — Independent teardown of a shipping RTL8763E watch
<https://www.52audio.com/archives/171651.html>

> "Redmi Watch 3 智能手表 … 手表采用了 Realtek 瑞昱 RTL8763E 蓝牙双模手表SoC，集成高性能CPU、低功耗DSP音频芯片，以及高性能的音频单元和蓝牙5.3模块"

Confirms RTL8763E ships in real watches as a **dual-core (CPU + DSP)** part — consistent
with the two `RTL8763EO` DSP images in our firmware. Does not name the core.

### S9 — Independent clock corroboration (Japanese wearable-SoC reference)
<http://musinsystem.jp/Computer/macsub/pda.html>

> "「RTL8762CタイプのほかにRTL8762D/90MHzやRTL8763E/100MHzタイプ等もある」"
> (in a table of smart-watch SoCs with a Cortex MPU)

Independent confirmation that **RTL8763E = 100 MHz**, and that the M4F @160 MHz figure
does not belong to it.

### S10 — Architecture mapping (to convert "ARMv8M mainline" into a Cortex name)
<https://en.wikipedia.org/wiki/ARM_Cortex-M> (quoting Arm's own architecture table)

> "the Cortex-M0 / M0+ / M1 implement the ARMv6-M architecture, the Cortex-M3 implements the
> ARMv7-M architecture, the Cortex-M4 / M7 implements the ARMv7E-M architecture, the
> Cortex-M23 / M33 / M35P implement the ARMv8-M architecture, and the Cortex-M52 / M55 /
> M85 implements the ARMv8.1-M architecture"
>
> Arch row: `Cortex M23 = ARMv8-M Baseline` · `Cortex M33 = ARMv8-M Mainline` ·
> `Cortex M35P = ARMv8-M Mainline` · `Cortex M4/M7 = ARMv7E-M`

This is what makes "ARMv8M mainline ⇒ M33-class, not M4/M7" architecturally valid rather
than a guess.

### S11 — Realtek's own "Cortex-M33 compatible" phrasing elsewhere (naming-convention context)
<https://www.amebaiot.com/en/control-mcu>

> "Ameba D — RTL8722DM/RTL8721DM/RTL8720DN — **32-bit KM4 (Arm Cortex-M33 compatible)** —
> 32-bit KM0 (Arm Cortex-M23 compatible) … Support Trustzone & Secure boot"

Realtek routinely rebrands licensed Arm cores and hedges with "compatible". This supports
reading "CM33-like" as "a Cortex-M33-class ARMv8-M Mainline core, sold under Realtek's own
name", not as marketing spin.

---

## 3. Sibling-part disambiguation (do not confuse these)

| Part | Vendor-documented MCU | Clock | TrustZone | FPU | Source |
|---|---|---|---|---|---|
| **RTL8763E** (ours) | **Real-M300 (CM33-like), ARMv8-M Mainline** | **100 MHz** | **N** | **No** | S1, S2 |
| RTL8773E (boot/patch images in our pack) | Real-M300 **+ FPU** (CM33-like), ARMv8-M Mainline | 100 MHz | N | Yes | S1, S4 |
| RTL8773D / RTL8773DO | **ARM Cortex-M4F** | 160 MHz | N | Yes | S1, S5, S6 |
| RTL8763G / RTL8773G | ARM Cortex-M55 + FPU + MVE | 200 MHz | N | Yes | S1 |
| RTL8783G (Wi-Fi combo) | ARM Cortex-M55 + FPU + MVE | 200 MHz | N | Yes | S1 |
| RTL8773J | Cortex-M33 + FPU @200 / Cortex-M55 + FPU + MVE @200 | 200 MHz | N | Yes | S1 |
| RTL8763B / RTL8763BM/BF/BFR/BS/BA | 32-bit ARM Cortex-M4F, hardware FPU, MPU, 4-way flash-cache controller | — | — | Yes | <https://www.realtek.com/Product/Index?id=3742&cate_id=194> |
| RTL8762C | ARM Cortex-M4 with FPU (+16 kB 4-way serial-flash cache) | 40 MHz | — | Yes | <https://www.realtek.com/Product/Index?id=3740&cate_id=194> |
| RTL8762A | ARM Cortex-M0 | 53 MHz | — | — | <https://www.realtek.com/Product/Index?id=618&cate_id=194> |
| RTL8762D / RTL8762E / RTL8762G | Not stated on vendor pages we reached; MEV lists 90 / 40 / 125 MHz "CPU" | — | RTL87x2G: **Y** | — | <https://shop.mev-elektronik.com/product/realtek-bluetooth-and-ble-socs> |
| RTL8771G / RTL8761C / RTL8761B / RTL87x3BFR | BT/Thread Adaptor line; not the dual-mode BT family in S1 | — | — | — | realmcu.com nav |
| RTL8720F | Cortex-M0+ | 40 MHz | — | — | <https://www.realtek.com/Article/NewsDetail?id=4633&app_id=18> |
| RTL8730E (Ameba) | Dual Cortex-A32 + Cortex-M55 / Cortex-M23 KM0 | — | Y | Yes | <https://www.amebaiot.com/en/control-mcu> |
| RTL8713E (Ameba) | Armv8.1-M, Cortex-M55 ISA compatible | 400 MHz | Y | Yes | <https://aiot.realmcu.com/en/product/rtl8713e.html> |

**Key trap avoided:** `RTL8763B` is a *different, older* Realtek part (ROM Bluetooth audio
SoC, Cortex-M4F with FPU). Anyone searching "RTL8763B" and finding M4F must not transfer
that to RTL8763E. Likewise, `RTL8773E` is a **sibling of** our app SoC, not the same part —
it is the FPU variant with 2.5D graphics, and it is the part named in our boot/patch
images. Both are the same Real-M300 ARMv8-M Mainline family, which is internally consistent.

---

## 4. TrustZone / cache / FPU, explicitly answered

**TrustZone: NO.**
Two independent Realtek tables mark it absent for RTL8763E (S1 `TrustZone: N`; S3
`Trustzone: ✗` for the RTL8763E column). Security Boot is present (`Y`), as are TRNG and
AES-128/256 — a *crypto-engine + secure-boot* posture, not a *TrustZone* posture. This is
fully consistent with our offline finding of "zero `SAU`/`IDAU` references" and
`secureVersion = 0x00` on all subfiles — but note that for the *wrong reason*: the repo
treated TrustZone as a *Cortex-M33 marker*, and now we know the core has no TrustZone at
all. The absence of TZ in the firmware is therefore **expected**, not merely "consistent".

**Cache: not documented; almost certainly none.**
No Realtek source mentions a cache for RTL8763E (or for any dual-mode BT part in S1).
The M33's cache is an optional implementation-defined feature; at 100 MHz with 532 KB
shared SRAM and MCM flash, an ARMv8-M MCU of this class would not carry it. Contrast:
Realtek *does* document caches where they exist (RTL8763B "4-way association cache
controller"; RTL8762C "16kB 4-way cache") — the absence of any such line for RTL8763E is
meaningful. **Confidence: Medium** (absence of evidence, but a consistent pattern).

**FPU: NO.**
The RTL8763E column says plain "Real-M300 (CM33-like)" while the RTL8773E column says
"Real-M300 **+ FPU** (CM33-like)" — the vendor draws the distinction explicitly, so bare
"Real-M300" = no FPU. Independently corroborated by our firmware: 0 verified VFP, 0
`0xE000ED88` (`SCB->CPACR`), 0 `VMRS` patterns. **Confidence: High.**

---

## 5. Agreement with the local repo's offline conclusions

`docs/RE_SOC_IDENTITY_OFFLINE_2026-09-29.md` concluded: SoC = RTL8763E, core = ARMv7-M or
ARMv8-M Mainline, M4-vs-M33 unresolved, M0/M0+ excluded.

| Local claim (file:line) | Web verdict | Agrees? |
|---|---|---|
| SoC = RTL8763E (`RE_SOC_IDENTITY…:23-24`) | Vendor page is titled "RTL8763E Series"; our SKUs `RTL8763E/O/EWE` appear verbatim in S1/S2 | **AGREE** (now vendor-corroborated) |
| CPU = ARMv7-M **or** ARMv8-M Mainline (`:21`, table row 8) | **ARMv8-M Mainline** | **AGREE — and the ARMv7-M branch is now eliminated** |
| M0/M0+ excluded (`:21`, row 9) | Vendor says ARMv8-M | **AGREE** |
| M4 vs M33 **unresolved** (`:22`, §8.4, row 11) | **Resolved: not M4F; CM33-like ARMv8-M Mainline** | **SUPERSEDED** by vendor doc |
| No FPU instructions used, soft-float build (§8.3, row 10) | RTL8763E has no FPU in silicon | **AGREE — and upgraded from "build doesn't use it" to "the part has none"** |
| TrustZone listed as an "M23/M33 marker" that is unobservable (§8.4) | Vendor says RTL8763E has **no** TrustZone | **CONTRADICTS the marker logic.** The repo treated TZ-absence as merely "consistent with a non-TZ build, does not prove the core lacks TrustZone". The vendor says the silicon lacks it. The *inference method* is now moot, though the conclusion it reached (no TZ build) is correct. |
| Cache "not observable offline" (§8.4) | No cache documented for RTL8763E | **AGREE (no conflict)** |

### Repo text that is now known to be WRONG and should be corrected

1. `docs/FIRMWARE_MAP.md:4` — "**Chipset:** Realtek RTL8763E / RTL8773E (ARM Cortex-M4F)"
   → wrong core. Should be "CM33-like ARMv8-M Mainline (Realtek Real-M300), 100 MHz, no FPU".
2. `diagrams/architecture.d2:73` — `"Realtek RTL8763E\nARM Cortex-M4F\n160 MHz · BLE 5.3"`
   → both the core **and** the clock are wrong. 160 MHz is `RTL8773D`/`RTL8773DO`.
3. `diagrams/firmware_mindmap.md:3-7` — "Realtek RTL8763E → ARM Cortex-M4F @ 160 MHz"
   → same error. (Also present in the generated `diagrams/firmware_mindmap.html`.)
4. `AUDIT.md:12` — "Chip: Realtek RTL8773E (ARM Cortex-M33)"
   → right core family by accident, **wrong part number** (should be RTL8763E for the app
   image; RTL8773E only for boot/patch — already established in the evidence ledger).
5. `AGENTS.md:19` — "exact CPU core (Cortex-M4 vs M33) unresolved"
   → now resolved (M33-class / CM33-like, no FPU, no TrustZone).
6. `docs/RE_SOC_IDENTITY_OFFLINE_2026-09-29.md` §9.1 item (1) — "SoC datasheet / vendor part
   page for RTL8763E (single authoritative lookup)" is marked as the missing input.
   **This document is that input.** §8.4 and table row 11 can be promoted.
7. `docs/RE_EVIDENCE_LEDGER_2026-09-26.md:60-61, 98, 215` and
   `docs/RE_FIRMWARE_AUDIT_2026-09-25.md:17, 172-173, 534` — the "M4 vs M33 still
   unresolved" / "Cortex-M4F unfounded, Cortex-M33 unverified" rows can be closed out with
   a vendor-source citation.

**No firmware, source code, or protected artifact was modified. This report is the only
file added. Nothing has been staged or committed.**

---

## 6. Caveats and residual uncertainty (be honest about these)

1. **"CM33-like" ≠ "Cortex-M33".** Realtek never says the RTL8763E contains an Arm-licensed
   Cortex-M33; it says the core is "**CM33-like**" and sells it as "**Real-M300**". Realtek
   uses the same hedge elsewhere ("KM4 (Arm Cortex-M33 compatible)", Ameba D). The core is
   most likely either a licensed Cortex-M33 with the optional Security Extension and FPU
   not instantiated, or a Realtek/custom ARMv8-M Mainline implementation. **For our
   purposes (disassembly, ISA, register map) the distinction is immaterial** — the
   architectural programming model is ARMv8-M Mainline either way.
2. **Realtek's own copy-paste sloppiness is documented in this very family.** The RTL8773D
   page says "Cortex-M4F, 32-bit ARMv8M mainline processor" (self-contradictory) and
   reuses RTL8763E's "532KB MCU/DSP shared SRAM". We therefore trust the S1 comparison
   table (which has explicit part-number column headers) over per-part prose.
3. **Datasheets not read.** Realtek publishes per-SKU "MCU Datasheet" PDFs
   (e.g. `RTL8763EWM MCU Datasheet v1.3`, `RTL8763EWE/8763EWE-VP MCU Datasheet v1.1`)
   at <https://www.realmcu.com/en/Resources/Documentation/RTL8763E-Series>, but they sit
   behind a login (`"We can't preview this file. You'll have to download the file to view
   it."`). A logged-in fetch of the RTL8763EWE datasheet — the SKU our firmware names — is
   the one remaining step that could turn "CM33-like (vendor table)" into a datasheet-grade
   statement, and could also settle the cache question definitively.
4. **No FCC/OET filing, Linux/Zephyr/OpenRTOS BSP, or leaked SDK was found** that names the
   RTL8763E core. Searches for `rtl87x3e`/`RTL8763E` + `-mcpu`/`cortex`/`ARMv8` in GitHub and
   the open-source BSPs returned nothing. `tavily_research` was unavailable (keyless tier
   is Search/Extract only), so coverage is broad-but-shallow rather than exhaustive.
5. **One low-trust contradiction exists and is dismissed:** a Ukrainian retail listing
   (<https://kvshop.com.ua/.../pink_8587/>) lists "Процессор: RTL8763E … Cortex M33" in a
   scraped spec block. This is a marketplace aggregation, not a datasheet, is untraceable
   to a primary source, and is most likely a mis-scraped field from a comparison table.
   It is consistent with our conclusion anyway and is not load-bearing.
6. **Do not over-read "M33" for the boot/patch images.** Our `RTL8773E` boot/patch images
   belong to the *FPU* variant of the same Real-M300 core (S4). The "no FPU" conclusion is
   about the **RTL8763E app SoC**; whether the boot blob could use VFP is a separate,
   unexamined question (our offline scan found none anywhere in the pack).

---

## 7. Practical consequences for this project

* **Disassembly target:** select an **ARMv8-M Mainline** decoder. Ghidra's
  `ARM:LE:32:Cortex` (v7-M aware) is insufficient for full coverage; prefer a
  v8-M-capable SVD/pspec. `docs/RE_SOC_IDENTITY_OFFLINE_2026-09-29.md` §9.1 item (3)
  ("a correct ARMv8-M-capable disassembler … looking for `TT`/`TTB`, `LDAP`/`STL`, or the
  v8-M `MRS` operand form") is now the right hunt — and note that finding **no** TZ
  instructions is the *expected* result, so `TT`/`TTB`/`LDAP`/`STL` absence is no longer
  diagnostic either way (those are ARMv8-M *Security Extension* encodings, and this core
  has no Security Extension).
* **What still discriminates v7-M from v8-M in a bare image** is therefore only the
  non-security ARMv8-M differences — of which there are essentially none in the
  instruction set. This explains, and now justifies, the offline doc's inability to
  separate them from the artifact alone.
* **Max clock is 100 MHz**, not 160 MHz. Any timing/perf model built on 160 MHz is wrong.
* **No TrustZone** means: no secure/non-secure split, no `SAU`/`IDAU`, no TF-M, no
  secure-image world. The RSA-2048 secure boot in the FSBL is a *ROM/bootloader* mechanism
  over the crypto engine, unrelated to TrustZone. Do not model a TrustZone attack surface.
* **No FPU in silicon** means the existing soft-float analysis is not a build artefact but a
  hardware fact; do not expect to find VFP in any future RTL8763E firmware either.
