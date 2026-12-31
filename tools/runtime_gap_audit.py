#!/usr/bin/env python3
"""Audit unimpl_import stubs in the generated game and translated modules.

Reports every weak I_<dll>_dll_<symbol> stub that has no strong handler in the
runtime, src/, or a translated game module. Run before a device build so missing
Win32/D3D/CRT imports are found offline.
"""
from __future__ import annotations

import argparse
import re
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

WEAK_RE = re.compile(
    r'__attribute__\(\(weak\)\)\s+void\s+(I_\w+)\(CPU \*c\)\s*\{\s*'
    r'unimpl_import\(c,\s*"([^"]+)"\);\s*\}'
)
DEF_RE = re.compile(r'\bvoid\s+(I_\w+)\s*\(CPU \*c\)\s*\{')

MACRO_DEFS = {
    'API': lambda a: f'I_api_ms_win_crt_{a[0]}_l1_1_0_dll_{a[1]}',
    'CRT': lambda a: f'I_api_ms_win_crt_{a[0]}_l1_1_0_dll_{a[1]}',
    'CRT_API': lambda a: f'I_api_ms_win_crt_{a[0]}_l1_1_0_dll_{a[1]}',
    'CORE_API': lambda a: f'I_api_ms_win_core_{a[0]}_dll_{a[1]}',
    'EVENTING_API': lambda a: f'I_api_ms_win_eventing_{a[0]}_dll_{a[1]}',
    'UCRT': lambda a: f'I_ucrtbase_dll_{a[0]}',
    'VC': lambda a: f'I_vcruntime140_dll_{a[0]}',
    'CP': lambda a: f'I_msvcp140_dll_{a[0]}',
    'M100': lambda a: f'I_msvcp100_dll_{a[0]}',
}
MACRO_RE = re.compile(r'^\s*(API|CRT|CRT_API|CORE_API|EVENTING_API|UCRT|VC|CP|M100)\(([^)]*)\)\s*\{', re.M)


def generated_tables() -> list[Path]:
    return sorted(ROOT.glob('gen*/tables.c'))


def weak_stubs() -> dict[str, list[tuple[str, str]]]:
    stubs: dict[str, list[tuple[str, str]]] = defaultdict(list)
    for path in generated_tables():
        text = path.read_text(errors='replace')
        required_by = path.parent.name
        for match in WEAK_RE.finditer(text):
            stubs[match.group(1)].append((match.group(2), required_by))
    return stubs


def strong_defs() -> dict[str, str]:
    defs: dict[str, str] = {}
    sources = list((ROOT / 'src').glob('*.c'))
    runtime = ROOT / 'framework' / 'win64' / 'runtime'
    if runtime.exists():
        sources += list(runtime.glob('*.c'))
        sources += list((runtime / 'optional').glob('*.c')) if (runtime / 'optional').exists() else []
    for path in sources:
        text = path.read_text(errors='replace')
        for match in DEF_RE.finditer(text):
            defs.setdefault(match.group(1), str(path.relative_to(ROOT)))
        for match in MACRO_RE.finditer(text):
            macro, args = match.group(1), [a.strip() for a in match.group(2).split(',')]
            arity = 2 if macro in {'API', 'CRT', 'CRT_API', 'CORE_API', 'EVENTING_API'} else 1
            if len(args) == arity:
                defs.setdefault(MACRO_DEFS[macro](args), str(path.relative_to(ROOT)))
    for path in generated_tables():
        text = path.read_text(errors='replace')
        for line in text.splitlines():
            if '__attribute__((weak))' in line or 'unimpl_import' in line:
                continue
            match = DEF_RE.search(line)
            if match:
                defs.setdefault(match.group(1), str(path.relative_to(ROOT)))
    return defs


def category(import_name: str) -> str:
    dll = import_name.split('!', 1)[0].lower()
    if dll.startswith('d3d') or dll.startswith('dxgi') or 'd3dcompiler' in dll:
        return 'D3D/DXGI/Compile'
    if 'fmodex' in dll or 'fmod' in dll or dll.startswith('winmm'):
        return 'Audio/FMOD'
    if dll.startswith(('user32', 'gdi32')):
        return 'User32/GDI'
    if dll.startswith('msvc') or dll.startswith('api-ms-win-crt') or dll.startswith('ucrt'):
        return 'CRT'
    return 'Other'


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument('--list-covered', action='store_true', help='also print handlers that only come from translated modules')
    args = parser.parse_args()

    stubs = weak_stubs()
    defs = strong_defs()
    missing: dict[str, list[tuple[str, str]]] = defaultdict(list)
    translated: list[tuple[str, str, str]] = []
    covered = 0
    for symbol, places in sorted(stubs.items()):
        if symbol in defs:
            covered += 1
            if defs[symbol].startswith('gen_'):
                translated.append((symbol, places[0][0], defs[symbol]))
            continue
        for import_name, required_by in places:
            missing[import_name].append(required_by)

    print(f'weak stubs: {len(stubs)}; covered: {covered}; missing: {len(missing)}')
    if translated and args.list_covered:
        print('\nHandled by translated game modules (not native):')
        for symbol, import_name, source in translated:
            print(f'  {import_name} -> {source}')
    print('\nMissing handlers by category:')
    by_cat: dict[str, list[str]] = defaultdict(list)
    for import_name in sorted(missing):
        by_cat[category(import_name)].append(import_name)
    for cat in sorted(by_cat):
        print(f'\n[{cat}] {len(by_cat[cat])}')
        for import_name in by_cat[cat]:
            places = ', '.join(sorted(set(missing[import_name]))[:4])
            more = '' if len(set(missing[import_name])) <= 4 else ', ...'
            print(f'  {import_name}  ({places}{more})')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
