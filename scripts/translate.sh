#!/usr/bin/env bash
# Translate Ryse.exe and its modules inside the dev container.
set -euo pipefail
root=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
log=${LOG:-build/translation.log}

if [ "${RYSE_IN_CONTAINER:-0}" = "1" ] || [ "$(pwd -P)" = "/workspace" ]; then
    cd "$root"
    exec make gen PLATFORM=ios
fi

mkdir -p "$root/build"
./scripts/dev.sh bash -lc "cd /workspace && LOG=/workspace/$log make gen > /workspace/$log 2>&1"
rc=$?
tail -40 "$root/$log"
exit $rc
