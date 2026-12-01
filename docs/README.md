# Operation GTS Documentation

Central knowledge base for **Operation GTS** (QCY Watch GTS / `WA22GTSA`).

## Core References (Start Here)

| Document | Purpose |
|---|---|
| [HARDWARE_AND_PROTOCOL.md](HARDWARE_AND_PROTOCOL.md) | **Single source of truth** for hardware (`RTL8763E`), GATT surface, safe read-only commands (`A1`, `A2`, `26 01`, `26 05`, `33F1`/`34F1`), upload framing, and prohibited commands. |
| [WATCHFACE_FORMAT.md](WATCHFACE_FORMAT.md) | **Single source of truth** for `.bin` header/entry binary layout, APK `ConfigType.java` table, 14-frame contracts, and live-verified constraints. |
| [../README.md](../README.md) | Repository overview, directory structure, CLI usage, and test commands. |
| [../AGENTS.md](../AGENTS.md) | Operational rules, safety gates, and development workflow. |
| [../SPEC.md](../SPEC.md) | Product vision, CLI/watchface toolkit scope, and Flutter Android app roadmap. |

## Supporting Topic Notes

| Document | Notes |
|---|---|
| [READ_BEFORE_START.md](READ_BEFORE_START.md) | Historical onboarding quick-reference (prefer `HARDWARE_AND_PROTOCOL.md` for latest verified facts). |
| [WATCHFACE_DESIGN_GUIDE.md](WATCHFACE_DESIGN_GUIDE.md) | Visual design conventions and asset tips. |
| [ANIMATION_TEST_RESULTS.md](ANIMATION_TEST_RESULTS.md) | Type 17 multi-frame background animation test findings. |
| [FIRMWARE_MAP.md](FIRMWARE_MAP.md) / [FIRMWARE_MAP.html](FIRMWARE_MAP.html) | Firmware section analysis and disassembly notes. |
| [QCY_APP_SNOOPING_PLAYBOOK_2026-06-08.md](QCY_APP_SNOOPING_PLAYBOOK_2026-06-08.md) | Android Bluetooth HCI snoop capture workflow. |
| [OFFICIAL_WATCHFACE_ENTRY_MAPPING.md](OFFICIAL_WATCHFACE_ENTRY_MAPPING.md) | Earlier corpus overlay study *(see correction banner: `0x13`=HR, `0x19`=Steps)*. |
| [FIRMWARE_WATCHFACE_TYPE_EVIDENCE.md](FIRMWARE_WATCHFACE_TYPE_EVIDENCE.md) | Firmware Capstone scan *(see correction banner: `0x13`=HR, `0x19`=Steps)*. |

## Subdirectories

- `docs/evidence/` — 56 dated reverse-engineering reports (`RE_*.md`) and the updated [RE_EVIDENCE_LEDGER_2026-09-26.md](evidence/RE_EVIDENCE_LEDGER_2026-09-26.md).
- `docs/plans/` — Implementation plans (historical and active).
- `docs/archive/` — Superseded root plans (`PLAN.md`, `AUDIT.md`), deprecated Studio UI design docs, and early progress logs.
