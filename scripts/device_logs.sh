#!/usr/bin/env bash
# Fetch Ryse's Recomp log from the attached iPhone via LiveContainer + ifuse.
#   scripts/device_logs.sh [--bundle-id local.ryse.recomp] [--tail 100]
set -euo pipefail
root=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
bundle_id=${RYSE_BUNDLE_ID:-local.ryse.recomp}
tail_lines=100
while [ "$#" -gt 0 ]; do
    case "$1" in
        --bundle-id) bundle_id=$2; shift 2 ;;
        --tail) tail_lines=$2; shift 2 ;;
        *) echo "unknown option: $1" >&2; exit 2 ;;
    esac
done
quoted_bundle=$(printf '%q' "$bundle_id")
quoted_tail=$(printf '%q' "$tail_lines")
"$root/scripts/dev.sh" bash -lc "
set -euo pipefail
mount=/mnt/ryseapp
mkdir -p \"\$mount\"
ifuse --documents com.kdt.livecontainer \"\$mount\"
cleanup() { fusermount -u \"\$mount\" 2>/dev/null || umount \"\$mount\" 2>/dev/null || true; }
trap cleanup EXIT
app_dir=\"\$mount/Applications/$quoted_bundle.app\"
[ -d \"\$app_dir\" ] || { echo \"no LiveContainer bundle: \$app_dir\" >&2; exit 1; }
python3 - \"\$app_dir\" <<'PY'
import os, plistlib, sys
with open(os.path.join(sys.argv[1], 'LCAppInfo.plist'), 'rb') as f:
    info = plistlib.load(f)
uuid = info.get('LCDataUUID')
if not uuid:
    raise SystemExit('no LCDataUUID; launch the app once in LiveContainer')
print(uuid)
PY
uuid=\$(python3 - \"\$app_dir\" <<'PY'
import os, plistlib, sys
with open(os.path.join(sys.argv[1], 'LCAppInfo.plist'), 'rb') as f:
    print(plistlib.load(f).get('LCDataUUID', ''))
PY
)
mkdir -p /workspace/build/logs
log=\"\$mount/Data/Application/\$uuid/Library/Logs/Ryse-recomp.log\"
if [ ! -f \"\$log\" ]; then
    echo \"no log at \$log; looking for logs:\" >&2
    find \"\$mount/Data/Application/\$uuid\" -iname '*.log' -o -iname '*Ryse*' | head -30 >&2 || true
    exit 1
fi
out=\"/workspace/build/logs/Ryse-recomp-\$(date +%s).log\"
cp \"\$log\" \"\$out\"
echo \"saved: \$out\"
tail -n $quoted_tail \"\$out\"
"
