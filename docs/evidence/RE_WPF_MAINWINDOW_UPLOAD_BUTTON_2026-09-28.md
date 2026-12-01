# WPF MainWindow WinRT Upload Button — 2026-09-28

## Change

The MainWindow Upload button now uses the standalone production WinRT uploader instead of the old TODO dialog:

1. Opens a real `.bin` file picker.
2. Resolves `WinRtOnlineDial.exe` from the dev tree, app output, or `FACELAB_WINRT_UPLOADER`.
3. Runs a dry-run with no confirmation flag.
4. Shows the dry-run JSON and asks for explicit Yes/No confirmation.
5. Runs the same command with `--confirm` only after Yes.
6. Surfaces process errors without crashing the WPF window.

The watch MAC is currently the verified device MAC constant. A real device picker/settings model is deferred.

## Safety

- No process was launched by this change.
- No watch/BLE command was sent.
- The mock `BleService` and `DeviceScreen` random upload path remain unchanged.
- The live branch still requires the WPF user's explicit confirmation.

## Verification

- Full C# suite: 115 passed, 0 failed, 0 skipped.
- WinRT build remains separately verified at 0 errors/0 warnings.
