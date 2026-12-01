# WPF WinRT Upload Integration Plan — 2026-09-28

## Goal

Prepare the WPF app to launch the standalone production `WinRtOnlineDial` benchmark/uploader without changing the WPF target framework or reviving the mock `BleService` upload path.

## Scope

- Add a pure command/argument builder in `KadranStudio/Services`.
- Default is dry-run; `--confirm` is never added implicitly.
- Keep process execution injectable for tests.
- Do not change `DeviceScreen` upload behavior or send BLE in this slice.

## TDD

- MAC/file/depth argument formatting
- dry-run default
- explicit confirm only
- invalid depth rejected
- no command is generated for a missing file

## Follow-up

A later slice may replace `DeviceScreen`'s random-byte mock with the runner after a separate user-approved live test.
