# iOS arm64 cross-compilation from Linux using the Darwin Swift SDK installed by
# `xtool sdk install`: Swift toolchain clang, the iPhoneOS SDK, and ld64.lld.
#
#   cmake -G Ninja -S . -B build/ios -DCMAKE_TOOLCHAIN_FILE=cmake/ios.toolchain.cmake

set(CMAKE_SYSTEM_NAME iOS)
set(CMAKE_SYSTEM_PROCESSOR arm64)
set(CMAKE_OSX_ARCHITECTURES arm64)
set(CMAKE_OSX_DEPLOYMENT_TARGET "18.0" CACHE STRING "")

set(RYSE_XTOOL_SDK "$ENV{HOME}/.swiftpm/swift-sdks/darwin.artifactbundle" CACHE PATH
    "darwin.artifactbundle installed by xtool")
file(GLOB _ryse_iphoneos_sdks
    "${RYSE_XTOOL_SDK}/Developer/Platforms/iPhoneOS.platform/Developer/SDKs/iPhoneOS[0-9]*.sdk")
list(SORT _ryse_iphoneos_sdks)
list(POP_BACK _ryse_iphoneos_sdks RYSE_IPHONEOS_SDK)
if(NOT RYSE_IPHONEOS_SDK)
    message(FATAL_ERROR "No iPhoneOS*.sdk under ${RYSE_XTOOL_SDK}; run `xtool sdk install <Xcode.xip>`")
endif()
set(CMAKE_OSX_SYSROOT "${RYSE_IPHONEOS_SDK}" CACHE PATH "" FORCE)

set(RYSE_IOS_TRIPLE "arm64-apple-ios${CMAKE_OSX_DEPLOYMENT_TARGET}")
foreach(lang C CXX OBJC OBJCXX ASM)
    set(CMAKE_${lang}_COMPILER_TARGET "${RYSE_IOS_TRIPLE}")
endforeach()
find_program(RYSE_CLANG clang NO_CMAKE_FIND_ROOT_PATH REQUIRED)
find_program(RYSE_CLANGXX clang++ NO_CMAKE_FIND_ROOT_PATH REQUIRED)
find_program(RYSE_LLVM_AR llvm-ar NO_CMAKE_FIND_ROOT_PATH REQUIRED)
find_program(RYSE_LLVM_RANLIB llvm-ranlib NO_CMAKE_FIND_ROOT_PATH REQUIRED)
set(CMAKE_C_COMPILER "${RYSE_CLANG}")
set(CMAKE_CXX_COMPILER "${RYSE_CLANGXX}")
set(CMAKE_OBJC_COMPILER "${RYSE_CLANG}")
set(CMAKE_OBJCXX_COMPILER "${RYSE_CLANGXX}")
set(CMAKE_ASM_COMPILER "${RYSE_CLANG}")
set(CMAKE_AR "${RYSE_LLVM_AR}" CACHE FILEPATH "" FORCE)
set(CMAKE_RANLIB "${RYSE_LLVM_RANLIB}" CACHE FILEPATH "" FORCE)
set(CMAKE_INSTALL_NAME_TOOL /usr/bin/true CACHE FILEPATH "" FORCE)

if(EXISTS "${RYSE_XTOOL_SDK}/toolset/bin/orig/ld64.lld")
    set(RYSE_LD64 "${RYSE_XTOOL_SDK}/toolset/bin/orig/ld64.lld")
else()
    set(RYSE_LD64 "${RYSE_XTOOL_SDK}/toolset/bin/ld64.lld")
endif()
foreach(kind EXE SHARED MODULE)
    set(CMAKE_${kind}_LINKER_FLAGS_INIT "--ld-path=${RYSE_LD64} -mlinker-version=950")
endforeach()

set(CMAKE_FIND_ROOT_PATH "${CMAKE_OSX_SYSROOT}")
set(CMAKE_FIND_ROOT_PATH_MODE_PROGRAM NEVER)
set(CMAKE_FIND_ROOT_PATH_MODE_LIBRARY ONLY)
set(CMAKE_FIND_ROOT_PATH_MODE_INCLUDE ONLY)
set(CMAKE_FIND_ROOT_PATH_MODE_PACKAGE ONLY)
set(CMAKE_XCODE_ATTRIBUTE_CODE_SIGNING_ALLOWED NO)

# xtool's extracted Xcode toolchain carries the iOS compiler runtime.
file(GLOB _ryse_clang_rt_ios
    "${RYSE_XTOOL_SDK}/Developer/Toolchains/XcodeDefault.xctoolchain/usr/lib/clang/*/lib/darwin/libclang_rt.ios.a")
set(RYSE_CLANG_RT_IOS "")
if(_ryse_clang_rt_ios)
    list(GET _ryse_clang_rt_ios 0 RYSE_CLANG_RT_IOS)
endif()
set(RYSE_CLANG_RT_IOS "${RYSE_CLANG_RT_IOS}" CACHE FILEPATH "")
