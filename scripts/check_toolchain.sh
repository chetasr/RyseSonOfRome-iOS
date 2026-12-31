#!/usr/bin/env bash
# Verify the Linux iOS toolchain needed for the Ryse recomp build.
set -euo pipefail
root=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
"$root/scripts/dev.sh" bash -lc '
set -euo pipefail
clang --version | head -1
llvm-ar --version | head -1
xtool --version
sdk=$(ls -d "$HOME"/.swiftpm/swift-sdks/darwin.artifactbundle/Developer/Platforms/iPhoneOS.platform/Developer/SDKs/iPhoneOS*.sdk | head -1)
[ -d "$sdk" ] || { echo "missing iPhoneOS SDK" >&2; exit 1; }
ld64=$(ls "$HOME"/.swiftpm/swift-sdks/darwin.artifactbundle/toolset/bin/orig/ld64.lld 2>/dev/null || true)
[ -n "$ld64" ] || ld64=$(ls "$HOME"/.swiftpm/swift-sdks/darwin.artifactbundle/toolset/bin/ld64.lld)
[ -x "$ld64" ] || { echo "missing ld64.lld" >&2; exit 1; }
work=$(mktemp -d)
trap "rm -rf $work" EXIT
cd "$work"
printf "cmake_minimum_required(VERSION 3.25)\nproject(t LANGUAGES C)\nadd_executable(t main.c)\n" > CMakeLists.txt
printf "int main(void){return 0;}\n" > main.c
cmake -G Ninja -DCMAKE_TOOLCHAIN_FILE=/workspace/config/ios.toolchain.cmake . >/dev/null
cmake --build . >/dev/null
bin=$(find . -type f -name t | head -1)
file "$bin"
llvm-objdump --macho --private-headers "$bin" | grep -q "platform ios"
echo "toolchain-ok"
'
