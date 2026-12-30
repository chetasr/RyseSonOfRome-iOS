#!/usr/bin/env python3
"""Inspect PE32/PE32+ files and write the Ryse game manifest.

No external dependencies: uses only struct and hashlib so it works in the
translator venv and in the dev container before lief is installed.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
from pathlib import Path

IMAGE_FILE_MACHINE = {0x8664: "x86-64", 0x14C: "x86", 0xAA64: "arm64"}
DIR_IMPORT = 1
DIR_EXCEPTION = 3


def _u16(buf: bytes, off: int) -> int:
    return struct.unpack_from("<H", buf, off)[0]


def _u32(buf: bytes, off: int) -> int:
    return struct.unpack_from("<I", buf, off)[0]


def _u64(buf: bytes, off: int) -> int:
    return struct.unpack_from("<Q", buf, off)[0]


def _cstr(buf: bytes, off: int) -> str:
    if off < 0 or off >= len(buf):
        return ""
    end = buf.find(b"\0", off)
    if end < 0:
        end = len(buf)
    return buf[off:end].decode("ascii", "replace")


def parse_pe(path: Path) -> dict:
    data = path.read_bytes()
    if len(data) < 0x40 or data[:2] != b"MZ":
        raise ValueError(f"{path}: not a DOS/PE file")
    pe = _u32(data, 0x3C)
    if pe + 24 > len(data) or data[pe:pe + 4] != b"PE\0\0":
        raise ValueError(f"{path}: missing PE signature")
    coff = pe + 4
    machine = _u16(data, coff)
    number_of_sections = _u16(data, coff + 2)
    size_of_optional_header = _u16(data, coff + 16)
    optional = coff + 20
    if optional + size_of_optional_header > len(data):
        raise ValueError(f"{path}: truncated optional header")
    magic = _u16(data, optional)
    if magic == 0x20B:
        is_pe32_plus = True
        image_base_off = optional + 24
        image_base = _u64(data, image_base_off)
        num_rva_off = optional + 108
        data_dirs_off = optional + 112
    elif magic == 0x10B:
        is_pe32_plus = False
        image_base = _u32(data, optional + 28)
        num_rva_off = optional + 92
        data_dirs_off = optional + 96
    else:
        raise ValueError(f"{path}: unknown optional header magic 0x{magic:x}")
    entry_rva = _u32(data, optional + 16)
    size_when_loaded = _u32(data, optional + 56)
    num_rva = _u32(data, num_rva_off)
    num_rva = min(num_rva, (optional + size_of_optional_header - data_dirs_off) // 8)
    data_dirs = []
    for i in range(num_rva):
        off = data_dirs_off + i * 8
        data_dirs.append((_u32(data, off), _u32(data, off + 4)))

    sections = []
    section_table = optional + size_of_optional_header
    for i in range(number_of_sections):
        off = section_table + i * 40
        if off + 40 > len(data):
            raise ValueError(f"{path}: truncated section table")
        name = data[off:off + 8].split(b"\0", 1)[0].decode("ascii", "replace")
        vsize = _u32(data, off + 8)
        va = _u32(data, off + 12)
        raw_size = _u32(data, off + 16)
        raw_ptr = _u32(data, off + 20)
        characteristics = _u32(data, off + 36)
        sections.append({
            "name": name,
            "va": va,
            "vsize": vsize,
            "raw_size": raw_size,
            "raw_ptr": raw_ptr,
            "characteristics": characteristics,
        })

    def rva_to_off(rva: int) -> int | None:
        for s in sections:
            size = max(s["vsize"], s["raw_size"])
            if s["va"] <= rva < s["va"] + size:
                delta = rva - s["va"]
                if delta < s["raw_size"]:
                    pos = s["raw_ptr"] + delta
                    if pos < len(data):
                        return pos
        return None

    def section_for_rva(rva: int) -> str:
        for s in sections:
            size = max(s["vsize"], s["raw_size"])
            if s["va"] <= rva < s["va"] + size:
                return s["name"]
        return ""

    def dir_at(index: int) -> tuple[int, int]:
        return data_dirs[index] if index < len(data_dirs) else (0, 0)

    exception_rva, exception_size = dir_at(DIR_EXCEPTION)
    exception_count = exception_size // 12 if exception_size else 0
    if not exception_count:
        for s in sections:
            if s["name"] == ".pdata":
                exception_count = max(s["vsize"], s["raw_size"]) // 12
                break

    import_rva, import_size = dir_at(DIR_IMPORT)
    imports: dict[str, int] = {}
    if import_rva and import_size:
        off = rva_to_off(import_rva)
        while off is not None and off + 20 <= len(data):
            oft = _u32(data, off)
            name_rva = _u32(data, off + 12)
            ft = _u32(data, off + 16)
            if not (oft or name_rva or ft):
                break
            name_off = rva_to_off(name_rva)
            dll = _cstr(data, name_off) if name_off is not None else ""
            thunk_rva = oft or ft
            thunk_off = rva_to_off(thunk_rva) if thunk_rva else None
            count = 0
            if thunk_off is not None:
                step = 8 if is_pe32_plus else 4
                while thunk_off + step <= len(data) and count < 1_000_000:
                    val = _u64(data, thunk_off) if is_pe32_plus else _u32(data, thunk_off)
                    if val == 0:
                        break
                    count += 1
                    thunk_off += step
            if dll:
                imports[dll] = imports.get(dll, 0) + count
            off += 20

    bind_section = any(s["name"] == ".bind" for s in sections)
    entry_section = section_for_rva(entry_rva)
    return {
        "file": str(path),
        "size": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
        "machine": f"0x{machine:04x}",
        "machine_name": IMAGE_FILE_MACHINE.get(machine, "unknown"),
        "pe32_plus": is_pe32_plus,
        "image_base": f"0x{image_base:x}",
        "size_when_loaded": size_when_loaded,
        "entry_point": f"0x{entry_rva:x}",
        "entry_section": entry_section,
        "sections": sections,
        "exception_directory_entries": exception_count,
        "imports": imports,
        "has_bind_section": bind_section,
        "steamstub_candidate": bind_section or entry_section not in ("", ".text"),
    }


def print_summary(info: dict) -> None:
    print(f"{info['file']}")
    print(f"  size: {info['size']}  sha256: {info['sha256']}")
    print(
        f"  machine: {info['machine']} ({info['machine_name']})  pe32+: {info['pe32_plus']}  "
        f"image_base: {info['image_base']}  entry: {info['entry_point']} ({info['entry_section'] or '?'})"
    )
    print(f"  sections: {len(info['sections'])}")
    for s in info["sections"]:
        print(
            f"    {s['name']:<8} va=0x{s['va']:x} vsize=0x{s['vsize']:x} "
            f"raw=0x{s['raw_size']:x} chars=0x{s['characteristics']:x}"
        )
    print(f"  .pdata exception entries: {info['exception_directory_entries']}")
    if info["imports"]:
        print(f"  imports ({len(info['imports'])} libraries):")
        for dll, count in sorted(info["imports"].items()):
            print(f"    {dll}: {count} functions")
    else:
        print("  imports: none")
    if info["has_bind_section"] or info["steamstub_candidate"]:
        print(f"  SteamStub candidate: yes (bind={info['has_bind_section']}, entry_section={info['entry_section'] or '?'})")
    else:
        print("  SteamStub candidate: no")


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("paths", nargs="*", help="PE files to inspect")
    ap.add_argument("--dir", help="directory containing .exe/.dll files to inspect")
    ap.add_argument("--manifest", help="write JSON manifest for the inspected files")
    ap.add_argument("--json", action="store_true", help="print JSON to stdout instead of summaries")
    args = ap.parse_args(argv)

    paths = [Path(p) for p in args.paths]
    if args.dir:
        directory = Path(args.dir)
        if not directory.is_dir():
            print(f"not a directory: {directory}", file=sys.stderr)
            return 2
        paths.extend(sorted(
            p for p in directory.iterdir()
            if p.is_file() and p.suffix.lower() in (".exe", ".dll")
        ))
    if not paths:
        ap.error("no input files (pass paths or --dir)")

    results = []
    failed = False
    for path in paths:
        try:
            info = parse_pe(path)
        except (ValueError, OSError) as exc:
            print(f"error: {exc}", file=sys.stderr)
            failed = True
            continue
        results.append(info)
        if not args.json:
            print_summary(info)

    if args.manifest:
        manifest = {
            "schema": 1,
            "files": results,
        }
        out = Path(args.manifest)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(manifest, indent=2) + "\n")
        print(f"wrote {out} ({len(results)} files)")
    if args.json:
        print(json.dumps(results, indent=2))
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
