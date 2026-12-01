"""
Read-only helper for the public JL watchface gallery.

The gallery API returns large nested author objects. This script deliberately
keeps only watchface fields needed by FaceLab research.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import asdict, dataclass
from http.cookiejar import CookieJar
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin
from urllib.request import HTTPCookieProcessor, Request, build_opener


BASE_URL = "https://jlide.myddns.me/"


@dataclass
class WatchProfile:
    id: int
    name: str
    hardware_version: str
    width: int
    height: int
    watchface_enabled: bool
    ota_enabled: bool


@dataclass
class WatchfaceSummary:
    watch_id: int
    id: int
    name: str
    guid: str
    preview_url: str
    bin_url: str
    type_id: int | None
    version: int | None
    downloadable: bool | None
    download_counter: int | None
    watchface_name: str | None
    description: str | None


class JlCatalogClient:
    def __init__(self, base_url: str = BASE_URL) -> None:
        self.base_url = base_url
        self.cookie_jar = CookieJar()
        self.opener = build_opener(HTTPCookieProcessor(self.cookie_jar))
        self.csrf_token = ""

    def open_text(self, url: str, *, method: str = "GET", body: bytes | None = None) -> str:
        request = Request(url, data=body, method=method)
        request.add_header("User-Agent", "FaceLab-JL-Research/0.1")
        request.add_header("Accept", "application/json, text/html;q=0.9, */*;q=0.8")
        if body is not None:
            request.add_header("Content-Type", "application/json")
        if self.csrf_token:
            request.add_header("X-CSRF-TOKEN", self.csrf_token)
        with self.opener.open(request, timeout=30) as response:
            return response.read().decode("utf-8")

    def open_bytes(self, url: str) -> bytes:
        request = Request(url)
        request.add_header("User-Agent", "FaceLab-JL-Research/0.1")
        with self.opener.open(request, timeout=60) as response:
            return response.read()

    def bootstrap(self) -> None:
        html = self.open_text(urljoin(self.base_url, "wf"))
        match = re.search(r'<meta name="csrf-token" content="([^"]+)"', html)
        if match:
            self.csrf_token = match.group(1)

    def list_watches(self) -> list[WatchProfile]:
        payload = json.loads(self.open_text(urljoin(self.base_url, "api/watch/list")))
        return [
            WatchProfile(
                id=int(item["id"]),
                name=str(item["name"]),
                hardware_version=str(item.get("hardwareVersion") or ""),
                width=int(item["width"]),
                height=int(item["height"]),
                watchface_enabled=bool(item.get("watchface_enabled")),
                ota_enabled=bool(item.get("ota_enabled")),
            )
            for item in payload
        ]

    def paginate_watchfaces(
        self,
        watch_id: int,
        *,
        page: int,
        length: int,
        search: str | None,
    ) -> dict:
        filter_payload: dict[str, str] = {}
        if search:
            filter_payload["search"] = search
        body = json.dumps({"page": page, "len": length, "filter": filter_payload}).encode("utf-8")
        text = self.open_text(urljoin(self.base_url, f"catalog/paginate/{watch_id}"), method="POST", body=body)
        return json.loads(text)


def sanitize_watchface(watch_id: int, item: dict) -> WatchfaceSummary:
    return WatchfaceSummary(
        watch_id=watch_id,
        id=int(item["id"]),
        name=str(item.get("name") or ""),
        guid=str(item.get("guid") or ""),
        preview_url=str(item.get("preImageUrl") or ""),
        bin_url=str(item.get("binUrl") or ""),
        type_id=item.get("typeId"),
        version=item.get("version"),
        downloadable=item.get("downloadable"),
        download_counter=item.get("download_counter"),
        watchface_name=item.get("watchfaceName"),
        description=item.get("watchDesc"),
    )


def write_json(path: Path | None, value: object) -> None:
    text = json.dumps(value, indent=2, ensure_ascii=False)
    if path:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text + "\n", encoding="utf-8")
    else:
        print(text)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default=BASE_URL)
    parser.add_argument("--list-watches", action="store_true")
    parser.add_argument("--watch-id", type=int, action="append", help="catalog watch id; repeatable")
    parser.add_argument("--search", help="server-side name/author/description search")
    parser.add_argument("--contains", help="client-side case-insensitive filter over safe text fields")
    parser.add_argument("--pages", type=int, default=1)
    parser.add_argument("--len", type=int, default=20)
    parser.add_argument("--out", type=Path, help="write sanitized JSON output")
    parser.add_argument("--download-dir", type=Path, help="download returned .di files into this directory")
    args = parser.parse_args()

    client = JlCatalogClient(args.base_url)
    try:
        client.bootstrap()
        if args.list_watches:
            write_json(args.out, [asdict(watch) for watch in client.list_watches()])
            return 0

        if not args.watch_id:
            parser.error("--watch-id is required unless --list-watches is used")

        results: list[WatchfaceSummary] = []
        errors: list[dict[str, object]] = []
        for watch_id in args.watch_id:
            for page in range(args.pages):
                try:
                    payload = client.paginate_watchfaces(watch_id, page=page, length=args.len, search=args.search)
                except HTTPError as exc:
                    errors.append({"watch_id": watch_id, "page": page, "status": exc.code, "error": str(exc)})
                    break
                for item in payload.get("data", []):
                    results.append(sanitize_watchface(watch_id, item))
                if page + 1 >= int(payload.get("pages", 0)):
                    break

        if args.contains:
            needle = args.contains.casefold()
            results = [
                item
                for item in results
                if needle
                in " ".join(
                    [
                        item.name or "",
                        item.watchface_name or "",
                        item.description or "",
                        item.guid or "",
                    ]
                ).casefold()
            ]

        if args.download_dir:
            args.download_dir.mkdir(parents=True, exist_ok=True)
            for item in results:
                if not item.bin_url:
                    continue
                target = args.download_dir / f"{item.watch_id}_{item.guid}_{item.watchface_name or item.name}.di"
                safe_name = re.sub(r"[^A-Za-z0-9._-]+", "_", target.name)
                target = args.download_dir / safe_name
                target.write_bytes(client.open_bytes(item.bin_url))

        write_json(args.out, {"results": [asdict(item) for item in results], "errors": errors})
        return 0
    except (HTTPError, URLError, TimeoutError) as exc:
        print(f"jl catalog request failed: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
