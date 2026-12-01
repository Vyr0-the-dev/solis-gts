"""
Summarize decoded ATT traffic emitted by tools/parse_btsnoop.py.

The input can be either a decoded_att.txt file or a snoop session directory.
This script is read-only: it never talks to the watch or the phone.
"""
from __future__ import annotations

import argparse
import re
from collections import Counter
from pathlib import Path


EVENT_RE = re.compile(
    r"^\s*(?P<direction>(?:>{3}|<{3}))\s+"
    r"(?P<op>\w+)\s+h=(?P<handle>[0-9A-Fa-f]{4}):\s+"
    r"(?P<hex>[0-9A-Fa-f]+)"
)


KNOWN_HANDLES = {
    "0012": "55ff/33f1 write - UTE/Yucheng control",
    "0014": "55ff/33f2 notify - UTE/Yucheng control",
    "0018": "56ff/34f1 write - dial/upload/OTA-ish",
    "001A": "56ff/34f2 notify - dial/upload/OTA-ish",
    "001E": "60ff/6001 write - unknown protected candidate",
    "0020": "60ff/6002 notify - unknown protected candidate",
    "0024": "61ff/6101 write - unknown protected candidate",
    "0026": "61ff/6102 notify - unknown protected candidate",
    "002E": "d0ff/ffd1 write - forbidden dangerous plane",
    "0043": "6287/6387 write - DFU/SUOTA-like candidate",
    "0045": "6287/6487 notify - DFU/SUOTA-like candidate",
    "0049": "02fd/fd03 write - alternate/encrypted candidate",
    "004B": "02fd/fd04 notify - alternate/encrypted candidate",
}


SIGNATURES = {
    "fc00": "MCF/uRPC fc00 frame candidate",
    "666669": "ASCII ffi",
    "75727063": "ASCII urpc",
    "5f6c696e6b5f7570": "ASCII _link_up",
    "6c736469725f737663": "ASCII lsdir_svc",
    "6d73685f65786563": "ASCII msh_exec",
    "66616c": "ASCII fal",
}


CANDIDATE_SIDE_HANDLES = {
    "001E",
    "0020",
    "0024",
    "0026",
    "002E",
    "0043",
    "0045",
    "0049",
    "004B",
}


def resolve_input(path: Path) -> Path:
    if path.is_dir():
        path = path / "decoded_att.txt"
    if not path.exists():
        raise FileNotFoundError(path)
    return path


def parse_events(path: Path) -> list[dict[str, str]]:
    events: list[dict[str, str]] = []
    text = read_text_lossy(path)
    for line_no, line in enumerate(text.splitlines(), 1):
        match = EVENT_RE.match(line)
        if not match:
            continue
        item = match.groupdict()
        item["line"] = str(line_no)
        item["handle"] = item["handle"].upper()
        item["hex"] = item["hex"].lower()
        item["first1"] = item["hex"][:2]
        item["first2"] = item["hex"][:4]
        events.append(item)
    return events


def read_text_lossy(path: Path) -> str:
    data = path.read_bytes()
    if data.startswith(b"\xff\xfe") or data.startswith(b"\xfe\xff"):
        return data.decode("utf-16", errors="replace")
    if data.startswith(b"\xef\xbb\xbf"):
        return data.decode("utf-8-sig", errors="replace")
    if b"\x00" in data[:512]:
        return data.decode("utf-16-le", errors="replace")
    return data.decode("utf-8", errors="replace")


def short_hex(value: str, max_chars: int = 96) -> str:
    return value if len(value) <= max_chars else value[:max_chars] + "..."


def ascii_hint(value: str) -> str | None:
    try:
        data = bytes.fromhex(value)
    except ValueError:
        return None
    runs: list[bytes] = []
    current = bytearray()
    for byte in data:
        if 32 <= byte <= 126:
            current.append(byte)
        else:
            if len(current) >= 5:
                runs.append(bytes(current))
            current.clear()
    if len(current) >= 5:
        runs.append(bytes(current))
    if not runs:
        return None
    return " | ".join(run.decode("ascii", errors="replace") for run in runs[:3])


def is_upload_data_event(event: dict[str, str]) -> bool:
    return (
        event["direction"] == ">>>"
        and event["op"] == "WCMD"
        and event["handle"] == "0018"
        and event["hex"].startswith("27")
        and len(event["hex"]) >= 6
    )


