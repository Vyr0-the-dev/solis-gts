#!/usr/bin/env python3
"""Download official QCY Watch dial binaries from the QCY companion API.

The script uses the same guest-token flow and headers observed in the
decompiled QCY app. It does not talk to the watch over BLE.
"""

from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any


AUTH_BASE = "https://appcontent.qcy.com/"
WATCH_API_BASE = "https://api.watch.qcy.com/"
DEFAULT_MODEL_ID = "35572"  # QCY Watch GTS / WA22GTSA
DEFAULT_OUT_DIR = Path("watchfaces") / "qcy_store" / "WA22GTSA_35572"


def build_headers(
    *,
    token: str | None = None,
    lang: str = "en",
    country: str = "US",
    user_agent: str = "Android-XT-Water-Phone",
) -> dict[str, str]:
    headers = {
        "User-Agent": user_agent,
        "lang": lang,
        "country": country,
        "sys_": "android",
        "app_version": "4.0.7_715",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


def request_bytes(url: str, headers: dict[str, str], timeout: int = 30) -> bytes:
    request = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read()


def request_json(url: str, headers: dict[str, str], timeout: int = 30) -> Any:
    body = request_bytes(url, headers, timeout=timeout)
    return json.loads(body.decode("utf-8", errors="replace"))


def append_lang(url: str, lang: str) -> str:
    parsed = urllib.parse.urlparse(url)
    query = urllib.parse.parse_qs(parsed.query, keep_blank_values=True)
    if "lang" not in query:
        query["lang"] = [lang]
    new_query = urllib.parse.urlencode(query, doseq=True)
    return urllib.parse.urlunparse(parsed._replace(query=new_query))


def get_guest_token(lang: str, country: str) -> str:
    payload = request_json(
        urllib.parse.urljoin(AUTH_BASE, "user/touristMode"),
        build_headers(lang=lang, country=country, user_agent="okhttp/4.9.0"),
    )
    token = payload.get("data", {}).get("token") if isinstance(payload, dict) else None
    if not token:
        raise RuntimeError(f"Guest token not found in response: {payload!r}")
    return str(token)


def fetch_styles(token: str, lang: str, country: str) -> list[dict[str, Any]]:
    url = append_lang(urllib.parse.urljoin(WATCH_API_BASE, "userWatch/getStyleNameList"), lang)
    payload = request_json(url, build_headers(token=token, lang=lang, country=country))
    data = payload.get("data") if isinstance(payload, dict) else None
    return data if isinstance(data, list) else []


def fetch_dial_rows(
    *,
    token: str,
    model_id: str,
    style_type: int,
    lang: str,
    country: str,
    page_size: int,
    limit: int | None,
) -> tuple[int, list[dict[str, Any]]]:
    headers = build_headers(token=token, lang=lang, country=country)
    all_rows: list[dict[str, Any]] = []
    total = 0
    page_num = 1

    while True:
        path = (
            "userWatch/getWatchDialListByType"
            f"?modelId={urllib.parse.quote(model_id)}"
            f"&styleType={style_type}"
            f"&pageSize={page_size}"
            f"&pageNum={page_num}"
        )
        url = append_lang(urllib.parse.urljoin(WATCH_API_BASE, path), lang)
        payload = request_json(url, headers)
        if not isinstance(payload, dict):
            raise RuntimeError(f"Unexpected dial-list response: {payload!r}")

        rows = payload.get("rows")
        if not isinstance(rows, list):
            raise RuntimeError(f"Dial-list response has no rows: {payload!r}")

        total = int(payload.get("total") or len(rows))
        for row in rows:
            if isinstance(row, dict):
                all_rows.append(row)
                if limit is not None and len(all_rows) >= limit:
                    return total, all_rows

        if not rows or len(all_rows) >= total:
            return total, all_rows

        page_num += 1
        time.sleep(0.05)


def safe_slug(value: Any, fallback: str) -> str:
    raw = str(value or fallback)
    raw = raw.encode("ascii", errors="ignore").decode("ascii")
    slug = re.sub(r"[^A-Za-z0-9._-]+", "_", raw).strip("._-")
    return (slug or fallback)[:80]


def extension_from_url(url: str, default: str) -> str:
    path = urllib.parse.urlparse(url).path
    suffix = Path(path).suffix.lower()
    if suffix and re.fullmatch(r"\.[a-z0-9]{1,8}", suffix):
        return suffix
    return default


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def download_one(url: str, dest: Path, headers: dict[str, str], force: bool) -> dict[str, Any]:
    dest.parent.mkdir(parents=True, exist_ok=True)
    status = "skipped"
    if force or not dest.exists() or dest.stat().st_size == 0:
        data = request_bytes(url, headers, timeout=60)
        dest.write_bytes(data)
        status = "downloaded"
    return {
        "path": str(dest),
        "size": dest.stat().st_size,
        "sha256": sha256_file(dest),
        "status": status,
    }


def enrich_and_download(
    rows: list[dict[str, Any]],
    *,
    out_dir: Path,
    token: str,
    lang: str,
    country: str,
    include_previews: bool,
    metadata_only: bool,
    force: bool,
) -> list[dict[str, Any]]:
    headers = build_headers(token=token, lang=lang, country=country)
    bin_dir = out_dir / "bin"
    preview_dir = out_dir / "preview"
    enriched: list[dict[str, Any]] = []

    for index, row in enumerate(rows, start=1):
        item = dict(row)
        dial_id = str(item.get("id") or f"row{index}")
        slug = safe_slug(item.get("name"), f"dial_{dial_id}")
        prefix = f"{dial_id}_{slug}"

        if not metadata_only and item.get("url"):
            bin_ext = extension_from_url(str(item["url"]), ".bin")
            bin_path = bin_dir / f"{prefix}{bin_ext}"
            item["localBin"] = download_one(str(item["url"]), bin_path, headers, force)

        if include_previews and not metadata_only and item.get("preview"):
            preview_ext = extension_from_url(str(item["preview"]), ".png")
            preview_path = preview_dir / f"{prefix}{preview_ext}"
            item["localPreview"] = download_one(str(item["preview"]), preview_path, headers, force)

        enriched.append(item)
        time.sleep(0.03)

    return enriched


def write_manifest(out_dir: Path, manifest: dict[str, Any]) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = out_dir / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return manifest_path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model-id", default=DEFAULT_MODEL_ID)
    parser.add_argument("--style-type", type=int, default=0, help="0 means all official styles")
    parser.add_argument("--page-size", type=int, default=100)
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--lang", default="en")
    parser.add_argument("--country", default="US")
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--include-previews", action="store_true")
    parser.add_argument("--metadata-only", action="store_true")
    parser.add_argument("--force", action="store_true")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    fetched_at = _dt.datetime.now(_dt.timezone.utc).isoformat()

    try:
        token = get_guest_token(args.lang, args.country)
        styles = fetch_styles(token, args.lang, args.country)
        total, rows = fetch_dial_rows(
            token=token,
            model_id=args.model_id,
            style_type=args.style_type,
            lang=args.lang,
            country=args.country,
            page_size=args.page_size,
            limit=args.limit,
        )
        entries = enrich_and_download(
            rows,
            out_dir=args.out_dir,
            token=token,
            lang=args.lang,
            country=args.country,
            include_previews=args.include_previews,
            metadata_only=args.metadata_only,
            force=args.force,
        )
    except urllib.error.HTTPError as exc:
        print(f"HTTP error {exc.code}: {exc.reason}", file=sys.stderr)
        return 2
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    manifest = {
        "fetchedAt": fetched_at,
        "source": {
            "auth": urllib.parse.urljoin(AUTH_BASE, "user/touristMode"),
            "dialList": urllib.parse.urljoin(WATCH_API_BASE, "userWatch/getWatchDialListByType"),
            "styleList": urllib.parse.urljoin(WATCH_API_BASE, "userWatch/getStyleNameList"),
        },
        "modelId": args.model_id,
        "styleType": args.style_type,
        "lang": args.lang,
        "country": args.country,
        "totalAvailable": total,
        "count": len(entries),
        "metadataOnly": args.metadata_only,
        "includePreviews": args.include_previews,
        "styles": styles,
        "entries": entries,
    }
    manifest_path = write_manifest(args.out_dir, manifest)
    print(f"QCY store rows: {len(entries)} / total {total}")
    print(f"Manifest: {manifest_path}")
    if not args.metadata_only:
        downloaded = sum(1 for item in entries if item.get("localBin", {}).get("status") == "downloaded")
        skipped = sum(1 for item in entries if item.get("localBin", {}).get("status") == "skipped")
        print(f"BIN downloaded: {downloaded}, skipped: {skipped}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
