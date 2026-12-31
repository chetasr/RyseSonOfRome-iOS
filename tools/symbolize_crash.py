#!/usr/bin/env python3
"""Annotate Ryse crash log addresses with symbols from the built app binary.

Uses the bridge address logged by d3d11_dxmt.c plus `_call_known_function` in
llvm-nm to recover the preferred load slide, then maps runtime addresses in
[rt] crash lines and register dumps back to Mach-O symbols.
"""
from __future__ import annotations

import bisect
import re
import subprocess
import sys
from pathlib import Path


def load_symbols(binary: str):
    out = subprocess.check_output(["llvm-nm", "-n", binary], text=True, errors="replace")
    syms = []
    for line in out.splitlines():
        parts = line.split()
        if len(parts) >= 3 and all(c in "0123456789abcdefABCDEF" for c in parts[0]):
            syms.append((int(parts[0], 16), parts[2]))
    syms.sort()
    addrs = [a for a, _ in syms]
    return syms, addrs


def nearest(syms, addrs, addr):
    if not addrs:
        return None
    i = bisect.bisect_right(addrs, addr) - 1
    if i < 0:
        return None
    base, name = syms[i]
    if addr - base > 0x20000:
        return None
    return name, addr - base


def main() -> int:
    if len(sys.argv) != 3:
        print(f"usage: {sys.argv[0]} <log> <app-binary>", file=sys.stderr)
        return 2
    log = Path(sys.argv[1]).read_text(errors="replace")
    syms, addrs = load_symbols(sys.argv[2])
    by_name = {name: addr for addr, name in syms}
    bridge = re.search(r"bridge (0x[0-9a-fA-F]+)", log)
    preferred_bridge = by_name.get("_call_known_function") or by_name.get("call_known_function")
    slide = 0
    if bridge and preferred_bridge is not None:
        slide = int(bridge.group(1), 16) - preferred_bridge
        print(f"# slide=0x{slide:x} (bridge={bridge.group(1)}, preferred=0x{preferred_bridge:x})")
    lo, hi = (addrs[0], addrs[-1]) if addrs else (0, 0)

    def fmt(addr: int) -> str:
        pref = addr - slide if slide else addr
        hit = None
        if lo <= pref <= hi:
            hit = nearest(syms, addrs, pref)
        if not hit:
            pref = addr
            if lo <= pref <= hi:
                hit = nearest(syms, addrs, pref)
        if hit:
            name, off = hit
            return f"0x{pref:x} {name}+0x{off:x}"
        return f"0x{addr:x} (no symbol)"

    def annotate(line: str) -> str:
        parts = []
        seen = set()
        for m in re.finditer(r"0x[0-9a-fA-F]{7,}", line):
            addr = int(m.group(0), 16)
            if addr in seen or not (lo <= addr or addr >= 0x100000000):
                continue
            seen.add(addr)
            parts.append(fmt(addr))
        return line + "".join(f"\n    -> {p}" for p in parts)

    interesting = ("[d3d11]", "[rt]", "signal ", "in function ", "unknown host target",
                   "indirect call", "unimplemented import", "stack:", "native pc", "native lr")
    lines = log.splitlines()
    for i, line in enumerate(lines):
        if any(tag in line for tag in interesting) or re.match(r"^  [a-z0-9]+=", line):
            print(annotate(line))
        elif line.startswith("  in function "):
            print(annotate(line))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
