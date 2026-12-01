# FaceLab UI Strategy

## Reader And Action

This document is for contributors designing or implementing the FaceLab Studio user interface. After reading it, they should be able to build the next UI slice without guessing what kind of editor FaceLab is supposed to become.

## Product Position

FaceLab is not a generic smartwatch theme toy. It is a safe, device-aware watchface lab for the QCY Watch GTS and closely related UTE/Yucheng watches.

The editor should feel closer to a technical creative tool than a marketing app:

- Visual enough for non-technical watchface designers.
- Precise enough for reverse engineers and format authors.
- Safe enough that deploy and firmware-adjacent features do not invite accidental damage.
- Honest about what the watch can and cannot do.

The public product language should use these names:

| Name | Meaning |
|---|---|
| FaceLab | The overall toolkit and project identity. |
| FaceLab Core | The parser, compiler, validator, renderer, and device-format logic. |
| FaceLab API | The stable programmatic surface used by the desktop app, CLI, and future tools. |
| FaceLab Studio | The desktop visual editor. |

The current WPF application can remain the first FaceLab Studio implementation while the core and API are kept UI-independent.

## Design References

### TBUIWFTool

TBUI is the closest reference for FaceLab's technical workflow. Its useful ideas are:

- Local watchface browser with fast preview.
- Frame/resource browser with import and replacement operations.
- Element editor with position, size, alignment, frame IDs, and region/tap settings.
- Known-error checks that can block unsafe saves unless the user explicitly forces them.
- Alpha/transparency diagnostics.
- Clock hand generator with rotation-point editing.
- Recent file/path lists for fast repeat work.

FaceLab should borrow the workflow, not the visual density wholesale. TBUI is powerful but can feel like an engineer's bench. FaceLab should expose the same control with clearer grouping and stronger validation.

### Samsung Watch Face Studio

The important idea is not Wear OS compatibility. It is the authoring posture:

- A layered design surface.
- Preview and test modes.
- Analyzer-style warnings before export.
- Device-aware constraints.

FaceLab needs the same discipline for QCY-specific constraints.

### Facer Creator

Facer gives FaceLab the Time Machine idea: preview the watchface at different times, dates, battery levels, and activity values without needing the watch connected.

FaceLab should adapt that into a compact simulation strip:

- Time scrubber.
- Date selector.
- Battery slider.
- Steps, heart rate, weather, and temperature fields.
- Animation preview controls.

### Pujie

Pujie is useful for interaction and state thinking:

- Tap targets.
- Multiple watch states.
- Animated transitions.
- Reusable element libraries.

FaceLab should only expose tap actions or state transitions that the QCY format and firmware behavior can actually support.

### Amazfit And Garmin Tools

Amazfit editors show the value of model selection, live preview, and export-to-companion flows. Garmin's guidance is useful for validator rules: screen shape, color limits, power behavior, and relative layout discipline.

## QCY Constraints That Shape The UI

The UI must be designed around known QCY Watch GTS facts:

| Constraint | UI response |
|---|---|
| Display is 240x280 | Canvas defaults to 240x280 and all templates are generated for that size. |
| Watchface upload is write-only | Do not imply the app can read back the installed face from the watch. |
| Full-screen RGB565 frames are large | Always show size budget and estimated upload cost. |
| Type 17 animation works but is effectively slow | Label GIF import as frame-based low-FPS animation, not smooth video. |
| GATT battery is unreliable | Treat real battery as a research feature, not a normal GATT read. |
| Some BLE commands are dangerous | Deploy UI must use a whitelist and never expose dangerous commands in casual controls. |
| Firmware patching is high risk | Firmware tools must live behind a research/lab mode, separated from normal watchface creation. |

## Main Workspace

FaceLab Studio should use a dense but readable production-tool layout:

```text
Top command bar
New / Open / Save / Build / Validate / Deploy / Device / Lab Mode

Left sidebar
Project tree
Layers
Assets
Frames
Templates

Center
240x280 canvas
Zoom, pan, grid, safe area, selected handles
Design / Preview switch

Right inspector
Selected element properties
Frame mapping
Data source
Animation settings
Tap/region settings when supported

Bottom panel
Problems
Build log
Size budget
BLE deploy status
Evidence notes
```

