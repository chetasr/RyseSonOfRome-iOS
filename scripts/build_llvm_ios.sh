#!/usr/bin/env bash
# Cross-build the LLVM 15 static libraries DXMT's airconv needs for arm64 iOS.
# Uses the xtool Darwin SDK and config/ios.toolchain.cmake; no macOS required.
set -euo pipefail
root=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
llvm_src=${LLVM_SRC:-$root/third_party/llvm-project}
host_build=${LLVM_HOST_BUILD:-$root/third_party/llvm-host-build}
ios_build=${LLVM_IOS_BUILD:-$root/third_party/llvm-ios-build}
install=${LLVM_IOS_INSTALL:-$root/third_party/llvm-ios-install}
jobs=${JOBS:-$(nproc)}

[ -f "$llvm_src/llvm/CMakeLists.txt" ] || {
    echo "missing LLVM source at $llvm_src" >&2
    exit 1
}
[ -x "$host_build/bin/llvm-tblgen" ] || {
    echo "missing host llvm-tblgen at $host_build/bin/llvm-tblgen" >&2
    exit 1
}

patch="$root/patches/llvm-15-ios-addllvm.patch"
if ! git -C "$llvm_src" apply --reverse --check "$patch" >/dev/null 2>&1; then
    git -C "$llvm_src" apply "$patch"
fi

if [ ! -f "$ios_build/build.ninja" ]; then
    cmake -G Ninja -S "$llvm_src/llvm" -B "$ios_build" \
        -DCMAKE_TOOLCHAIN_FILE="$root/config/ios.toolchain.cmake" \
        -DCMAKE_BUILD_TYPE=Release \
        -DCMAKE_OSX_DEPLOYMENT_TARGET=18.0 \
        -DCMAKE_OSX_ARCHITECTURES=arm64 \
        -DLLVM_HOST_TRIPLE=arm64-apple-ios18.0 \
        -DLLVM_DEFAULT_TARGET_TRIPLE=arm64-apple-ios18.0 \
        -DLLVM_TARGETS_TO_BUILD= \
        -DLLVM_BUILD_TOOLS=Off \
        -DLLVM_BUILD_UTILS=Off \
        -DLLVM_INSTALL_TOOLCHAIN_ONLY=On \
        -DLLVM_INCLUDE_TOOLS=Off \
        -DLLVM_INCLUDE_TESTS=Off \
        -DLLVM_INCLUDE_BENCHMARKS=Off \
        -DLLVM_INCLUDE_EXAMPLES=Off \
        -DLLVM_INCLUDE_DOCS=Off \
        -DLLVM_ENABLE_BINDINGS=Off \
        -DLLVM_ENABLE_ZLIB=Off \
        -DLLVM_ENABLE_ZSTD=Off \
        -DLLVM_ENABLE_TERMINFO=Off \
        -DLLVM_ENABLE_LIBXML2=Off \
        -DLLVM_ENABLE_Z3_SOLVER=Off \
        -DLLVM_ENABLE_PROJECTS= \
        -DLLVM_TABLEGEN="$host_build/bin/llvm-tblgen" \
        -DCMAKE_POLICY_VERSION_MINIMUM=3.5 \
        -DCMAKE_CXX_FLAGS="-Wno-error"
fi

ninja -C "$ios_build" -t targets all \
    | grep -oE 'lib/libLLVM[A-Za-z0-9_]*\.a' | sort -u > "$ios_build/needed-libs.txt"
[ -s "$ios_build/needed-libs.txt" ] || { echo "no LLVM library targets found" >&2; exit 1; }
ninja -C "$ios_build" -j "$jobs" $(cat "$ios_build/needed-libs.txt")

rm -rf "$install"
mkdir -p "$install/lib" "$install/include"
for lib in "$ios_build"/lib/libLLVM*.a; do
    [ -f "$lib" ] || continue
    ln -sf "$lib" "$install/lib/$(basename "$lib")"
done
cp -a "$llvm_src/llvm/include/." "$install/include/"
cp -a "$ios_build/include/." "$install/include/"
echo "LLVM iOS libraries: $(ls "$install/lib"/libLLVM*.a | wc -l)"
