#!/usr/bin/env bash
# Fetch the Ryse log from LiveContainer over USB, e.g. scripts/device_logs.sh --out build/device.log
set -euo pipefail
root=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
exec "$root/scripts/dev.sh" python3 /workspace/scripts/device_logs.py "$@"
