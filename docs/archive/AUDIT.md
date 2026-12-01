> [!WARNING]
> **ARCHIVED / SUPERSEDED (2026-11-22):** Historical pre-cleanup audit snapshot (WPF/Tauri stacks have since been removed and the repository restructured). Use [README.md](../../README.md) and [AGENTS.md](../../AGENTS.md) instead.

# AUDIT.md — Operation GTS

*Generated: 2026-06-07 · Auto-produced for agent handoff*

---

## 1. Project Summary

**Operation GTS** is a reverse-engineering and tooling project for the **QCY Watch GTS (WA22GTSA)** smartwatch. It covers firmware analysis, BLE protocol research, custom watchface design/upload, and a companion desktop app (**Kadran Studio X**) for designing and deploying watchfaces.

**Hardware target:**
- Chip: Realtek RTL8773E (ARM Cortex-M33)
- OS: Realtek proprietary RTOS
- SDK: UTE / Yucheng (NOT Eastapex — see AGENTS.md)
- Firmware: `RH303LDV002985` (~1.7 MB)
- BLE MAC: `78:02:B7:E1:28:10`

---

## 2. Repository Structure

```
Operation GTS/
├── AGENTS.md                  # Operational rules & dangerous-command warnings
├── PLAN.md                    # Master plan (v4), milestone tracker
├── _build/                    # Build artifacts (gitignored)
├── archives/                  # Zipped originals (bugreports, firmware, tools)
├── backup/                    # Original firmware backup
├── designs/                   # Hand-crafted .bin watchface designs
├── designssweep/              # Systematic OOB address-space sweep (.bin files)
├── diagrams/                  # D2 diagrams + SVG renders + firmware mindmap
├── docs/                      # Project documentation (5 files)
├── downloaded_dials/          # Community watchfaces (.bin)
├── downloaded_dials_extracted/# Extracted watchface assets (PNG, JSON, etc.)
├── firmware/                  # Raw & decoded firmware images
├── firmware_extract/          # Firmware sections split by offset (21 files)
├── images/                    # Screenshots, grids, previews
├── jadx/                      # JADX decompiler + output (companion APK analysis)
├── kadran_projects/           # Timestamped Kadran Studio project saves
├── kadran_studio_x_plan_en_parts/ # Design plan docs (multi-part)
├── kadran-studio-x/           # ★ Main application (WPF + deprecated Tauri)
├── logs/                      # BLE logs, script output
├── platform-tools/            # Android ADB (for watchface extraction from phone)
├── recon/                     # BLE reconnaissance data
├── research/                  # Protocol research notes
├── scripts/                   # Python utility scripts (3 files)
├── tools/                     # External tooling
├── venv/                      # Python 3.12 venv (PySide6, bleak installed)
└── watchfaces/                # Final watchface outputs
```

---

## 3. Languages & Frameworks

### Active — Kadran Studio X (WPF)
| Layer | Tech |
|-------|------|
| UI | WPF / XAML (.NET 8) |
| Language | C# |
| Project | `kadran-studio-x/KadranStudio/KadranStudio.csproj` |
| Architecture | MVVM-ish (code-behind + services) |
| Key dirs | `Controls/`, `Dialogs/`, `Models/`, `Services/`, `Themes/` |

### Deprecated — Kadran Studio X (Tauri) — DO NOT MODIFY
| Layer | Tech |
|-------|------|
| Frontend | React 18 + TypeScript + Vite + Tailwind CSS + shadcn/ui |
| Backend | Tauri 2 (Rust) |
| State | Zustand |
| Editor | Monaco Editor |
| BLE | @tauri-apps plugins |
| Location | `kadran-studio-x/src/`, `kadran-studio-x/src-tauri/` |
| Status | **Frozen** — reference only, no new work |

### Python (ad-hoc scripts)
- `scripts/gen.py` — stub (2 lines)
- `scripts/generate_premium_watchface.py` — watchface binary generator (~291 lines)
- `scripts/parse_binary.py` — binary parser

### Other
- D2 language for diagrams (`diagrams/*.d2`)
- Shell/batch scripts scattered in `tools/`, `scripts/`

---

## 4. Build / Dev / Test Commands

### Kadran Studio X (WPF — ACTIVE)

```powershell
# Build
Set-Location "kadran-studio-x/KadranStudio"
& "C:\Program Files\dotnet\dotnet.exe" build --nologo

# Run
& "C:\Program Files\dotnet\dotnet.exe" run

# dotnet is NOT in PATH — always use full path
```

### Kadran Studio X (Tauri — DEPRECATED)

```bash
cd kadran-studio-x
npm install          # one-time
npm run dev          # Vite dev server (frontend only)
npm run build        # tsc --noEmit && vite build
npm run tauri:dev    # Tauri dev (requires Rust)
npm run tauri:build  # Tauri production build
npm run typecheck    # tsc --noEmit
```

### Python scripts

```bash
# Activate venv first
venv\Scripts\activate       # Windows cmd
# or: source venv/Scripts/activate  # Git Bash

python scripts/generate_premium_watchface.py
python scripts/parse_binary.py
```

> **⚠️ No requirements.txt exists.** The venv has PySide6 and bleak installed but dependencies are untracked.

### Tests / Lint

> **⚠️ NO TESTS EXIST anywhere in the project.**
> No test files, no test framework config, no CI/CD pipeline.
> No ESLint, no Prettier (beyond .prettierrc in Tauri), no .NET analyzers configured.

---

## 5. External Dependencies

