# AGENTS.md Rewrite Plan — 2026-09-26

## Purpose

This is a deferred rewrite plan. **Do not apply it as a live `AGENTS.md` edit until the repository-layout decision is reopened.** It records the evidence-backed corrections that should be made at that time.

## Evidence-backed corrections

### Project identity

- Replace the settled “RTL8773E / Cortex-M33 / proprietary RTOS” claim with: RealSil multi-variant firmware container; exact SoC/CPU is unresolved.
- Keep UTE/Yucheng as the confirmed app routing path, but label Eastapex and other paths as unverified/alternative.
- Keep firmware hash and model as artifact identity, not as a guarantee of runtime SoC.

### Active/frozen stacks

Document all three stacks:

1. `kadran-studio-x/KadranStudio` — active WPF/C# product.
2. `kadran-studio-x/facelab-core` — existing Rust FFI core, not a separate product UI.
3. `kadran-studio-x/src` + `src-tauri` — deprecated/frozen Tauri reference; do not run or modify by default.
4. `facelab/` — separate untracked TypeScript monorepo; decision pending, not a canonical implementation.

### Tests and commands

Remove “NO TESTS CURRENTLY EXIST.” Record:

- C# xUnit project: `kadran-studio-x/KadranStudio.Tests`.
- Python stdlib parser tests: `tools/tests/`.
- Fresh C# baseline at the last validation checkpoint: 82 passed, 0 failed, 0 skipped.
- Python parser baseline: 3 passed.
- Rust crate builds, but Rust behavioral test count is zero.
- `tools/test_*.py` files are not unit tests; many are device-touching probes and must not be collected/run automatically.

### Safety

- `26 02` is never sent by PC-side tools. The official QCY app capture is the only authorized upload observation path.
- `d0ff ffd1 0x02`, `d0ff ffd1 0x11`, and DFU writes remain prohibited.
- uRPC/FAL reachability is unresolved; do not state that it is definitely watch-internal-only.
- `0x2A19` is unreliable/fake in observed sessions, but do not claim an exhaustive state matrix.
- Any live upload or handshake requires explicit user action/approval and battery/safety confirmation.

### Evidence and source-of-truth

- `docs/RE_EVIDENCE_LEDGER_2026-09-26.md` is the current confidence index.
- `docs/RE_LIVE_OFFICIAL_UPLOAD_2026-09-26.md` records the confirmed official-app capture.
- `docs/RE_ONLINE_DIAL_CAPTURE_AUDIT_2026-09-26.md` records the historical capture audit.
- `docs/RE_COMPRESSED_CORPUS_AUDIT_2026-09-26.md` records that 110 vendor artifacts are raw and zero genuine compressed files were found.
- Historical maps/plans are hypotheses unless backed by a cited artifact or source.

### Layout and sensitive paths

- Keep the current physical layout until the migration decision is reopened.
- Add `recon/snoop_sessions/`, `facelab/`, scratch binaries, and local agent settings to ignore rules before any broad staging.
- Treat `firmware/`, `backup/`, `archives/`, `recon/`, `downloaded_dials*/`, `watchfaces/`, `jadx/`, and `platform-tools/` as protected evidence/tooling.
- Treat `opencode.json` as secret-bearing; do not quote, commit, or publish its credential value. Rotate/untrack before repository publication.

## Proposed verification commands for the future rewrite

```powershell
& "C:\Program Files\dotnet\dotnet.exe" test "kadran-studio-x\KadranStudio.Tests\KadranStudio.Tests.csproj" --nologo
& ".\venv\Scripts\python.exe" -m unittest discover -s "tools\tests" -p "test_*.py" -v
cargo test --manifest-path "kadran-studio-x\facelab-core\Cargo.toml" --lib
Get-FileHash "firmware\firmware_downloaded.bin" -Algorithm SHA256
git fsck --full --no-reflogs
```

## Application gate

Apply the rewrite only after:

- the user explicitly reopens layout/agent-rule maintenance,
- the current evidence ledger is reviewed,
- the credential issue is handled,
- and the live/protocol unknowns are recorded.
