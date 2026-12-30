#!/usr/bin/env python3
"""Package a built iOS .app bundle as an unsigned IPA for LiveContainer.

The bundle is copied first, optional icon PNGs are added, and the zip is
written with the executable mode bits preserved. No codesign/actool/xcrun is
invoked: LiveContainer signs the guest app on device.
"""
import argparse
import os
import plistlib
import shutil
import sys
import zipfile
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--app", required=True, type=Path, help="built .app bundle")
    parser.add_argument("--out", required=True, type=Path, help="output .ipa")
    parser.add_argument("--stage", type=Path, default=None, help="staging directory")
    parser.add_argument("--icon-dir", type=Path, default=None, help="directory of generated AppIcon*.png")
    parser.add_argument("--compression", choices=("deflate", "store"), default="deflate")
    parser.add_argument("--compresslevel", type=int, default=6)
    args = parser.parse_args()

    app = args.app.resolve()
    if not app.is_dir():
        parser.error(f"app bundle not found: {app}")
    info_path = app / "Info.plist"
    if not info_path.is_file():
        parser.error(f"app has no Info.plist: {app}")
    with open(info_path, "rb") as f:
        info = plistlib.load(f)
    executable = info.get("CFBundleExecutable")
    if not executable or not (app / executable).is_file():
        parser.error(f"app has no executable named by Info.plist: {executable!r}")

    out = args.out.resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    stage = args.stage.resolve() if args.stage else out.parent / "app-payload"
    payload = stage / "Payload"
    staged_app = payload / app.name

    if stage.exists():
        shutil.rmtree(stage)
    payload.mkdir(parents=True)
    shutil.copytree(app, staged_app, symlinks=False)

    icon_count = 0
    if args.icon_dir is not None:
        icon_dir = args.icon_dir.resolve()
        if not icon_dir.is_dir():
            parser.error(f"icon directory not found: {icon_dir}")
        icons = sorted(icon_dir.glob("*.png"))
        if not icons:
            parser.error(f"no PNG icons in {icon_dir}")
        for icon in icons:
            shutil.copy2(icon, staged_app / icon.name)
            icon_count += 1

    tmp_ipa = out.with_name(out.name + ".tmp")
    if tmp_ipa.exists():
        tmp_ipa.unlink()
    compression = zipfile.ZIP_DEFLATED if args.compression == "deflate" else zipfile.ZIP_STORED
    zip_kwargs = {"compression": compression}
    if compression == zipfile.ZIP_DEFLATED:
        zip_kwargs["compresslevel"] = args.compresslevel
    with zipfile.ZipFile(tmp_ipa, "w", **zip_kwargs) as archive:
        for root, dirs, files in os.walk(stage):
            dirs.sort()
            files.sort()
            root_path = Path(root)
            rel_root = root_path.relative_to(stage)
            if rel_root != Path("."):
                archive.write(root_path, rel_root.as_posix())
            for name in files:
                path = root_path / name
                if path == tmp_ipa:
                    continue
                archive.write(path, (rel_root / name).as_posix())
    os.replace(tmp_ipa, out)

    print(f"IPA: {out}")
    print(f"Bundle: {info.get('CFBundleIdentifier')} ({executable})")
    print(f"Bundled icons: {icon_count}; compression: {args.compression}")
    print(f"IPA size: {out.stat().st_size} bytes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
