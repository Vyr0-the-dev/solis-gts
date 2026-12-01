"""
Reconstruct a UTE/Yucheng watchface upload from decoded ATT text.

The script is read-only with respect to the watch and phone. It parses
decoded_att.txt emitted by tools/parse_btsnoop.py, extracts h=0018/34f1
`27 xx yy ...` upload chunks, concatenates chunk payload bytes, and optionally
compares the reconstructed binary with a known file.
"""
from __future__ import annotations

import argparse
import hashlib
import re
from collections import Counter
from pathlib import Path


EVENT_RE = re.compile(
    r"^\s*(?P<direction>(?:>{3}|<{3}))\s+"
    r"(?P<op>\w+)\s+h=(?P<handle>[0-9A-Fa-f]{4}):\s+"
    r"(?P<hex>[0-9A-Fa-f]+)"
)


def read_text_lossy(path: Path) -> str:
    data = path.read_bytes()
    if data.startswith(b"\xff\xfe") or data.startswith(b"\xfe\xff"):
        return data.decode("utf-16", errors="replace")
    if data.startswith(b"\xef\xbb\xbf"):
        return data.decode("utf-8-sig", errors="replace")
    if b"\x00" in data[:512]:
        return data.decode("utf-16-le", errors="replace")
    return data.decode("utf-8", errors="replace")


def resolve_decoded(path: Path) -> Path:
    if path.is_dir():
        path = path / "decoded_att.txt"
    if not path.exists():
        raise FileNotFoundError(path)
    return path


def extract_chunks(decoded_path: Path) -> list[tuple[int, int, bytes]]:
    chunks: list[tuple[int, int, bytes]] = []
    text = read_text_lossy(decoded_path)
    for line_no, line in enumerate(text.splitlines(), 1):
        match = EVENT_RE.match(line)
        if not match:
            continue
        item = match.groupdict()
        if item["direction"] != ">>>" or item["op"] != "WCMD":
            continue
        if item["handle"].upper() != "0018":
            continue
        value = bytes.fromhex(item["hex"])
        if len(value) < 3 or value[0] != 0x27:
            continue
        sequence = (value[1] << 8) | value[2]
        chunks.append((sequence, line_no, value))
    return chunks


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest().upper()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path, help="decoded_att.txt or a snoop session directory")
    parser.add_argument("--out", type=Path, help="Output reconstructed .bin path")
    parser.add_argument("--compare", type=Path, help="Optional file to compare against")
    args = parser.parse_args()

    decoded_path = resolve_decoded(args.path)
    chunks = extract_chunks(decoded_path)
    if not chunks:
        raise SystemExit("No h=0018/34f1 0x27 upload chunks found.")

    chunks.sort(key=lambda item: item[0])
    sequences = [sequence for sequence, _, _ in chunks]
    expected = list(range(sequences[0], sequences[0] + len(sequences)))
    if sequences != expected:
        missing = sorted(set(expected) - set(sequences))
        duplicate_count = len(sequences) - len(set(sequences))
        raise SystemExit(
            f"Chunk sequence is not contiguous: start={sequences[0]} "
            f"end={sequences[-1]} missing={missing[:10]} duplicates={duplicate_count}"
        )

    payload = b"".join(value[3:] for _, _, value in chunks)
    length_counts = Counter(len(value) for _, _, value in chunks)

    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_bytes(payload)

    print(f"decoded_att: {decoded_path}")
    print(f"chunks: {len(chunks)}")
    print(f"sequence_range: {sequences[0]}..{sequences[-1]}")
    print(
        "packet_lengths: "
        + ", ".join(f"{length}B x {count}" for length, count in sorted(length_counts.items()))
    )
    print(f"payload_bytes: {len(payload)}")
    print(f"payload_sha256: {sha256_hex(payload)}")
    if args.out:
        print(f"wrote: {args.out}")

    if args.compare:
        compare_data = args.compare.read_bytes()
        print(f"compare_file: {args.compare}")
        print(f"compare_bytes: {len(compare_data)}")
        print(f"compare_sha256: {sha256_hex(compare_data)}")
        print(f"payload_equals_compare: {payload == compare_data}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
