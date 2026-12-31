#!/usr/bin/env python3
"""Turn an iOS arm64 Mach-O executable into a dylib-shaped guest binary.

Matches LiveContainer's LCPatchExecSlice so the binary can be dlopen'ed by
LiveContainer's launcher even if its cached LCAppInfo skips re-patching:
sets MH_DYLIB, clears PIE, shrinks __PAGEZERO, inserts LC_ID_DYLIB at the
front, and adds the TweakLoader LC_LOAD_DYLIB.
"""
import argparse
import struct
import sys
from pathlib import Path

MH_MAGIC_64 = 0xFEEDFACF
MH_DYLIB = 6
LC_SEGMENT_64 = 0x19
LC_LOAD_DYLIB = 0xC
LC_ID_DYLIB = 0xD
MH_PIE = 0x200000
MH_NO_REEXPORTED_DYLIBS = 0x80000
TWEAK_LOADER = "@loader_path/../../Tweaks/TweakLoader.dylib"


def align8(n):
    return (n + 7) & ~7


def dylib_command(cmd, name):
    raw = name.encode() + b"\0"
    size = 24 + align8(len(raw))
    out = struct.pack("<IIIIII", cmd, size, 24, 2, 0x10000, 0x10000)
    out += raw
    out += b"\0" * (size - len(out))
    return out


def patch(path, identifier=None, inject=True):
    data = bytearray(Path(path).read_bytes())
    magic, cputype, cpusub, filetype, ncmds, sizeofcmds, flags, reserved = struct.unpack_from("<IiiIIIII", data, 0)
    if magic != MH_MAGIC_64 or cputype != 0x0100000C:
        raise SystemExit("not a thin arm64 Mach-O")
    cmds_start = 32
    cmds = bytes(data[cmds_start:cmds_start + sizeofcmds])
    # find the first section data offset to make sure the load-command area has room
    off = 0
    min_data = None
    pagezero = None
    has_id = False
    for _ in range(ncmds):
        cmd, size = struct.unpack_from("<II", cmds, off)
        if cmd == LC_SEGMENT_64:
            segname = cmds[off + 8:off + 24].rstrip(b"\0")
            if segname == b"__PAGEZERO":
                pagezero = off
            nsects = struct.unpack_from("<I", cmds, off + 64)[0]
            for j in range(nsects):
                sec_off = off + 72 + j * 80
                section_offset = struct.unpack_from("<I", cmds, sec_off + 48)[0]
                if section_offset and (min_data is None or section_offset < min_data):
                    min_data = section_offset
        if cmd == LC_ID_DYLIB:
            has_id = True
        off += size
    if off != sizeofcmds:
        raise SystemExit(f"load command size mismatch: {off} != {sizeofcmds}")
    new = bytearray(cmds)
    if pagezero is not None:
        va, vs = struct.unpack_from("<QQ", new, pagezero + 24)
        if va == 0:
            struct.pack_into("<QQ", new, pagezero + 24, 0x100000000 - 0x4000, 0x4000)
    if not has_id:
        ident = identifier or Path(path).name
        new = bytearray(dylib_command(LC_ID_DYLIB, ident)) + new
    if inject and TWEAK_LOADER.encode() not in new:
        new += dylib_command(LC_LOAD_DYLIB, TWEAK_LOADER)
    header_new_size = 32 + len(new)
    if min_data is not None and header_new_size > min_data:
        raise SystemExit(f"no room for load commands: need {header_new_size}, section data at {min_data}")
    struct.pack_into("<IIIIIIII", data, 0, magic, cputype, cpusub, MH_DYLIB, ncmds + (0 if has_id else 1) + (1 if inject and TWEAK_LOADER.encode() not in cmds else 0), len(new), (flags | MH_NO_REEXPORTED_DYLIBS) & ~MH_PIE, reserved)
    data[cmds_start:cmds_start + len(new)] = new
    Path(path).write_bytes(data)
    print(f"patched {path}: filetype=MH_DYLIB ncmds={ncmds + (0 if has_id else 1) + (1 if inject and TWEAK_LOADER.encode() not in cmds else 0)}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("binary")
    ap.add_argument("--identifier")
    ap.add_argument("--no-inject", action="store_true")
    args = ap.parse_args()
    patch(args.binary, args.identifier, not args.no_inject)


if __name__ == "__main__":
    main()
