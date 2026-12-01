import struct
import zlib
import os

HEADER_SIZE = 24
ENTRY_SIZE = 24

def sweep(input_bin, out_dir, addrs, entry_idx=5):
    """Generate multiple OOB payloads at different flash addresses."""
    with open(input_bin, 'rb') as f:
        data = bytearray(f.read())

    file_size = len(data)
    entry_offset = (entry_idx + 1) * ENTRY_SIZE

    orig_type = struct.unpack_from('<H', data, entry_offset)[0]
    orig_w = struct.unpack_from('<H', data, entry_offset + 2)[0]
    orig_h = struct.unpack_from('<H', data, entry_offset + 8)[0]
    frame_size = orig_w * orig_h * 2

    print(f"Entry [{entry_idx}] type=0x{orig_type:04X} {orig_w}x{orig_h} ({frame_size} bytes)")
    print(f"Sweeping {len(addrs)} addresses -> {out_dir}/")
    os.makedirs(out_dir, exist_ok=True)

    for idx, addr in enumerate(addrs):
        out_name = f"oob_{idx:03d}_0x{addr:08X}.bin"
        out_path = os.path.join(out_dir, out_name)
        modified = bytearray(data)

        struct.pack_into('<I', modified, entry_offset + 4, addr)
        crc = zlib.crc32(bytes(modified[HEADER_SIZE:])) & 0xFFFFFFFF
        struct.pack_into('<I', modified, 8, crc)

        with open(out_path, 'wb') as f:
            f.write(modified)

        oob = max(0, addr + frame_size - file_size)
        print(f"  [{idx:3d}] 0x{addr:08X} -> {out_name}  (OOB={oob/1024:.1f}KB)")

    print(f"\nGenerated {len(addrs)} payloads in {out_dir}/")
    print("Upload each: python tools/watchface_studio.py upload <bin> --delay 0.02")

if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description="Generate OOB sweep payloads")
    parser.add_argument("input", help="Input .bin template")
    parser.add_argument("--entry", type=int, default=5, help="Entry to modify (5=background)")
    parser.add_argument("--start", type=lambda x: int(x,0), default=0x0)
    parser.add_argument("--end", type=lambda x: int(x,0), default=0x300000)
    parser.add_argument("--step", type=lambda x: int(x,0), default=0x20000)
    parser.add_argument("--out", default="sweep", help="Output directory")

    args = parser.parse_args()

    if args.step <= 0:
        # Manual addresses
        addrs = [
            0x000000, 0x010000, 0x020000, 0x030000, 0x040000,
            0x050000, 0x060000, 0x070000, 0x080000, 0x090000,
            0x0A0000, 0x0B0000, 0x0C0000, 0x0D0000, 0x0E0000,
            0x0F0000, 0x100000, 0x110000, 0x120000, 0x130000,
            0x140000, 0x150000, 0x160000, 0x170000, 0x180000,
            0x190000, 0x1A0000, 0x1B0000, 0x1C0000, 0x1D0000,
            0x1E0000, 0x1F0000, 0x200000, 0x250000, 0x300000,
        ]
    else:
        addrs = list(range(args.start, args.end, args.step))

    sweep(args.input, args.out, addrs, args.entry)
