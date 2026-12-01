# Element Transform Properties Plan — 2026-09-28

## Goal

Expose the existing `rotation` and `opacity` element fields in the WPF properties panel and apply rotation/opacity in the canvas.

## Scope

- Add `WatchfaceElementTransform` for pivot/rotation/opacity normalization.
- Show Rotation and Opacity fields when an element is selected.
- Apply bounded opacity and rotation around the element pivot during canvas rendering.
- Record dirty/history state on edits.
- No BLE or firmware action.

## Verification

C# suite: 119 passed, 0 failed, 0 skipped.
