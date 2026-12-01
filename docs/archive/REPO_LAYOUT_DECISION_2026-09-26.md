# Repository Layout Decision — 2026-09-26

## Decision

**Keep the current physical repository layout unchanged for now.**

No directories, files, scripts, captures, binaries, or legacy stacks will be moved, renamed, merged, or deleted during the current reverse-engineering and product work. The repository is intentionally frozen at the current shape until the active work is complete.

This is a temporary workflow decision, not an endorsement of the current layout.

## Current baseline

- Git HEAD at decision time: `ad51b83 fix: harden live capture collection`
- Active implementation: `kadran-studio-x/KadranStudio` (WPF/C#/.NET)
- Active tests: `kadran-studio-x/KadranStudio.Tests`
- Existing Rust FFI core: `kadran-studio-x/facelab-core`
- Deprecated Tauri/React stack: `kadran-studio-x/src` and `kadran-studio-x/src-tauri`
- Separate untracked TypeScript monorepo: `facelab/`
- Python tools/scripts: root-level `tools/` and `scripts/`
- Protected evidence: `firmware/`, `backup/`, `archives/`, `recon/`, `downloaded_dials*/`, `watchfaces/`, `jadx/`, `platform-tools/`
- Existing untracked files/directories remain untracked and unstaged; no blanket `git add .` is allowed.

## Deferred target layout (for later)

When all active work is finished, revisit this target:

```text
apps/                       active product stacks
archive/                     deprecated Tauri and frozen legacy material
research/                    protected firmware, APK, captures, corpora, notes
python/                      repaired Python tools/scripts/tests
docs/                        layout, evidence, firmware, BLE, format, UI, plans
artifacts/ or generated/     ignored build/render/cache output
third_party/                 bundled external tooling, if explicitly approved
```

The active WPF app, tests, and Rust core should eventually move together so their relative FFI/project references remain valid. Python `tools/` and `scripts/` must not move until their path/import dependencies are repaired.

## Known cleanup work deferred

1. Rotate/untrack the plaintext credential currently present in `opencode.json`; do not quote or copy the value into any report.
2. Apply the deferred `docs/AGENTS_REWRITE_PLAN_2026-09-26.md` after the layout decision is reopened. It records the evidence-backed corrections for tests, SoC, uRPC, battery, Tauri, safety, and build commands.
3. Mark `AUDIT.md` and `PLAN.md` as historical/superseded rather than deleting them immediately.
4. Decide whether `facelab/` becomes a long-term TypeScript core, a frozen reference, or an ignored external tree.
5. Remove the duplicate `kadran_studio_x_plan_en_parts/` only after a full byte-level comparison with `kadran-studio-x/plans/`.
6. Repair Python path resolution before moving any script tree.
7. Rewrite capture/firmware path citations before moving protected evidence directories.
8. Remove generated build/cache artifacts only after a clean baseline and hash verification.

## Safety constraints for the deferred migration

- Never run a blanket `git add .`.
- Never move or rewrite `firmware/`, `backup/`, `archives/`, `recon/snoop_sessions/`, `downloaded_dials*/`, `watchfaces/`, or `jadx/` without a manifest and hash check.
- Never send `26 02` from PC-side tools; the official phone app capture is the only authorized upload observation path.
- Do not run `tools/test_*.py` as automated tests; many are device-touching probes.
- Do not modify the deprecated Tauri stack during active work.
- Verify the Rust DLL copy target and WPF project references after any future app move.
- Re-run the C# and Python regression suites from the new paths before declaring a migration complete.

## Reopen criteria

Reopen the layout migration only when:

- the current WPF/product work is complete,
- the remaining live/unknown protocol questions are recorded,
- a clean baseline test/hash report exists,
- and the user explicitly approves a migration phase.

This document preserves the rationale and the proposed future layout without changing the current working tree.
