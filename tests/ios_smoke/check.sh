#!/usr/bin/env bash
# Build and package the minimal iOS smoke app on Linux, then verify the Mach-O
# platform and IPA contents. Run inside the devcontainer at /workspace.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
make -j8 clean >/dev/null 2>&1 || true
make -j8 runtime >/dev/null
make -j8 boot >/dev/null
make -j8 app >/dev/null
python3 ../../scripts/package_ipa.py \
    --app ../../build/tests/ios_smoke/RyseSmoke.app \
    --out ../../build/tests/ios_smoke/RyseSmoke.ipa >/dev/null
bin=../../build/tests/ios_smoke/RyseSmoke.app/RyseSmoke
file "$bin"
llvm-objdump --macho --private-headers "$bin" | grep -q 'platform ios'
python3 - "$bin" <<'PY'
import sys
from pathlib import Path
p = Path(sys.argv[1])
assert p.stat().st_mode & 0o111, "executable bit lost"
PY
unzip -l ../../build/tests/ios_smoke/RyseSmoke.ipa | grep -q 'Payload/RyseSmoke.app/RyseSmoke'
echo "ios-smoke-ok"
