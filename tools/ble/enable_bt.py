#!/usr/bin/env python3
"""Check or enable the Windows Bluetooth radio via WinRT."""

from __future__ import annotations

import argparse
import asyncio
import sys

from winrt.windows.devices.radios import Radio, RadioAccessStatus, RadioKind, RadioState


RADIO_STATE_NAMES = {
    RadioState.UNKNOWN: "UNKNOWN",
    RadioState.ON: "ON",
    RadioState.OFF: "OFF",
    RadioState.DISABLED: "DISABLED",
}


async def inspect_and_enable_bluetooth(status_only: bool) -> int:
    access = await Radio.request_access_async()
    if access != RadioAccessStatus.ALLOWED:
        print(f"ERROR: Radio access denied (status={access}).", file=sys.stderr)
        return 2

    radios = await Radio.get_radios_async()
    bt_radios = [radio for radio in radios if radio.kind == RadioKind.BLUETOOTH]
    if not bt_radios:
        print("ERROR: No Bluetooth radio found on this system.", file=sys.stderr)
        return 1

    exit_code = 0
    for radio in bt_radios:
        current_state = RADIO_STATE_NAMES.get(radio.state, str(radio.state))
        print(f"Bluetooth radio: {radio.name!r} state={current_state}")
        if status_only or radio.state == RadioState.ON:
            continue

        result = await radio.set_state_async(RadioState.ON)
        new_state = RADIO_STATE_NAMES.get(radio.state, str(radio.state))
        print(f"  -> set_state(ON) result={result}, new_state={new_state}")
        if radio.state != RadioState.ON:
            exit_code = 3

    return exit_code


def main() -> int:
    parser = argparse.ArgumentParser(description="Inspect or enable Windows Bluetooth radio.")
    parser.add_argument(
        "--status",
        action="store_true",
        help="Report Bluetooth radio state without modifying it.",
    )
    args = parser.parse_args()
    return asyncio.run(inspect_and_enable_bluetooth(status_only=args.status))


if __name__ == "__main__":
    raise SystemExit(main())
