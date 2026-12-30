# Ryse: Son of Rome on iOS — Design

Date: 2026-12-30

## Intent

Run the player's own Windows copy of **Ryse: Son of Rome** (Steam app `302510`) natively on an arm64 iPhone or iPad, built on a Linux x86-64 workstation, with no Wine/FEX/Rosetta at run time.

The game's x86-64 machine code is statically translated to C by Recomp-Framework, compiled to arm64, and linked with Recomp's Windows runtime plus a native iOS Direct3D 11 backend (DXMT on Metal). The player supplies the game files; no game code or data is committed or distributed.

## Why this shape

- State of Decay on iOS proves the Linux workflow: xtool's iPhoneOS SDK, clang, `ld64.lld`, an unsigned `.ipa`, and LiveContainer on a real device. That workflow does not need a Mac.
- Recomp-Framework already has an experimental win64 → iOS runtime (`host/ios/`, `PLATFORM=ios`) and a D3D11 → DXMT bridge (`win64/runtime/optional/d3d11_dxmt.c`, `dxmt/dxmt.mk`).
- Recomp's iOS DXMT path is unfinished because its DXMT build is macOS-only (`docs/ios.md`: "DXMT's libraries are built for macOS only").
- DXMT has a working iOS port in Madeira (`willfaust/dxmt` `ios-port`), but that fork is built for Madeira's Wine process (D3D9 native frontend + PE D3D11 DLLs + Madeira/GPL substrate), not as a native D3D11 frontend for a non-Wine app. We reuse its iOS techniques, not its build.
- Ryse is a 64-bit Direct3D 11 CryEngine 4 game; Recomp's win64 target is the matching pipeline.

## Approaches considered

