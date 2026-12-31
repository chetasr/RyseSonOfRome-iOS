#!/usr/bin/env python3
"""Fetch the Ryse app icon from SteamGridDB and generate opaque iOS icon PNGs.

The source icon is cached under local/assets/ (ignored by git because it is
third-party game artwork). It is composited on a dark gray background with a
10% margin on every side so the iOS icon mask never clips the artwork.
"""

import argparse
import io
import re
import sys
import urllib.request
from pathlib import Path

from PIL import Image

ICON_PAGE = "https://www.steamgriddb.com/icon/27110"
ICON_URL = "https://cdn2.steamgriddb.com/icon/5b80518dfa5cc0966a11e1cd13e71721.png"
BACKGROUND = (20, 20, 20, 255)
MARGIN = 0.10
MASTER = 1024
SIZES = {
    "AppIcon20x20@2x.png": 40,
    "AppIcon20x20@3x.png": 60,
    "AppIcon29x29@2x.png": 58,
    "AppIcon29x29@3x.png": 87,
    "AppIcon40x40@2x.png": 80,
    "AppIcon40x40@3x.png": 120,
    "AppIcon60x60@2x.png": 120,
    "AppIcon60x60@3x.png": 180,
    "AppIcon76x76@2x.png": 152,
    "AppIcon83.5x83.5@2x.png": 167,
    "AppIcon1024x1024.png": 1024,
}
USER_AGENT = "Mozilla/5.0 (compatible; RyseSonOfRomeiOS build)"


def fetch(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=45) as response:
        return response.read()


def load_source(cache: Path, page_url: str) -> Image.Image:
    if cache.is_file() and cache.stat().st_size > 0:
        return Image.open(cache).convert("RGBA")
    try:
        page = fetch(page_url).decode("utf-8", errors="replace")
        match = re.search(
            r'<meta[^>]+property=["\']og:image["\'][^>]+content=["\']([^"\']+)["\']',
            page,
            re.IGNORECASE,
        ) or re.search(
            r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+property=["\']og:image["\']',
            page,
            re.IGNORECASE,
        )
        image_url = match.group(1) if match else ICON_URL
        if image_url.startswith("//"):
            image_url = "https:" + image_url
    except Exception:
        image_url = ICON_URL
    data = fetch(image_url)
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_bytes(data)
    print(f"Downloaded icon source: {image_url} -> {cache}")
    return Image.open(io.BytesIO(data)).convert("RGBA")


def make_icons(source: Image.Image, out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    bbox = source.getchannel("A").getbbox()
    art = source.crop(bbox) if bbox else source
    box = round(MASTER * (1 - 2 * MARGIN))
    scale = min(box / art.width, box / art.height)
    art = art.resize((round(art.width * scale), round(art.height * scale)), Image.Resampling.LANCZOS)
    master = Image.new("RGBA", (MASTER, MASTER), BACKGROUND)
    master.alpha_composite(art, ((MASTER - art.width) // 2, (MASTER - art.height) // 2))
    master = master.convert("RGB")

    master_path = out_dir / "AppIcon1024x1024.png"
    master.save(master_path, format="PNG", optimize=True)
    print(f"Wrote {master_path} ({MASTER}x{MASTER})")
    for name, size in SIZES.items():
        if size == MASTER:
            continue
        master.resize((size, size), Image.Resampling.LANCZOS).save(out_dir / name, format="PNG", optimize=True)
        print(f"Wrote {out_dir / name} ({size}x{size})")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--source",
        type=Path,
        default=None,
        help="cached source PNG (default: <repo>/local/assets/steamgriddb_27110.png)",
    )
    parser.add_argument("--out-dir", type=Path, required=True, help="directory to write generated AppIcon*.png files")
    parser.add_argument("--url", default=ICON_PAGE)
    args = parser.parse_args()
    repo = Path(__file__).resolve().parent.parent
    source = args.source or repo / "local" / "assets" / "steamgriddb_27110.png"
    try:
        image = load_source(source, args.url)
        make_icons(image, args.out_dir)
    except Exception as exc:
        print(f"make_app_icons.py: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