def e511_battery_value(value: str) -> int | None:
    if len(value) != 8 or not value.startswith("e51100"):
        return None
    try:
        level = int(value[6:8], 16)
    except ValueError:
        return None
    if 1 <= level <= 100:
        return level
    return None


def upload_sequence(value: str) -> int:
    data = bytes.fromhex(value[:6])
    return (data[1] << 8) | data[2]


def event_key(event: dict[str, str]) -> tuple[str, str, str, str]:
    return (event["direction"], event["op"], event["handle"], event["hex"])


def common_prefix_count(left: list[dict[str, str]], right: list[dict[str, str]]) -> int:
    count = 0
    for left_event, right_event in zip(left, right):
        if event_key(left_event) != event_key(right_event):
            break
        count += 1
    return count


def emit_summary(path: Path, events: list[dict[str, str]], note: str | None = None) -> str:
    lines: list[str] = []
    lines.append(f"# ATT Summary: {path}")
    lines.append("")
    if note:
        lines.append(note)
        lines.append("")
    lines.append(f"Total ATT events: {len(events)}")
    lines.append("")

    by_handle = Counter((e["direction"], e["op"], e["handle"]) for e in events)
    lines.append("## By handle/op")
    if by_handle:
        for (direction, op, handle), count in by_handle.most_common():
            name = KNOWN_HANDLES.get(handle, "unknown")
            lines.append(f"- {count:>4} {direction} {op} h={handle} - {name}")
    else:
        lines.append("- No ATT writes/notifies parsed.")
    lines.append("")

    by_prefix = Counter((e["direction"], e["handle"], e["first2"]) for e in events)
    lines.append("## Top first bytes")
    for (direction, handle, prefix), count in by_prefix.most_common(40):
        lines.append(f"- {count:>4} {direction} h={handle} prefix={prefix}")
    if not by_prefix:
        lines.append("- None")
    lines.append("")

    e511_events = [
        (e, level)
        for e in events
        if (level := e511_battery_value(e["hex"])) is not None
    ]
    lines.append("## Proprietary battery candidate")
    if e511_events:
        levels = [level for _, level in e511_events]
        unique_levels = sorted(set(levels))
        lines.append("- Pattern: `e5 11 00 XX` notify on 33f2/34f2; `XX` interpreted as decimal percent candidate.")
        lines.append(f"- Count: {len(levels)}")
        lines.append(f"- First/last: {levels[0]}% / {levels[-1]}%")
        lines.append("- Unique levels: " + ", ".join(f"{level}%" for level in unique_levels))
        examples = e511_events[:5]
        if len(e511_events) > 5:
            examples += e511_events[-5:]
        for event, level in examples:
            lines.append(f"- line {event['line']}: h={event['handle']} {event['hex']} -> {level}%")
    else:
        lines.append("- No `e51100XX` notify values in 0..100 observed.")
    lines.append("")

    write_handles = sorted({e["handle"] for e in events if e["direction"] == ">>>"})
    lines.append("## Write handles")
    if write_handles:
        for handle in write_handles:
            name = KNOWN_HANDLES.get(handle, "unknown")
            lines.append(f"- h={handle} - {name}")
    else:
        lines.append("- None")
    lines.append("")

    side_events = [e for e in events if e["handle"] in CANDIDATE_SIDE_HANDLES]
    lines.append("## uRPC/FAL side-channel handle use")
    if side_events:
        for e in side_events[:80]:
            name = KNOWN_HANDLES.get(e["handle"], "unknown")
            lines.append(
                f"- line {e['line']}: {e['direction']} {e['op']} "
                f"h={e['handle']} ({name}) {short_hex(e['hex'])}"
            )
        if len(side_events) > 80:
            lines.append(f"- ... {len(side_events) - 80} more")
    else:
        lines.append("- No events on 6001/6002/6101/6102/ffd1/6387/6487/fd03/fd04 candidate handles.")
    lines.append("")

    upload_events = [e for e in events if is_upload_data_event(e)]
    lines.append("## Watchface upload data")
    if upload_events:
        sequences = [upload_sequence(e["hex"]) for e in upload_events]
        contiguous = sequences == list(range(sequences[0], sequences[0] + len(sequences)))
        packet_lengths = Counter(len(e["hex"]) // 2 for e in upload_events)
        payload_bytes = sum((len(e["hex"]) // 2) - 3 for e in upload_events)
        lines.append(f"- Upload chunks on h=0018/34f1: {len(upload_events)}")
        lines.append(f"- Sequence range: {sequences[0]}..{sequences[-1]}")
        lines.append(f"- Sequence contiguous: {'yes' if contiguous else 'no'}")
        lines.append(
            "- Packet lengths: "
            + ", ".join(f"{length}B x {count}" for length, count in sorted(packet_lengths.items()))
        )
        lines.append(f"- Reconstructed payload bytes: {payload_bytes}")
    else:
        lines.append("- No h=0018/34f1 `27 xx yy ...` upload chunks found.")
    lines.append("")

    lines.append("## uRPC/FAL signature search")
    found_any = False
    ignored_upload_hits = 0
    for signature, label in SIGNATURES.items():
        hits = []
        for e in events:
            if signature not in e["hex"]:
                continue
            if is_upload_data_event(e):
                ignored_upload_hits += 1
                continue
            hits.append(e)
        if hits:
            found_any = True
            for e in hits[:20]:
                lines.append(
                    f"- {label}: line {e['line']} {e['direction']} {e['op']} "
                    f"h={e['handle']} {short_hex(e['hex'])}"
                )
            if len(hits) > 20:
                lines.append(f"- {label}: ... {len(hits) - 20} more")
    if not found_any:
        lines.append("- No fc00/ffi/urpc/_link_up/lsdir_svc/msh_exec/fal signatures found.")
    if ignored_upload_hits:
        lines.append(
            f"- Ignored {ignored_upload_hits} signature-like byte hits inside h=0018/34f1 "
            "`27` watchface data chunks."
        )
    lines.append("")

    unique_writes: list[tuple[str, str, str | None]] = []
    seen_writes: set[tuple[str, str]] = set()
    for e in events:
        if e["direction"] != ">>>":
            continue
        key = (e["handle"], e["hex"])
        if key in seen_writes:
            continue
        seen_writes.add(key)
        unique_writes.append((e["handle"], e["hex"], ascii_hint(e["hex"])))

    lines.append("## Unique host writes")
    if unique_writes:
        for handle, value, hint in unique_writes[:120]:
            suffix = f" ; ascii={hint}" if hint else ""
            lines.append(f"- h={handle}: {short_hex(value)}{suffix}")
        if len(unique_writes) > 120:
            lines.append(f"- ... {len(unique_writes) - 120} more")
    else:
        lines.append("- None")
    lines.append("")

    ascii_events = [(e, ascii_hint(e["hex"])) for e in events]
    ascii_events = [(e, hint) for e, hint in ascii_events if hint]
    lines.append("## Printable ASCII hints")
    if ascii_events:
        for e, hint in ascii_events[:60]:
            lines.append(f"- line {e['line']} {e['direction']} h={e['handle']}: {hint}")
        if len(ascii_events) > 60:
            lines.append(f"- ... {len(ascii_events) - 60} more")
    else:
        lines.append("- None")
    lines.append("")

    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Summarize decoded ATT text from a snoop session.")
    parser.add_argument("path", type=Path, help="decoded_att.txt or a session directory")
    parser.add_argument("--since", type=Path, help="Optional previous decoded_att.txt/session; summarize only appended events")
    parser.add_argument("--out", type=Path, help="Optional output Markdown file")
    parser.add_argument("--quiet", action="store_true", help="Do not print the Markdown summary to stdout")
    args = parser.parse_args()

    decoded_path = resolve_input(args.path)
    events = parse_events(decoded_path)
    note = None
    if args.since:
        previous_path = resolve_input(args.since)
        previous_events = parse_events(previous_path)
        prefix_count = common_prefix_count(previous_events, events)
        events = events[prefix_count:]
        note = (
            f"Delta mode: skipped {prefix_count} common-prefix events from {previous_path}. "
            f"Summarizing appended traffic only."
        )
    summary = emit_summary(decoded_path, events, note)
    if args.out:
        args.out.write_text(summary + "\n", encoding="utf-8")
    if not args.quiet:
        print(summary)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
