# Firmware And App Integration Roadmap

## Reader And Action

This document is for contributors doing reverse engineering or integrating firmware discoveries into FaceLab. After reading it, they should be able to choose the next experiment, know what evidence is needed, and avoid unsafe device operations.

## Safety Baseline

Firmware research must default to non-destructive analysis.

Never send known dangerous BLE commands from tools or UI:

| Command | Risk |
|---|---|
| `d0ff ffd1 0x02` | Factory reset. |
| `d0ff ffd1 0x11` | Disconnect/kick. |
| `26 02` | Starts OTA path and can reset the watch depending on state. |

Normal FaceLab Studio must not expose raw command sending. Raw protocol work belongs in Lab Mode with warnings, whitelists, logs, and explicit evidence capture.

## Current Ground Truth

| Area | Status |
|---|---|
| Firmware identity | QCY Watch GTS firmware RH303LDV002985 is downloaded and mapped. |
| Platform | Realtek RTL8773E with UTE/Yucheng SDK behavior. |
| Watchface upload | Works, but upload is write-only. |
| Watchface animation | Type 17 background animation is verified, but practical timing is slow. |
| Music control | AVRCP-style play/pause, next, and previous state machine is mapped in firmware. |
| Music background replacement | No safe no-firmware path found. Cover-art strings appear dormant or library-level. |
| uRPC | Current evidence says watch-internal only, not directly reachable over BLE. This still needs a careful negative-proof audit. |
| Battery | Standard GATT battery read is not trustworthy. |

## Integration Principle

Only promote a firmware finding into FaceLab when it passes all three gates:

1. Static evidence exists in firmware, APK, or logs.
2. A low-risk watch experiment verifies the behavior.
3. The app can expose it without encouraging unsafe commands or unsupported expectations.

If a finding has only static evidence, it belongs in Lab Mode or docs, not normal user UI.

## Research Tracks

### Track A: Watchface Engine

Goal: turn known binary-format behavior into reliable FaceLab compiler and validator rules.

Questions:

- Which element types are fully supported on this watch?
- Which frame counts are accepted per type?
- Which animation timings are honored, clamped, or ignored?
- What file-size threshold is safe for BLE upload?
- Are there element types that crash or soft-lock the UI if malformed?

Evidence to collect:

- Generated `.bin`.
- Validator output.
- BLE upload log.
- Watch photo or video.
- Result classification: works, renders wrong, upload fails, unsafe, inconclusive.

FaceLab integration:

- Compiler rules.
- Element palette.
- Type-specific inspector fields.
- Animation warnings.
- Size budget meter.

### Track B: BLE Deploy

Goal: make deploy boring, safe, and recoverable.

Questions:

- What exact handshake is required before upload?
- Which notifications indicate sector ACK, finish ACK, and applied state?
- Can interrupted upload be safely retried?
- Does phone Bluetooth pairing interfere with PC discovery every time?
- Can real battery or firmware version be read through a proprietary channel?

Evidence to collect:

- Full BLE transcript.
- MTU and chunk size.
- Timing between writes.
- Disconnect/retry behavior.
- Known-safe command whitelist.

FaceLab integration:

- Device scan and connect panel.
- Upload progress.
- Safe retry guidance.
- Command whitelist.
- Deploy report saved with each attempt.

### Track C: Firmware Map And Symbols

Goal: keep the firmware map useful for app features, not just reverse-engineering notes.

Questions:

- Which firmware functions correspond to watchface load, render, and apply?
- Which UI events fire after a watchface upload?
- Which firmware paths read LittleFS/system parameters?
- Can firmware constants explain animation timing limits?
- Are resource sections signed or checksummed in a way that blocks patching?

Evidence to collect:

- Ghidra function notes.
- Cross-reference summaries.
- Capstone scripts with reproducible output.
- Firmware offset, hypothesis, and confidence level.

FaceLab integration:

- Validator explanations.
- Firmware-aware warnings.
- Research viewer for advanced users.
- No firmware patch UI until boot/recovery risk is understood.

### Track D: LittleFS And Resource Data

Goal: determine whether any user-modifiable resources exist outside full firmware flashing.

Questions:

- Is the LittleFS image compressed, encrypted, or plain?
- Can system parameters be extracted and modified safely?
- Are built-in UI assets addressable by file name or only packed resources?
- Is there a separate resource update path that is safer than firmware patching?

