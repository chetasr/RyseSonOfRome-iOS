#!/usr/bin/env python3
"""Classify Ryse's Bin64 DLLs and compute the translated-DLL address requirement."""
from __future__ import annotations

import argparse
import re
import sys
from collections import Counter, deque
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "framework" / "tools"))
sys.path.insert(0, str(ROOT / "tools"))

from analyze_pe import parse_pe  # noqa: E402
from sdk import modules as fw_modules  # noqa: E402

DLL_RANGE_START = 0x160000000
DLL_RANGE_SIZE = 0x4000000
DLL_ALIGNMENT = 0x100000


def read_dll_segment_size(framework: Path) -> int:
    rt = (framework / "win64" / "runtime" / "rt.c").read_text(errors="replace")
    match = re.search(r"^#define\s+DLL_SEGMENT_SIZE\s+\(?(0x[0-9a-fA-F]+)ull?\)?", rt, re.M)
    if not match:
        raise SystemExit("analyze_imports: could not find DLL_SEGMENT_SIZE in rt.c")
    return int(match.group(1), 16)


def optional_runtime_dlls(framework: Path) -> set[str]:
    names = set()
    for source in (framework / "win64" / "runtime" / "optional").glob("*.c"):
        names.update(name.lower() for name in re.findall(r"^void I_(\w+?)_dll_", source.read_text(errors="replace"), re.M))
    return names


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    default_game = ROOT / "game"
    if not (default_game / "Bin64" / "Ryse.exe").is_file():
        default_game = Path.home() / ".steam/debian-installation/steamapps/common/Ryse Son of Rome"
    ap.add_argument("--game-dir", default=str(default_game), help="Steam game root (contains Bin64/Ryse.exe)")
    ap.add_argument("--report", default=str(ROOT / "build" / "imports-report.txt"))
    args = ap.parse_args(argv)

    game_dir = Path(args.game_dir)
    bin64 = game_dir / "Bin64"
    exe = bin64 / "Ryse.exe"
    framework = ROOT / "framework"
    if not exe.is_file():
        print(f"analyze_imports: missing {exe}", file=sys.stderr)
        return 2

    png = parse_pe(exe)
    files = {}
    for path in sorted(bin64.iterdir()):
        if path.is_file() and path.suffix.lower() == ".dll":
            try:
                files[path.name.lower()] = (path.name, parse_pe(path))
            except ValueError as exc:
                print(f"warning: {exc}", file=sys.stderr)

    runtime = fw_modules.runtime_dlls()
    optional = optional_runtime_dlls(framework)
    in_folder = set(files)

    # BFS from Ryse.exe, following imports that resolve to Bin64 DLLs. Runtime-provided DLLs are leaves.
    needed_by: dict[str, list[str]] = {}
    order: list[str] = []
    queue = deque()
    for dll in png["imports"]:
        queue.append((exe.name, dll))
    seen_edges = set()
    while queue:
        importer, dll = queue.popleft()
        key = dll.lower()
        if key not in in_folder or (importer, key) in seen_edges:
            continue
        seen_edges.add((importer, key))
        needed_by.setdefault(key, [])
        if importer not in needed_by[key]:
            needed_by[key].append(importer)
        name = files[key][0]
        mod = fw_modules.module_name(name)
        if mod in runtime or mod in optional:
            continue
        if key not in order:
            order.append(key)
        for next_dll in files[key][1]["imports"]:
            queue.append((name, next_dll))

    lines = []
    lines.append("Ryse.exe direct imports:")
    for dll, count in sorted(png["imports"].items(), key=lambda item: item[0].lower()):
        lines.append(f"  {dll}: {count} functions")
    lines.append("")
    lines.append(f"{'DLL':<26} {'machine':<8} {'loaded':>10} {'runtime':<16} {'class':<12} needed by")
    loaded_total = 0
    aligned_total = 0
    game_code = []
    for key, (name, info) in sorted(files.items()):
        mod = fw_modules.module_name(name)
        if mod in runtime:
            status = "yes"
        elif mod in optional:
            status = "optional"
        else:
            status = "no"
        if key in order:
            cls = "game-code"
            game_code.append(name)
            loaded_total += info["size_when_loaded"]
            aligned_total += ((info["size_when_loaded"] + DLL_ALIGNMENT - 1) // DLL_ALIGNMENT) * DLL_ALIGNMENT
        elif status != "no":
            cls = "runtime"
        else:
            cls = "not-needed"
        needed = ", ".join(needed_by.get(key, [])) or "-"
        lines.append(
            f"{name:<26} {info['machine']:<8} {info['size_when_loaded']:>10} {status:<16} {cls:<12} {needed}"
        )
    lines.append("")
    lines.append(f"game-code DLLs: {len(game_code)}")
    for name in game_code:
        lines.append(f"  {name}")
    segment_size = read_dll_segment_size(framework)
    lines.append(
        f"loaded total: {loaded_total} bytes ({loaded_total / 1024 / 1024:.2f} MiB), "
        f"1 MiB-aligned total: {aligned_total} bytes ({aligned_total / 1024 / 1024:.2f} MiB)"
    )
    lines.append(
        f"DLL_SEGMENT_SIZE: 0x{segment_size:x} ({segment_size / 1024 / 1024:.0f} MiB) "
        f"at 0x{DLL_RANGE_START:x} .. 0x{DLL_RANGE_START + DLL_RANGE_SIZE:x}"
    )
    if aligned_total > segment_size:
        lines.append("WARNING: game-code DLLs exceed DLL_SEGMENT_SIZE; the runtime range must be expanded")
    else:
        lines.append("fits in the runtime DLL range")

    text = "\n".join(lines) + "\n"
    print(text, end="")
    report = Path(args.report)
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