| Approach | Result |
|---|---|
| **A. Recomp win64 recompilation + native DXMT iOS static backend (chosen)** | Native arm64, no interpreter/JIT at run time, matches Recomp's existing D3D11 bridge. Needs the iOS DXMT port and runtime API work. |
| B. Madeira (FEX + Wine + DXMT) running stock `Ryse.exe` on iOS | Already exists as an app and proves DXMT-on-iOS lighting, but it is x86-on-ARM emulation with Wine, not a recompiled port; controller/audio/performance and compatibility are Madeira's problems, not a Ryse port. Rejected as the deliverable; useful only as a DXMT reference. |
| C. Recomp + DXVK (D3D11→Vulkan) + KosmicKrisp iOS | KosmicKrisp iOS is proven by DOOM 2016, but Recomp has no D3D11→DXVK bridge (win32's DXVK path is D3D9), and a DXVK iOS static build + bridge is unproven. Rejected as primary; keep as fallback if DXMT hits a fatal iOS limitation. |

## Architecture

```
Ryse.exe (Steam, wrapped)
  -> SteamStub unwrap at build time (never committed)
  -> Recomp recomp64.py -> gen/code_*.c -> clang (arm64-apple-ios18.0)
  -> libgame.a + translated CryEngine/FMOD DLL modules
                     |
                     +--> Recomp win64 runtime (host/ios UIKit + CAMetalLayer window)
                     |      Win32/C++/Steam-offline/FMOD/XInput shims
                     |
                     +--> d3d11_dxmt bridge (Win64 vtable shims)
                              |
                              +--> libdxmt_ios.a (static: D3D11/DXGI/DX10 + DXMT + airconv + LLVM 15)
                                        |
                                        +--> Metal (CAMetalLayer from Recomp HostView)
  -> unsigned .app/.ipa packaged on Linux -> LiveContainer on device
```

Build boundaries:

- `framework/`: fork of Recomp-Framework at the pinned commit + general Linux iOS build changes + static DXMT loader/bridge support. No Ryse-specific logic.
- `dxmt/`: fork of `3Shain/dxmt` pinned at Recomp's commit `0060b56d03e841f345dd6c261342b43a8cf8ad4a`, plus Recomp's `0001` host-WSI patch and our iOS patches.
- Project root: Ryse settings (`src/game.c`), build scripts, packaging/deploy scripts, game-specific native replacements/patches, never game files or generated C.
- `game/` and `build/`: ignored; contain the player's install, unwrapped exe, translation output, binaries, IPA.

## Key constraints and facts

- **Host**: Linux x86-64, Docker. Reuse the existing `stateofdecayios-dev:latest` image and `sod-ios-home` volume (which holds xtool 1.26 and the iPhoneOS SDK); clang 21, `ld64.lld`, `llvm-ar`/`llvm-objdump` are present. There is no `xcrun`, `metal`, `sips`, `actool`, `codesign`, `libtool` or `meson` in that image; the workflow must not call them.
- **Device**: physical arm64 iPhone/iPad, iOS 18+, no Simulator on Linux. Use LiveContainer + unsigned IPA + on-device signing (as StateOfDecayiOS does) to avoid Apple ID/codesign. A device with 8 GB RAM is strongly preferred; Ryse's PC minimum is 4 GB/26 GB storage.
- **iOS DXMT shader headers**: DXMT embeds four Metal-compiled blobs (`air_msad.h`, `air_samplepos.h`, `air_tessellation.h`, `dxmt_command.h`). Compiling `.metal` → AIR/metallib needs Apple's Metal compiler, which is not available on Linux. **This is the one-time macOS touchpoint**: generate the four headers on a Mac or GitHub Actions macOS runner once, commit/cache them, then all normal builds are Linux-only. Upstream DXMT ships no pre-generated headers.
- **DXMT native frontend**: at upstream `0060b56`, `src/d3d11/*.cpp`, `src/dxgi/*.cpp`, `src/dxmt/dxmt_format.cpp` syntax-check for `arm64-apple-ios18.0` with `-DDXMT_NATIVE=1 -DDXMT_IOS=1`; `src/winemetal/unix/winemetal_unix.c` fails on `Cocoa/Cocoa.h` and is the main port target (UIKit/CAMetalLayer, ColorSync/NSScreen stubs, cache directory, Managed→Shared storage remap).
- **Recomp's DXMT bridge** currently `dlopen`s four `.dylib`s and `dlsym`s D3D11/DXGI entry points. On iOS we link one static archive and call the entry points directly; `dxmt_host_*` WSI hooks and `macdrv_view_*`/`get_win_data` must remain visible to DXMT's `dlsym(RTLD_DEFAULT, ...)`.
- **Licensing**: upstream DXMT is LGPL-2.1; Recomp-Framework is MIT. Madeira's `ios-port` fork adds GPL-3.0-or-later code and Madeira-only dependencies (`madeira_cfg.h`, `ios_wow_base`, `MadeiraCtl`). Do not base the port on that fork wholesale; reimplement the small iOS changes under upstream terms and ship DXMT/LLVM licences and source references.
- **Ryse binary**: Steam install has `Bin64/Ryse.exe` and `Bin64/fmodex64.dll`; all versions use Steam DRM (PCGamingWiki), likely a SteamStub v3.0 x64 wrapper. The translator cannot read wrapped code; unwrap to an ignored build-time image, pin both hashes, and fail closed on unknown builds. `RtGame.exe` supports a path such as `Bin64/Ryse.exe` (`rt_exe_win_dir`), and `RtGame.image` can load the unwrapped exe bundled in the app while `source_sha256` checks the player's wrapped exe.
- **Middleware/engine**: CryEngine 4, D3D11 only, Scaleform GFx, FMOD Ex, Lua scripting, XInput only. LuaJIT/V8-style runtime code generation is out of scope for static recompilation: detect it early and force an interpreter/non-JIT path if present. FMOD Ex and any game-code DLLs must be translated as modules or replaced by native shims.
- **iOS memory/address space**: Recomp's iOS runtime maps the guest image at `0x140000000` and translated DLLs at `0x160000000`–`0x164000000`; on iOS 27 the app has roughly below `0x180000000`. `com.apple.developer.kernel.extended-virtual-addressing` and `com.apple.developer.kernel.increased-memory-limit` exist but require a paid Apple developer team and cannot be assumed with LiveContainer/free signing. Try baseline first; reduce resolution/effects/heap if jetsam or range mapping failures occur.
- **Steam on iOS**: no Steam client; Recomp's Steam layer runs offline. Set `steam_offline_logged_off` and `offline_no_http`; do not require ownership checks at runtime.

## Non-goals

- A graphical installer or redistributable build; distribution of game files, generated C, or an unwrapped exe.
- Online multiplayer/Colosseum co-op, Steam Cloud, achievements.
- App Store/TestFlight submission or notarized IPA.
- Running on Linux/macOS/Windows; the target is iOS arm64 only.
- Supporting game updates other than the pinned release hash unless new hashes/patches are added.

## Validation gates

1. Linux-built minimal Recomp iOS app links, packages, installs through LiveContainer, starts on device, and writes a log.
2. DXMT static archive builds for iOS on Linux; D3D11 device creation + texture clear/readback and a CAMetalLayer swapchain test pass on device.
3. Ryse translates fully (`make gen` completes, module list covers every game DLL, no non-AVX unsupported instructions in reachable paths).
4. App reaches the Ryse main menu with DXMT rendering, then starts the campaign and presents frames.
5. Audio, gamepad/touch input, saves, and a 5-minute gameplay run are verified; log has no fatal/unimplemented-import stops.

## Open decisions to settle during execution

- Exact Steam build hashes and the SteamStub variant; choose the unwrapper accordingly (start from Wolfenstein-TNO-Recomp's x64 v3.0 Python unwrapper).
- Whether `Ryse.exe`'s game DLLs exceed Recomp's 64 MB translated-DLL range; if so, expand `DLL_SEGMENT_BASE`/`DLL_SEGMENT_SIZE` in `rt.c` and add a framework test.
- Whether D3DCompile is imported at runtime; if yes, decide between precompiled shader loading, translating the compiler module, or a native shim.
- Whether LuaJIT is present and can be forced interpreter-only by a guest-code patch/native replacement.
- Whether the device needs paid memory/virtual-address entitlements or runs within baseline LiveContainer limits at 720p/low settings.