### WPF (.NET)
- Check `KadranStudio.csproj` for NuGet package references

### Tauri (deprecated)
- `@tauri-apps/api` 2.1.1, `@tauri-apps/cli` 2.1.0
- `@tauri-apps/plugin-dialog`, `-fs`, `-opener`, `-store`
- React 18, Tailwind CSS, Zustand, Monaco Editor, Radix UI, lucide-react

### Python (in venv, untracked)
- `bleak` — async BLE library
- `PySide6` — Qt6 for Python (full suite including designer, linguist)
- `shiboken6` — PySide6 binding generator

### External tools (bundled)
- `platform-tools/` — Android ADB
- `jadx/` — APK decompiler (Java-based)
- `_build/` — build tool cache

---

## 6. Data Flow

```
┌─────────────────────────────────────────────────────────┐
│  Kadran Studio X (WPF)                                  │
│  ┌──────────┐  ┌────────────┐  ┌─────────────────────┐ │
│  │ Designer │→ │ Compiler   │→ │ BLE Deploy / ADB    │ │
│  │  (XAML)  │  │ (.bin gen) │  │  (watchface upload) │ │
│  └──────────┘  └────────────┘  └─────────────────────┘ │
└─────────────────────────────────────────────────────────┘
                         ↓ BLE
┌─────────────────────────────────────────────────────────┐
│  QCY Watch GTS                                          │
│  RTL8773E · UTE SDK · LittleFS · Custom GUI engine     │
└─────────────────────────────────────────────────────────┘

Reverse engineering flow:
  firmware/*.bin → firmware_extract/sections → Ghidra → docs/
  APK (jadx) → BLE protocol docs → scripts/
  BLE snoop logs → recon/ → protocol mapping
```

---

## 7. Risky Areas

| Area | Risk | Detail |
|------|------|--------|
| **Dangerous BLE commands** | 🔴 CRITICAL | `d0ff ffd1 0x02` = factory reset, `0x11` = disconnect, `26 02` = OTA start (can wipe) |
| **Battery reading** | 🟡 Misleading | GATT 0x2A19 always returns 100% — firmware lies |
| **uRPC assumption** | 🟡 Architectural | uRPC only works watch-internally, NOT over BLE |
| **SDK mismatch** | 🟡 Confusion | APK bundles Eastapex SDK but watch uses UTE/Yucheng |
| **Tauri vs WPF** | 🟡 Onboarding | Two codebases exist; only WPF is active |
| **Watchface upload** | 🟡 Irreversible | Upload is write-only; no readback from watch |
| **Snoop logging** | 🟡 Fragile | Resets on every BT stack restart; set only while BT is up |

---

## 8. Technical Debt

1. **No tests anywhere** — zero unit, integration, or E2E tests
2. **No requirements.txt** — Python deps exist only in venv, not version-controlled
3. **Deprecated Tauri code still in repo** — ~60+ files of dead code that could confuse agents
4. **No CI/CD** — no GitHub Actions, no automated checks
5. **No linting enforcement** — no ESLint/Prettier for JS/TS, no StyleCop/dotnet format for C#
6. **Untracked binary artifacts** — large .bin files in repo (designs, firmware, downloaded_dials)
7. **Python scripts are stubs** — `gen.py` is 2 lines, others are ad-hoc with no CLI framework
8. **No .editorconfig** — inconsistent formatting across codebases
9. **Firmware sections are raw binaries** — no structured metadata file describing offsets/sizes
10. **PLAN.md is semi-stale** — tracks milestones but may lag behind actual progress

---

## 9. Test Gaps

| Component | Test Type Needed | Priority |
|-----------|-----------------|----------|
| Watchface binary generator | Unit tests (known-good .bin comparison) | 🔴 High |
| BLE command builder | Unit tests (dangerous command rejection) | 🔴 High |
| Firmware section parser | Unit tests (offset/size validation) | 🟡 Medium |
| WPF UI services | Integration tests | 🟡 Medium |
| Watchface upload pipeline | E2E test (mock BLE) | 🟡 Medium |
| Binary asset round-trip | Smoke test (generate → parse → verify) | 🟢 Low |

---

## 10. Sensitive / Do-Not-Touch Files

| Path | Reason |
|------|--------|
| `backup/*` | Original firmware — never overwrite |
| `firmware/*.bin` | Downloaded firmware images |
| `archives/*` | Original zipped artifacts |
| `kadran-studio-x/src-tauri/` | Deprecated, reference only |
| `kadran-studio-x/src/` | Deprecated Tauri frontend, reference only |
| `jadx/` | Bundled external tool |
| `platform-tools/` | Bundled ADB |
| `venv/` | Python virtual env (regenerate, don't commit) |

---

## 11. Key Documentation Index

| File | Content |
|------|---------|
| `AGENTS.md` | Operational rules, dangerous commands, gotchas |
| `PLAN.md` | Master plan v4, milestone tracker |
| `docs/READ_BEFORE_START.md` | Project overview, MAC, comms architecture |
| `docs/FIRMWARE_MAP.md` | Flash map, section offsets, memory layout |
| `docs/KADRAN_DESIGNER.md` | Kadran designer tool spec |
| `docs/WATCHFACE_DESIGN_GUIDE.md` | Watchface design guidelines |
| `kadran-studio-x/BUILD.md` | Build instructions for Tauri version (deprecated) |
| `kadran-studio-x/README.md` | Tauri version readme (deprecated) |
| `diagrams/architecture.d2` | System architecture diagram |
| `diagrams/flash_map.d2` | Flash memory map diagram |