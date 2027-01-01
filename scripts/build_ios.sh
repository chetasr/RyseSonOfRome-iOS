#!/usr/bin/env bash
# Build Ryse: Son of Rome for iOS and package an unsigned IPA for LiveContainer.
set -euo pipefail
root=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
cd "$root"

./scripts/prepare_game.sh

if [ "${RYSE_SKIP_TRANSLATE:-0}" != "1" ]; then
    if [ ! -f build/gen_live/tables.c ] || [ -n "$(find build/gen_live -name '*.c' -newer build/orig/Ryse.exe -print -quit 2>/dev/null)" ]; then
        ./scripts/translate.sh
    fi
fi

./scripts/dev.sh bash -lc 'cd /workspace && make -j$(nproc) app PLATFORM=ios BUILD=build/ios D3D11_BACKEND=dxmt'
./scripts/dev.sh bash -lc 'cd /workspace && python3 tools/patch_guest_macho.py build/ios/RyseSonOfRome.app/RyseSonOfRome'
python3 scripts/package_ipa.py --app build/ios/RyseSonOfRome.app --out build/RyseSonOfRome.ipa
ls -lh build/ios/RyseSonOfRome.app/RyseSonOfRome build/RyseSonOfRome.ipa