Evidence to collect:

- File listing if extraction succeeds.
- Checksums before and after modification.
- Proof that the watch accepts or rejects resource-only changes.

FaceLab integration:

- Read-only LittleFS viewer first.
- Resource explorer in Lab Mode.
- No write support until recovery strategy exists.

### Track E: Music And AVRCP

Goal: decide which music features FaceLab can realistically expose.

Known static map:

- UI dispatch handles track info and media commands.
- State setter maps internal IDs to play/pause, next, and previous behavior.
- Cover-art related strings exist, but direct active references were not found in the known UI path.

Questions:

- Can a watchface tap region trigger music commands, or are commands only from app/internal UI?
- Can FaceLab create a music-control-like watchface panel with safe commands?
- Is track info ever exposed to the watchface engine?
- Are cover-art functions dormant, library-only, or reachable through another path?

Evidence to collect:

- Phone-side APK mapping from media controls to BLE writes.
- BLE snoop while using official music controls.
- Watch experiment with any candidate tap/action region.
- Ghidra xrefs from media command handlers to UI event dispatch.

FaceLab integration:

- Music-control widgets only if confirmed.
- Otherwise, provide visual-only templates and document the limitation.

### Track F: uRPC Access Audit

Goal: verify whether uRPC is truly unreachable from BLE and avoid chasing a false route.

Current belief:

uRPC appears watch-internal and separate from the Yucheng/UTE BLE OTA and watchface protocol planes.

Questions:

- Does the companion APK ever send uRPC-like frames over BLE?
- Are uRPC service IDs visible only in internal firmware code?
- Is there any GATT characteristic that routes to a generic uRPC dispatcher?
- Can logs prove the official app reaches FAL/shell-like services, or only normal UTE commands?

Evidence to collect:

- APK string and protocol search.
- BLE snoop of official app actions.
- Firmware dispatcher xrefs.
- Negative findings with exact search scope.

FaceLab integration:

- If unreachable, document it and keep uRPC out of UI.
- If a safe route is found, expose only read-only discovery first.

## Watch Validation Protocol

Every watch experiment should record:

| Field | Meaning |
|---|---|
| Experiment ID | Short stable name. |
| Firmware version | Watch firmware under test. |
| Input artifact | Watchface, command script, or log source. |
| Expected result | What should happen. |
| Safety classification | Low, medium, high, or blocked. |
| Commands sent | Exact BLE writes, excluding secrets. |
| Observed result | Watch behavior, app behavior, logs. |
| Evidence | Photo, video, transcript, generated files. |
| Conclusion | Confirmed, rejected, or inconclusive. |
| FaceLab action | Add feature, add warning, keep researching, or do not expose. |

## App Integration Backlog

| Feature | Source of truth needed | UI destination |
|---|---|---|
| Static watchface compiler | Known-good binary round-trip | Normal editor |
| Type 17 animation | More timing tests | Normal editor with warning |
| Size budget meter | Upload threshold tests | Normal editor |
| Safe BLE deploy | Safe command whitelist and retry behavior | Normal editor |
| Local watchface browser | Parser reliability | Normal editor |
| Firmware section viewer | Stable firmware map | Lab Mode |
| LittleFS viewer | Extraction proof | Lab Mode |
| Music control widgets | Tap/action path verified | Normal editor or Lab Mode |
| uRPC explorer | Proof of safe BLE route | Lab Mode only |
| Firmware patcher | Recovery path and signature/checksum proof | Blocked for now |

## Near-Term Plan

1. Consolidate UI and docs around FaceLab naming.
2. Build the validator rules that are already proven.
3. Re-run animation timing tests with small artifacts.
4. Capture official-app BLE snoop for music controls and watchface upload.
5. Audit APK and firmware dispatch for uRPC-like BLE routing.
6. Try LittleFS extraction as read-only.
7. Promote only verified behaviors into FaceLab Studio.

## Reader Test

A new reverse-engineering contributor should now know:

- Which areas are proven and which are hypotheses.
- How to run watch experiments without mixing them with unsafe firmware patching.
- What evidence is required before FaceLab exposes a feature.
- Why uRPC is still a research question, not an app feature.
- Where each class of finding belongs in the product.