The first screen should be the editor, not a landing page. If no project is open, show recent projects and templates in the same workspace shell.

## Core Interaction Model

### Canvas

The canvas is the center of truth. It should support:

- 1:1 view.
- Zoom and pan.
- Snap-to-pixel grid.
- Optional center lines and safe-area guides.
- Drag/drop from assets and templates.
- Selection handles for move and resize.
- Keyboard nudging by one pixel.
- Preview mode that hides editing chrome.

### Layers

Layers should map to real watchface elements, not arbitrary design-only groups unless the compiler can flatten them safely.

Each layer row should show:

- Visibility in editor.
- Element type.
- Type ID or semantic name.
- Frame count.
- Position summary.
- Warning badge if the validator has concerns.

### Inspector

The inspector should be strict and format-aware:

- Pixel position and size.
- Type-specific fields.
- Frame ID mapping.
- Animation time and frame count.
- Data source for dynamic elements.
- Alignment and rotation where supported.
- Unsupported fields hidden or disabled, not merely ignored.

### Asset And Frame Browser

The resource browser is essential. It should support:

- Import PNG/JPG/GIF.
- Convert images to watch-compatible RGB565.
- Generate frame thumbnails.
- Replace frame while preserving IDs.
- Detect unused frames.
- Show alpha/transparency warnings.
- Estimate memory and upload size before build.

### Time Machine

The Time Machine should be visible but compact:

- Time and date controls.
- Battery, steps, heart rate, temperature, and weather simulation.
- Animation play/pause and frame stepping.
- Scenario presets such as "low battery", "midnight", "charging", and "high step count".

## Validation Philosophy

FaceLab should validate continuously, not only at export.

Problems should be grouped by severity:

| Severity | Meaning |
|---|---|
| Blocker | Build or deploy should not continue. |
| Risk | Build can continue, but the watch may render incorrectly or upload may fail. |
| Hint | Design-quality or cleanup suggestion. |

Initial validator rules:

- Entry order must be valid.
- Canvas size must match the target watch.
- RGB565 conversion must be deterministic.
- Frame count must match the selected element type.
- File size must stay within the safe budget.
- Animation settings must warn when the requested timing exceeds verified behavior.
- Full-screen GIF imports must warn about size and low effective frame rate.
- Dangerous deploy paths must be blocked from normal UI.

## Framework Recommendation

The current WPF app is a reasonable Windows-first MVP. It should not be discarded just because the project is open source.

The better long-term architecture is:

```text
FaceLab Core
  format parsing
  compiling
  rendering
  validation
  conversion

FaceLab API
  stable commands
  project schema
  CLI
  app integration boundary

FaceLab Studio
  WPF MVP now
  possible Avalonia UI later
```

Why this direction:

- WPF is good for the first Windows release and current BLE workflow.
- Avalonia is the best future cross-platform option because it keeps C# and XAML-style development close to WPF.
- Tauri is attractive if the team wants web UI and Rust-first development, but this repo already froze the older Tauri path.
- Electron would make UI hiring and plugin ecosystems easier, but it adds a large runtime and does not help the device-specific core.

The UI should depend on FaceLab API, not directly on ad-hoc compiler or BLE internals. That is what keeps a future Avalonia, CLI, or web viewer possible.

## MVP Slices

1. Project shell and docs alignment.
2. 240x280 canvas with zoom, grid, and layer selection.
3. Asset import and RGB565 frame preview.
4. Static background build and validator.
5. Digital time/date element editing.
6. Type 17 animation import with warnings.
7. Time Machine simulation.
8. BLE deploy panel with safe command whitelist.
9. Local watchface browser and resource import.
10. Lab mode for firmware-derived experiments.

## Reader Test

A new contributor should now know:

- FaceLab is QCY-aware, not generic.
- The UI should be a technical editor with strong validation.
- TBUI is the workflow reference, while Facer and Samsung inspire preview/analyzer behavior.
- WPF remains acceptable for MVP as long as FaceLab Core and API stay UI-independent.
- The first implementation slices should prioritize canvas, assets, validator, and safe deploy.

