# FaceLab Studio UI Direction

Date: 2026-06-09

FaceLab Studio is the all-in-one Windows workbench for QCY Watch GTS watchfaces, BLE deployment, protocol research, firmware notes, and phone-cache/gallery imports. The UI should feel like a compact lab bench: dense, calm, technically explicit, and safe by default.

## Research Inputs

- skills.sh Design/UI category: useful skills include `frontend-design`, `design-taste-frontend`, `web-design-guidelines`, `extract-design-system`, and `high-end-visual-design`.
  Source: https://www.skills.sh/topic/design
- XDA HelloWatch3 Watchface Editor: strong reference for visual editing, existing-face import, x/y numeric placement, layer ordering, raw JSON tab, sensor preview, and project save/restore.
  Source: https://xdaforums.com/t/hellowatch3-watchface-editor-2-0-0.4660996/
- XDA TBUI Watch Face Tool: the exact user-liked reference. Useful patterns: file-format tag awareness, frame-id enumeration, character-set editor, tap regions/buttons, internal watchface config menu, original-face sample database, app-cache import flow, resize/conversion support, and vendor-format editing without hiding raw structure.
  Source: https://xdaforums.com/t/tbui-tbui-watch-face-tool-editor-for-one-of-the-fitcloudpro-watch-face-format.4591917/
- XDA IWF Editor / VeryFit tools: useful reference for model picker, JSON tree editor, watchface browser, widget/background/hands editing, and raw expert mode.
  Source: https://xdaforums.com/t/iwf-editor-for-milouz-idw19-veryfit-smartwatch.4754560/
- Zepp Watch Face Maker: useful reference for model/resolution setup, module-based editing, simulator data, and install confidence.
  Sources: https://docs.huami.com/docs/guides/tools/watchface/guides/create/ and https://docs.huami.com/docs/guides/tools/watchface/guides/simulator/
- nRF Connect BLE desktop/mobile pattern: scan list, GATT tree, timestamped logs, read/write/notify actions, and explicit connection state.
  Source: https://devzone.nordicsemi.com/cfs-file/__key/support-attachments/beef5d1b77644c448dabff31668f3a47-4c6afcd469d84c46afb2636365dcb38b/nRFConnect_5F00_BLE_5F00_User_5F00_Guide_5F00_v2.1.pdf
- ImHex/Binary Ninja style research workspace: section map, hex/ASCII pane, bookmarks, findings, offsets, and analysis progress.
  Sources: https://werwolv.net/imhex/ and https://docs.binary.ninja/guide/index.html

The exact XDA app the user previously liked is still unidentified. The current direction uses public XDA watchface editor patterns until that link/name is recovered.

## Product Shape

Left rail:
- Designer
- Gallery
- Deploy
- Protocol Lab
- Firmware
- Logs
- Settings

Designer workspace:
- Left: assets, widgets, layers, templates.
- Center: exact 240 x 280 canvas, optional watch-frame preview, grid/snap/zoom.
- Right: properties, position, size, rotation, color, font, data binding, visibility.
- Bottom: diagnostics, asset bench, binary inspector, device logs.
- TBUI-inspired expert tools: frame-id enumerator, character-set editor, tap-region editor, internal-config builder, raw entry/tree view, and safe resize/port assistant.

Deploy workspace:
- Compile -> validate size/format -> connect -> transfer -> finish.
- Use the official QCY upload profile learned from snoop sessions: `33f1` control, `34f1` data, `26 02` start, `27 seq payload` chunks, `26 03 00` finish, 241-byte payload chunks.
- Raw BLE sending must stay behind a Research Mode lock.

Protocol Lab:
- nRF Connect style scanner/GATT/log UI.
- Command library with decoded UTE/Yucheng frames, expected response, source note, and risk level.
- Hard-block dangerous commands listed in `AGENTS.md`.

Firmware:
- Read-only by default.
- Section map, strings, entropy, offsets, bookmarks, and findings.
- No patch/flash actions until the firmware model is better understood.

Gallery:
- Local phone-cache imports first, then community packs.
- Tile badges: resolution, binary size, source, compatibility, known-good/experimental.
- Actions: preview, open in Studio, fork, export, deploy.

## Current UI Pass

Implemented first visible WPF pass:
- Rebranded shell to FaceLab Studio.
- Added studio lanes in the left panel.
- Added startup workbench overlay for new/open flows.
- Added QCY target/protocol identity in the canvas area.
- Reframed device panel as Deploy Lab with official upload profile chips.
- Disabled inert bottom tabs and renamed live tabs to Diagnostics and Asset Bench.
- Made Validate route normal projects to Diagnostics and binaries to Rust validation.

Next UI slices:
- Add real mode navigation views instead of static lane cards.
- Wire Gallery to `/sdcard/Android/data/com.qcymall.googleearphonesetup/files/` imports.
- Replace mock `BleService` with guarded WinRT BLE deploy using the official 241-byte chunk plan.
- Add real battery readout using the `e5 11 00 XX` proprietary notify candidate once cross-checked against QCY app/watch UI.
- Add simulator controls for time, date, battery, steps, HR, weather, and wrist status.
- Add Protocol Lab command library with hard-blocked dangerous commands.
