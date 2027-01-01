#!/usr/bin/env bash
# Build DXMT's native D3D11/DXGI frontend and Metal layer as an arm64 iOS
# static archive from the Linux xtool SDK. Consumes third_party/llvm-ios-install
# and resources/dxmt-generated-ios (the one-time macOS Metal header output).
set -euo pipefail
root=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
dxmt=${DXMT_SRC:-$root/third_party/dxmt}
build=${DXMT_IOS_BUILD:-$root/build/ios/dxmt-ios-build}
llvm=${LLVM_IOS_INSTALL:-$root/third_party/llvm-ios-install}
headers=${DXMT_IOS_HEADERS:-$root/resources/dxmt-generated-ios}
jobs=${JOBS:-$(nproc)}
trace=${DXMT_TRACE:-0}

[ -f "$dxmt/src/winemetal/unix/winemetal_unix.c" ] || { echo "missing DXMT source at $dxmt" >&2; exit 1; }
[ -f "$llvm/include/llvm/IR/Module.h" ] || { echo "missing LLVM iOS install at $llvm (run scripts/build_llvm_ios.sh)" >&2; exit 1; }
for h in air_msad.h air_samplepos.h air_tessellation.h dxmt_command.h; do
    [ -f "$headers/$h" ] || { echo "missing $headers/$h (generate with scripts/gen_dxmt_metal_headers.sh)" >&2; exit 1; }
done

sdk=${IOS_SDK:-$(ls -d "$HOME"/.swiftpm/swift-sdks/darwin.artifactbundle/Developer/Platforms/iPhoneOS.platform/Developer/SDKs/iPhoneOS*.sdk | sort | tail -1)}
target=arm64-apple-ios18.0
mkdir -p "$build"
build=$(cd "$build" && pwd -P)
dxmt=$(cd "$dxmt" && pwd -P)
llvm=$(cd "$llvm" && pwd -P)
headers=$(cd "$headers" && pwd -P)

version_value=$(git -c safe.directory="$dxmt" -C "$dxmt" rev-parse --short HEAD 2>/dev/null || echo unknown)
version_file="$build/version.h"
version_content="#pragma once
#define DXMT_VERSION \"$version_value\""
if [ ! -f "$version_file" ] || [ "$(cat "$version_file")" != "$version_content" ]; then
    printf '%s\n' "$version_content" > "$version_file"
    rm -f "$build/obj/dxmt/dxmt_info.o"
fi

common="-target $target -isysroot $sdk -O2 -g -DNDEBUG -fblocks -Wno-error -Wno-unused-parameter \
-Wno-missing-field-initializers -Wno-cast-function-type -Wno-unused-private-field \
-Wno-microsoft-exception-spec -Wno-extern-c-compat -Wno-unused-const-variable \
-Wno-missing-braces -Wimplicit-fallthrough -DNOMINMAX -D_WIN32_WINNT=0xa00 \
-DDXMT_PAGE_SIZE=4096 -DDXMT_IOS=1 -DDXMT_NATIVE=1 -DDXMT_TRACE=$trace \
-fmacro-prefix-map=$dxmt/="
inc="-I$dxmt/include -I$dxmt/libs -I$dxmt/include/native/windows -I$dxmt/include/native/directx \
-I$dxmt/src -I$dxmt/src/nativemetal -I$dxmt/src/winemetal -I$dxmt/src/airconv \
-I$dxmt/src/util -I$dxmt/src/dxmt -I$dxmt/src/dxgi -I$dxmt/src/d3d11 -I$dxmt/src/d3d10 \
-I$dxmt/src/winemetal/unix -I$dxmt/libs/DXBCParser -I$llvm/include -I$headers -I$build"

cat > "$build/build.ninja" <<EOF
ninja_required_version = 1.10
rule c
  command = clang $common $inc -std=c11 -MMD -MF \$out.d -c \$in -o \$out
  depfile = \$out.d
  deps = gcc
rule cxx
  command = clang++ $common $inc -std=c++20 -MMD -MF \$out.d -c \$in -o \$out
  depfile = \$out.d
  deps = gcc
