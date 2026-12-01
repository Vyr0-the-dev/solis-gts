# Element Transform Properties — 2026-09-28

## Change

The properties panel now exposes the model's existing `rotation` and `opacity` fields. Opacity is clamped to `0..1`; rotation is applied around the element pivot (explicit `pivotX/pivotY` or element center) by the canvas. Edits mark the project dirty, rebuild the canvas, and record history.

A pure `WatchfaceElementTransform` model was added with tests for default/explicit pivots and opacity clamping.

## Verification

- C# suite: 119 passed, 0 failed, 0 skipped.
- No watch/BLE interaction.
- Existing CS0067 `BleService` warnings remain.
