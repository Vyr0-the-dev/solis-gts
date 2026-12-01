#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
QCY Watch GTS - Test B: Varyantli animasyon hizlari
Amaç: 100ms, 200ms, 1000ms hizlarda background animasyonunu sinamak,
optimum hizi (Test A'daki 500ms ile karsilastirmali) bulmak.
"""

import json
import os
import shutil
from pathlib import Path
import subprocess
import sys

PYTHON_EXE = Path(__file__).parent.parent / "venv" / "Scripts" / "python.exe"
COMPILE_SCRIPT = Path(__file__).parent / "compile_anim_watchface.py"
SOURCE_DIR = Path(__file__).parent.parent / "test_output" / "anim_bg_test"
SOURCE_JSON = SOURCE_DIR / "watchface.json"
OUTPUT_DIR = Path(__file__).parent.parent / "test_output" / "test_b_variants"

# Test speeds (ms per frame)
SPEEDS_MS = [100, 200, 1000]

def main():
    # Ensure source JSON exists
    if not SOURCE_JSON.exists():
        print(f"Error: Source JSON not found: {SOURCE_JSON}")
        print("Run 'python scripts/gen_anim_bg_test.py' first to create the Test A assets.")
        sys.exit(1)

    # Create output directory
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    print(f"Test B: Generating {len(SPEEDS_MS)} animation speed variants")
    print(f"Source: {SOURCE_JSON}")
    print(f"Output: {OUTPUT_DIR}\n")

    # Load source config once
    with open(SOURCE_JSON, 'r', encoding='utf-8') as f:
        base_config = json.load(f)

    generated_bins = []

    for speed_ms in SPEEDS_MS:
        # Find the animated entry (Type 17 = Active Background)
        variant_config = json.loads(json.dumps(base_config))  # deep copy
        for entry in variant_config['entries']:
            if entry['type'] == 0x0011:
                entry['animation_time'] = speed_ms
                print(f"  Variant {speed_ms}ms: set animation_time = {speed_ms}")

        # Write variant JSON into SOURCE_DIR so relative PNG paths resolve correctly
        variant_json_path = SOURCE_DIR / f"watchface_{speed_ms}ms.json"
        with open(variant_json_path, 'w', encoding='utf-8') as f:
            json.dump(variant_config, f, indent=2, ensure_ascii=False)

        # Compile to .bin
        variant_bin_path = OUTPUT_DIR / f"watchface_{speed_ms}ms.bin"
        result = subprocess.run(
            [str(PYTHON_EXE), str(COMPILE_SCRIPT), str(variant_json_path), str(variant_bin_path)],
            capture_output=True,
            text=True
        )

        if result.returncode != 0:
            print(f"  ERROR compiling {speed_ms}ms variant:")
            print(result.stderr)
            sys.exit(1)

        print(f"  Compiled: {variant_bin_path.name}")
        generated_bins.append((speed_ms, variant_bin_path))

    # Print summary with upload commands
    print("\n" + "=" * 70)
    print("Test B variants generated. Upload each in order and rate:")
    print("  100ms = 10 Hz (very fast, almost flashing)")
    print("  200ms = 5 Hz  (moderate, brisk pulse)")
    print("  1000ms = 1 Hz (slow, gentle loop) — reference 500ms = 2 Hz")
    print("=" * 70)
    print()

    for speed_ms, bin_path in generated_bins:
        print(f"[Upload {speed_ms}ms]:")
        print(f'  & ".\\venv\\Scripts\\python.exe" ".\\tools\\upload_anim_test.py" "{bin_path}"')
        print()


if __name__ == "__main__":
    main()
