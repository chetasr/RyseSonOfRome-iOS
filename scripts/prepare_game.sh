#!/usr/bin/env bash
# Verify the player's Steam install, unwrap SteamStub, and record the manifest.
set -euo pipefail
root=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
default_game="$root/local/game"
if [ ! -f "$default_game/Bin64/Ryse.exe" ]; then
    default_game="$HOME/.steam/debian-installation/steamapps/common/Ryse Son of Rome"
fi
game_dir=${GAME_DIR:-$default_game}
wrapped=${WRAPPED_EXE:-$game_dir/Bin64/Ryse.exe}
out_dir=${OUT_DIR:-$root/build/orig}
out=$out_dir/Ryse.exe
manifest=${MANIFEST:-$root/build/game-manifest.json}
sha_wrapped=${SHA_WRAPPED:-7e9685d77940dfcdfa0f15529242bf3e2c1bb744b44506720db94c1c4b17a20d}
sha_unwrapped=${SHA_UNWRAPPED:-a1a08590d662320c7a5fc6bec6e1047b35f9397913c247f368e5db19619c719f}

fail() { echo "prepare_game: $*" >&2; exit 1; }

[ -f "$wrapped" ] || fail "missing $wrapped (set GAME_DIR to the Steam install or WRAPPED_EXE to the exe)"
[ -n "$sha_wrapped" ] || fail "SHA_WRAPPED is not set; pin the wrapped Ryse.exe hash first"
[ -n "$sha_unwrapped" ] || fail "SHA_UNWRAPPED is not set; pin the unwrapped Ryse.exe hash first"

got=$(sha256sum "$wrapped" | awk '{print $1}')
mkdir -p "$out_dir"
rm -f "$out"

if [ "$got" = "$sha_wrapped" ]; then
    candidate=$("$root/tools/analyze_pe.py" --json "$wrapped" | python3 -c \
        'import json,sys; d=json.load(sys.stdin)[0]; print("1" if d.get("steamstub_candidate") else "0")')
    if [ "$candidate" = "1" ]; then
        "$root/tools/unwrap_steamstub.py" "$wrapped" "$out"
        echo "prepare_game: unwrapped SteamStub wrapper"
    else
        fail "Ryse.exe hash matches SHA_WRAPPED but no SteamStub wrapper was detected"
    fi
elif [ "$got" = "$sha_unwrapped" ]; then
    cp -- "$wrapped" "$out"
    echo "prepare_game: Ryse.exe is already unwrapped"
else
    fail "unexpected Ryse.exe hash $got (expected wrapped $sha_wrapped or unwrapped $sha_unwrapped)"
fi

got_out=$(sha256sum "$out" | awk '{print $1}')
[ "$got_out" = "$sha_unwrapped" ] || fail "unwrapped hash mismatch: got $got_out, expected $sha_unwrapped"

"$root/tools/analyze_pe.py" --dir "$(dirname "$wrapped")" --manifest "$manifest" >/dev/null
python3 - "$manifest" "$sha_wrapped" "$sha_unwrapped" "$wrapped" "$out" <<'PY'
import json
import sys
from pathlib import Path

manifest_path, wrapped_sha, unwrapped_sha, wrapped, out = sys.argv[1:]
path = Path(manifest_path)
data = json.loads(path.read_text())
data["wrapped_sha256"] = wrapped_sha
data["unwrapped_sha256"] = unwrapped_sha
data["wrapped_exe"] = wrapped
data["unwrapped_exe"] = out
path.write_text(json.dumps(data, indent=2) + "\n")
PY

python3 - "$root/tools/analyze_pe.py" "$out" <<'PY'
import json
import subprocess
import sys

analyzer, out = sys.argv[1:]
info = json.loads(subprocess.check_output([analyzer, "--json", out]))[0]
if info["has_bind_section"] or info["entry_section"] == ".bind":
    raise SystemExit("prepare_game: output still has a .bind section or entry in .bind")
PY

echo "prepare_game: ok ($out)"
