# Kadran Studio X — UI Inspirations

*Generated: 2026-06-07*

Design references gathered from TBUI tool (XDA) and other watchface editors for the Kadran Studio X visual watchface designer.

---

## 1. TBUI Tool (XDA)

**Source:** XDA thread for DT Watch 11 Pro / TBUI tool by vxsw

TBUI is the closest match to Kadran Studio X's goals — a desktop GUI for editing watchface `.bin` files. Key design elements:

### 1.1 Tab-Based Navigation

Four main tabs at the top:
- **Editor** — the main watchface editing workspace
- **Local Browser** — browse local watchface files
- **Web Browser** — browse / download community watchfaces
- **Utilities** — auxiliary tools

### 1.2 UI Editor Layout (the "Verstak")

The main editor (called "verstak" — Russian for "workbench/bench"):

```
┌─────────────────────────────────────────────────────┐
│ [UI] [Resources] [Tab...]                            │
├──────────┬──────────────────────────────────────────┤
│ Elements │  Workbench (preview canvas)               │
│  ─────── │                                           │
│  ▶ Items │  360×360 watch preview                    │
│  ├─ 176  │                                          │
│  ├─ 221  │  (scalable, zoomable)                    │
│  ├─ 222  │                                          │
│  │       │  Region overlays shown                    │
│  └─ ...  │                                          │
│          │                                           │
│  ▶ Regions│                                         │
│  ├─ R1   │                                          │
│  └─ R2   │                                          │
│          │                                           │
│  [Filter]│  [Background: Black│White│Custom]         │
└──────────┴──────────────────────────────────────────┘
```

**Key elements:**
- **Left panel:** Tree/list of UI elements grouped by type (Items, Regions)
- **Right panel:** Workbench canvas showing the watchface preview
- **Element filter** at bottom-left for quick searching
- **Background selector** — lets you change the preview background without affecting the actual watchface data

### 1.3 Element List

Each element shows:
- Element ID / index
- Element type (image, text, progress, etc.)
- Expandable to show sub-items
- Click to select → properties appear in config panel

### 1.4 Region System

Regions group elements together for positioning/scaling purposes. Each region has:
- Position (x, y)
- Size (width, height)
- Name/label
- Highlight toggle in preview

### 1.5 Frame Editor (for Resources tab)

```
┌──────────────────────────────────────────────┐
│ View: [RGBA ●] [RGB] [Alpha]                 │
├──────────────────────────────────────────────┤
│                                              │
│  ┌──────┐ ┌──────┐ ┌──────▌                 │
│  │ img1 │ │ img2 │ │ img3 │  ...            │
│  │      │ │      │ │      │                  │
│  │ [G]  │ │ [S]  │ │      │                  │
│  └──────┘ └──────┘ └──────▘                 │
│                                              │
│  Colored borders:                            │
│    Green  = selected                          │
│    Red    = part of a group                  │
│    Blue   = hovered                           │
│                                              │
│  Clipboard: [Copy] [Paste]                   │
└──────────────────────────────────────────────┘
```

**Features:**
- RGBA / RGB / Alpha channel view modes
- Frame list with thumbnail previews
- Colored border indicators (green=selected, red=group, blue=hover)
- Clipboard copy/paste for frames

### 1.6 Frame / Char Set Concepts

- **Frame:** A single image frame (PNG-like, can be any dimension)
- **Char Set:** A font character set (mapped characters → glyph frames)

### 1.7 Device Compatibility

- Device selector dropdown at the top
- Changing device filters which elements/formats are available
- Prevents creating incompatible watchfaces

---

## 2. Application to Kadran Studio X

### Proposed Layout

```
┌────────────────────────────────────────────────────────┐
│ [New] [Open] [Save] [Export .bin] [Deploy via BLE]     │
├────────────────────────────────────────────────────────┤
│  ┌──────────┐ ┌──────────────────┐ ┌──────────────┐   │
│  │Catalog   │ │ Canvas           │ │ Properties   │   │
│  │────────  │ │                  │ │ ──────────── │   │
│  │ClockHands│ │ 360×360 preview  │ │ X: ____      │   │
│  │Digital   │ │                  │ │ Y: ____      │   │
│  │Progress  │ │ zoom/pan         │ │ W: ____      │   │
│  │Animation │ │                  │ │ H: ____      │   │
│  │Images    │ │ grid toggle      │ │ Rotation: __ │   │
│  │Complic.  │ │                  │ │ Opacity: ___ │   │
│  │          │ │                  │ │ Font: ______ │   │
│  │ [Drag to │ │                  │ │ Color: ____  │   │
│  │  canvas] │ │                  │ │ Data src: __ │   │
│  └──────────┘ └──────────────────┘ └──────────────┘   │
├────────────────────────────────────────────────────────┤
│  Layers: [BG] [Hands] [Date] [Anim] [+] [▲] [▼] [🗑]   │
│  Timing:  frame_count=[4] animation_time=[500]ms      │
└────────────────────────────────────────────────────────┘
```

### Key TBUI Borrows

| TBUI Feature | Kadran Equivalent |
|---|---|
| Element catalog (clock hands, digital data, etc.) | Toolbox/catalog panel with drag-to-canvas |
| Layer/element list | Layer panel with reorder, visibility toggle |
| Per-element properties panel | Property panel (position, size, font, color, data binding) |
| Live preview canvas | 360×360 watch preview with zoom/pan |
| Background selector | Preview mode context (none in exported .bin) |
| Device compatibility filter | Future phase — filter by firmware version |
| Frame editor | Animation frame timeline / sprite sheet view |
| Region system | Grouping / container elements |
| Filter | Element search/filter in layer panel |

### Unique Kadran Features (not in TBUI)

| Feature | Reason |
|---|---|
| Complication editor | Configure data source, format, visual style for battery/steps/HR |
| Data binding UI | Map elements to watch data sources |
| Undo/Redo | Essential UX for design tool |
| Preview mode toggle | Design mode vs clean watch render |
| Watch-frame simulation | Render inside hardware mockup |
| Welcome screen | Quick-start guide, templates, recent projects |
| BLE deploy | Upload directly to watch |
| Compile to .bin | Binary compiler integrated into Save/Export |
| Project file (.kadran) | JSON-based project persistence |

---

## 3. Other References

- **dipcore/unpack_clock_res** (DT Watch 11 Pro): Python struct parser, no GUI
- **fbiego/esp32-lvgl-watchface**: ESP32 renderer with `0xFD = Animation` type, no GUI
- **dawft / MO YOUNG / Da Fit**: Mobile companion app, `animationFrames` param in protocol
- **Realtek Pack Tool / MPPG**: CLI image packer only (root image generation)
