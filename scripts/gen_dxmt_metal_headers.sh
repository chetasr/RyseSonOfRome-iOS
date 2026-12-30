#!/usr/bin/env bash
# Generate the four DXMT Metal shader headers. Requires Apple's Metal compiler
# (Xcode on macOS); this is the one-time macOS/CI input to the Linux build.
#
#   gen_dxmt_metal_headers.sh <dxmt-src> <out-dir>
set -euo pipefail
src=${1:?usage: gen_dxmt_metal_headers.sh <dxmt-src> <out-dir>}
out=${2:?usage: gen_dxmt_metal_headers.sh <dxmt-src> <out-dir>}
src=$(cd "$src" && pwd -P)
mkdir -p "$out"
out=$(cd "$out" && pwd -P)

for name in air_msad air_samplepos air_tessellation; do
    metal="$src/src/airconv/shaders/$name.metal"
    [ -f "$metal" ] || { echo "missing $metal" >&2; exit 1; }
    xcrun -sdk macosx metal -std=metal3.1 --target=air64-apple-macos14.0 \
        -c "$metal" -o "$out/$name.air"
    xxd -n "$name" -i "$out/$name.air" "$out/$name.h"
done

[ -f "$src/src/dxmt/dxmt_command.metal" ] || { echo "missing dxmt_command.metal" >&2; exit 1; }
xcrun -sdk macosx metal -std=metal3.1 --target=air64-apple-macos14.0 \
    -c "$src/src/dxmt/dxmt_command.metal" -o "$out/dxmt_command.air"
xcrun -sdk macosx metallib -o "$out/dxmt_command.metallib" "$out/dxmt_command.air"
xxd -n dxmt_command -i "$out/dxmt_command.metallib" "$out/dxmt_command.h"

shasum -a 256 "$out"/*.h > "$out/SHA256SUMS"
cat "$out/SHA256SUMS"
