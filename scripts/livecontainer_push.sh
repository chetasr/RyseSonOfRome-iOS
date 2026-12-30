#!/usr/bin/env bash
# Deploy an unsigned IPA or game data into LiveContainer over USB (no signing).
#   scripts/livecontainer_push.sh <ipa-inside-repo> [options]
set -euo pipefail
root=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
args=()
for arg in "$@"; do
    case "$arg" in
        "$root"/*) args+=("/workspace/${arg#"$root"/}") ;;
        *) args+=("$arg") ;;
    esac
done
exec "$root/scripts/dev.sh" python3 /workspace/scripts/livecontainer_push.py "${args[@]}"