rule objc
  command = clang $common $inc -x objective-c -std=c11 -MMD -MF \$out.d -c \$in -o \$out
  depfile = \$out.d
  deps = gcc
rule airconv
  command = clang++ $common $inc -I$llvm/include -std=c++20 -fno-exceptions -fno-rtti -MMD -MF \$out.d -c \$in -o \$out
  depfile = \$out.d
  deps = gcc
rule dxbc
  command = clang++ $common $inc -std=c++20 -fexceptions -MMD -MF \$out.d -c \$in -o \$out
  depfile = \$out.d
  deps = gcc
rule archive
  command = rm -f \$out && llvm-ar rcs \$out \$in
build version.h: phony
EOF

emit() { # rule source
    local rule=$1 source=$2 rel=${2#*src/}
    rel=${rel#*libs/}
    rel=${rel#./}
    local obj="obj/${rel//\//_}.o"
    printf 'build %s: %s %s\n' "$obj" "$rule" "$source" >> "$build/build.ninja"
    printf ' %s' "$obj"
}

objs=""
emit_group() { # rule prefix files...
    :
}

emit_list() { # rule prefix files...
    local rule=$1 prefix=$2; shift 2
    for f in "$@"; do
        local rel=${f#*/}
        rel=${rel//\//_}
        local obj="obj/${prefix}/${rel%.c}.o"
        obj=${obj%.cpp}
        printf 'build %s: %s %s\n' "$obj" "$rule" "$f" >> "$build/build.ninja"
        printf ' %s' "$obj"
    done
}

util_c=("$dxmt/src/util/sha1/sha1.c")
util_cpp=(
    "$dxmt/src/util/util_env.cpp" "$dxmt/src/util/util_string.cpp" "$dxmt/src/util/util_bloom.cpp"
    "$dxmt/src/util/util_md5.cpp" "$dxmt/src/util/thread.cpp"
    "$dxmt/src/util/com/com_guid.cpp" "$dxmt/src/util/com/com_private_data.cpp"
    "$dxmt/src/util/config/config.cpp" "$dxmt/src/util/log/log.cpp" "$dxmt/src/util/sha1/sha1_util.cpp"
    "$dxmt/src/util/wsi_monitor_headless.cpp" "$dxmt/src/util/wsi_window_headless.cpp"
    "$dxmt/src/util/wsi_platform_darwin.cpp"
)
dxbc_cpp=(
    "$dxmt/libs/DXBCParser/DXBCUtils.cpp" "$dxmt/libs/DXBCParser/BlobContainer.cpp"
    "$dxmt/libs/DXBCParser/ShaderBinary.cpp"
)
airconv_cpp=(
    "$dxmt/src/airconv/airconv_context.cpp" "$dxmt/src/airconv/air_type.cpp"
    "$dxmt/src/airconv/air_signature.cpp" "$dxmt/src/airconv/dxbc_binding_sm50.cpp"
    "$dxmt/src/airconv/dxbc_binding_rootsig.cpp" "$dxmt/src/airconv/dxbc_converter.cpp"
    "$dxmt/src/airconv/dxbc_converter_gs.cpp" "$dxmt/src/airconv/dxbc_converter_ts.cpp"
    "$dxmt/src/airconv/dxbc_converter_basicblock.cpp" "$dxmt/src/airconv/dxbc_converter_cfg.cpp"
    "$dxmt/src/airconv/dxbc_instructions.cpp" "$dxmt/src/airconv/dxbc_signature.cpp"
    "$dxmt/src/airconv/dxil_converter.cpp" "$dxmt/src/airconv/dxil_metadata.cpp"
    "$dxmt/src/airconv/dxil_metadata_reader.cpp" "$dxmt/src/airconv/metallib_writer.cpp"
    "$dxmt/src/airconv/nt/air_builder.cpp" "$dxmt/src/airconv/nt/air_vertex_puller.cpp"
    "$dxmt/src/airconv/nt/dxbc_converter_base.cpp" "$dxmt/src/airconv/nt/dxbc_io_helper.cpp"
    "$dxmt/src/airconv/nt/dxil_converter_base.cpp" "$dxmt/src/airconv/transforms/lower_16bit_texread.cpp"
    "$dxmt/src/airconv/transforms/simdgroup_implicit_membarrier.cpp"
)
winemetal_c=("$dxmt/src/winemetal/winemetal_thunks.c")
winemetal_objc=("$dxmt/src/winemetal/unix/winemetal_unix.c" "$dxmt/src/winemetal/unix/cache.c")
dxmt_cpp=(
    "$dxmt/src/dxmt/dxmt_format.cpp" "$dxmt/src/dxmt/dxmt_names.cpp"
    "$dxmt/src/dxmt/dxmt_command_queue.cpp" "$dxmt/src/dxmt/dxmt_command.cpp"
    "$dxmt/src/dxmt/dxmt_capture.cpp" "$dxmt/src/dxmt/dxmt_info.cpp" "$dxmt/src/dxmt/dxmt_device.cpp"
    "$dxmt/src/dxmt/dxmt_buffer.cpp" "$dxmt/src/dxmt/dxmt_texture.cpp" "$dxmt/src/dxmt/dxmt_context.cpp"
    "$dxmt/src/dxmt/dxmt_dynamic.cpp" "$dxmt/src/dxmt/dxmt_staging.cpp" "$dxmt/src/dxmt/dxmt_hud_state.cpp"
    "$dxmt/src/dxmt/dxmt_allocation.cpp" "$dxmt/src/dxmt/dxmt_presenter.cpp" "$dxmt/src/dxmt/dxmt_sampler.cpp"
    "$dxmt/src/dxmt/dxmt_resource_initializer.cpp" "$dxmt/src/dxmt/dxmt_shader_cache.cpp"
    "$dxmt/src/dxmt/dxmt_scaler.cpp" "$dxmt/src/dxmt/dxmt_subresource.cpp" "$dxmt/src/dxmt/dxmt_deptrack.cpp"
    "$dxmt/src/dxmt/dxmt_counter.cpp" "$dxmt/src/dxmt/dxmt_fence.cpp" "$dxmt/src/dxmt/dxmt_keyed_mutex.cpp"
)
 dxgi_cpp=(
     "$dxmt/src/dxgi/dxgi_adapter.cpp" "$dxmt/src/dxgi/dxgi_factory.cpp" "$dxmt/src/dxgi/dxgi_output.cpp"
     "$dxmt/src/dxgi/dxgi_options.cpp" "$dxmt/src/dxgi/dxgi.cpp"
 )
 d3d10core_cpp=("$dxmt/src/d3d10/d3d10core.cpp")
 d3d11_cpp=(
    "$dxmt/src/d3d11/d3d11_class_linkage.cpp" "$dxmt/src/d3d11/d3d11_device.cpp"
    "$dxmt/src/d3d11/d3d11_input_layout.cpp" "$dxmt/src/d3d11/d3d11_inspection.cpp"
    "$dxmt/src/d3d11/d3d11_query.cpp" "$dxmt/src/d3d11/d3d11_shader.cpp"
    "$dxmt/src/d3d11/d3d11_state_object.cpp" "$dxmt/src/d3d11/d3d11_swapchain.cpp"
    "$dxmt/src/d3d11/d3d11_texture.cpp" "$dxmt/src/d3d11/d3d11_buffer.cpp" "$dxmt/src/d3d11/d3d11.cpp"
    "$dxmt/src/d3d11/d3d11_resource_helper.cpp" "$dxmt/src/d3d11/d3d11_resource_view_helper.cpp"
    "$dxmt/src/d3d11/d3d11_texture_device.cpp" "$dxmt/src/d3d11/d3d11_texture_linear.cpp"
    "$dxmt/src/d3d11/d3d11_texture_dynamic.cpp" "$dxmt/src/d3d11/d3d11_resource_staging.cpp"
    "$dxmt/src/d3d11/d3d11_pipeline.cpp" "$dxmt/src/d3d11/d3d11_pipeline_gs.cpp"
    "$dxmt/src/d3d11/d3d11_pipeline_ts.cpp" "$dxmt/src/d3d11/d3d11_enumerable.cpp"
    "$dxmt/src/d3d11/d3d11_pipeline_cache.cpp" "$dxmt/src/d3d11/d3d11_context_imm.cpp"
    "$dxmt/src/d3d11/d3d11_context_def.cpp" "$dxmt/src/d3d11/d3d11_multithread.cpp"
    "$dxmt/src/d3d11/d3d11_fence.cpp" "$dxmt/src/d3d11/d3d11_surface.cpp"
    "$dxmt/src/d3d10/d3d10_buffer.cpp" "$dxmt/src/d3d10/d3d10_device.cpp"
    "$dxmt/src/d3d10/d3d10_state_object.cpp" "$dxmt/src/d3d10/d3d10_texture.cpp"
    "$dxmt/src/d3d10/d3d10_util.cpp" "$dxmt/src/d3d10/d3d10_view.cpp"
)

for f in "${util_c[@]}"; do
    obj="obj/util/$(basename "${f%.c}").o"
    printf 'build %s: c %s\n' "$obj" "$f" >> "$build/build.ninja"
    objs+=" $obj"
done
add_cpp() { # rule prefix array...
    local rule=$1 prefix=$2; shift 2
    for f in "$@"; do
        obj="obj/$prefix/$(basename "${f%.cpp}").o"
        printf 'build %s: %s %s\n' "$obj" "$rule" "$f" >> "$build/build.ninja"
        objs+=" $obj"
    done
}
add_cpp cxx util "${util_cpp[@]}"
add_cpp dxbc dxbc "${dxbc_cpp[@]}"
add_cpp airconv airconv "${airconv_cpp[@]}"
add_cpp cxx dxmt "${dxmt_cpp[@]}"
 add_cpp cxx dxgi "${dxgi_cpp[@]}"
 add_cpp cxx d3d11 "${d3d11_cpp[@]}"
 add_cpp cxx d3d10 "${d3d10core_cpp[@]}"
for f in "${winemetal_c[@]}"; do
    obj="obj/winemetal/$(basename "${f%.c}").o"
    printf 'build %s: c %s\n' "$obj" "$f" >> "$build/build.ninja"
    objs+=" $obj"
done
for f in "${winemetal_objc[@]}"; do
    obj="obj/winemetal/$(basename "${f%.c}").o"
    printf 'build %s: objc %s\n' "$obj" "$f" >> "$build/build.ninja"
    objs+=" $obj"
done

printf 'build libdxmt_ios.a: archive%s\n' "$objs" >> "$build/build.ninja"
printf 'default libdxmt_ios.a\n' >> "$build/build.ninja"

ninja -C "$build" -j "$jobs"

{
    echo "# LLVM 15 static archives for DXMT airconv, in upstream airconv/meson.build order"
    for lib in LLVMPasses LLVMTarget LLVMObjCARCOpts LLVMCoroutines LLVMipo LLVMInstrumentation LLVMVectorize \
        LLVMLinker LLVMIRReader LLVMAsmParser LLVMFrontendOpenMP LLVMScalarOpts LLVMInstCombine \
        LLVMAggressiveInstCombine LLVMTransformUtils LLVMBitWriter LLVMAnalysis LLVMProfileData \
        LLVMSymbolize LLVMDebugInfoPDB LLVMDebugInfoMSF LLVMDebugInfoDWARF LLVMObject LLVMTextAPI \
        LLVMMCParser LLVMMC LLVMDebugInfoCodeView LLVMBitReader LLVMCore LLVMRemarks LLVMBitstreamReader \
        LLVMBinaryFormat LLVMSupport LLVMDemangle; do
        echo "$llvm/lib/lib$lib.a"
    done
} > "$build/link.txt"
echo "DXMT iOS archive: $build/libdxmt_ios.a ($(stat -c%s "$build/libdxmt_ios.a") bytes)"
