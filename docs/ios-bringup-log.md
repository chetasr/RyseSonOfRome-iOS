# Ryse: Son of Rome iOS bring-up log

Paths and commands in the historical entries below describe the pre-cleanup
layout; see `README.md` for the current layout. Measurements are unchanged.

Device: iPhone18,1 (Apple A19 Pro, 6 cores, iOS 27.2.1, 2560x1440 at 120 Hz
panel reported as 2622x1206). Host: Linux x86_64 devcontainer `ryse-ios-dev`,
clang 21 / xtool 1.26 / iPhoneOS 18.5 SDK, unsigned IPA installed through
LiveContainer. Guest bundle `local.ryse.recomp`.

## One-time inputs

- DXMT at upstream commit `0060b56d03e841f345dd6c261342b43a8cf8ad4a`, patched
  for static iOS use (`scripts/build_dxmt_ios.sh`, `dxmt/build-ios.sh`).
- Metal shader headers generated once on a macOS GitHub runner, stored in
  `dxmt-generated-ios/` with `SHA256SUMS`.
- LLVM 15.0.7 iOS static libraries built with `scripts/build_llvm_ios.sh`
  (`third_party/llvm-ios-install`, 73 arm64 iOS archives).
- Ryse: Son of Rome translated from the unwrapped `Bin64/Ryse.exe`: 93,559
  functions.

## Milestones

- **Toolchain and smoke app**: `scripts/check_toolchain.sh` passes; a Recomp
  iOS app compiles, links and packages as an unsigned IPA on Linux.
- **DXMT on device**: D3D11 device creation on Metal (feature level 11_0),
  swapchain presentation verified; `[d3d11] Direct3D 11 on DXMT, statically
  linked`.
- **Ryse CRT and Win32 bring-up**: SteamStub unwrapped with pinned hashes;
  wide-directory find fixed so CryPak opens its 19 paks including
  `GameData.pak`; MSVC CRT `_itoa`/`_ltoa`/`_ultoa`/`_ui64toa` argument order
  fixed; `D3DReflect` accepts d3dcompiler 42/43/47 IIDs; DXGI/D3D11 load as
  pseudo-modules resolved to the static DXMT bridge.
- **Renderer boot**: `GetSystemMetrics(SM_CXFULLSCREEN/SM_CYFULLSCREEN)` now
  returns the display size instead of 0, fixing CryEngine's zero-size backbuffer
  and depth target; swapchain 1748x804 and depth texture created.
- **Main menu**: Scaleform GFx main menu rendered and accepts navigation
  (~777 frames presented in the first menu log; full menu log 18k lines).
- **Touch controls**: TouchController.framework is not in the 18.5 SDK, so
  `framework/host/ios/touch_controls.m` loads it at runtime by class name; device
  log confirms `[gamepad] Touch Controller connected as player 1`. On-screen
  sticks/buttons/triggers appear and the user entered the campaign.
- **DXMT present semaphores**: `dxmt/src/util/util_win32_compat.h` stubs
  `CreateSemaphore`/`ReleaseSemaphore`/`CloseHandle` (DXMT only releases, never
  waits), removing thousands of `ReleaseSemaphore not implemented` lines.

## Campaign status

The first campaign attempts ended silently and were **iOS jetsam kills**: the iOS
syslog shows `RBSProcessExitStatus domain:jetsam(1) code:per-process-limit(7)`
and `ReportSystemMemory: Process LiveContainer killed by jetsam reason
per-process-limit`, right after UIKit's `Received memory warning`. On the
diagnostic run the process ran at 120 fps with footprint rising 1.24 GB -> 2.5 GB
and then sitting near 2.41 GB before a final allocation spike crossed the
per-process limit (~2.4 GB on this unsigned LiveContainer install). The
`[rt] signal` handler never runs for SIGKILL, which is why earlier logs simply
stopped; `os_proc_available_memory()` reported ~3.7 GB "left" because that API
reports system headroom, not the app's jetsam limit.

The old run's log showed 5,929 `CreateTexture2D` calls, about 2.79 GB cumulative
allocation (including 8192x8192 and several 4096x4096 textures) at 1748x804
default resolution and 2622x1206 full-screen. `overlays/Ryse/user.cfg` lowers
texture quality, but renderer cvars set in `user.cfg` are dropped because they
are not registered yet when that file is read. The build therefore passes
`+sys_spec 1 +r_Fullscreen 0 +r_FullscreenWindow 0 +r_FullscreenNativeRes 1
+r_Width 1280 +r_Height 720 +r_TexturesStreamPoolSize 192
+r_TexturesStreamingSkipMips 2 +e_ShadowsMaxTexRes 512
+r_ShadowsCacheResolutions 3162,2107,1405,936,312` on the game's command line
(`src/game.c`). Verification of resolution and footprint with that build is
pending.

Without the paid `com.apple.developer.kernel.increased-memory-limit`
entitlement the usable budget is ~2.4 GB per process; the 12 GB device does not
raise it for an unsigned LiveContainer app. If lower settings still cross the
limit, the remaining lever is a signed build with that entitlement, or cutting
the game's heap/streaming budget further.

## 2026-12-30 18:44 — virtual desktop lowers memory; second cliff at palace load

`RT_DESKTOP=1311x603` (the runtime's existing virtual-desktop mode, in
`Documents/userdata/env.txt`) reports a half-native desktop while iOS scales
the 1311x603 frame to the real 2622x1206 panel (scale 1.5). Menu footprint fell
from 1236 MB to 1028 MB, and `Loading level palace` stayed at 2114-2125 MB at
120 fps. The `autoexec.cfg` and `+args` routes cannot change resolution in
Ryse: its console does not register `r_Fullscreen`, `r_Width`, `r_Height`,
`r_TexturesStreamPoolSize` or the shadow cvars at the time those commands run
(`Unknown command`); only `sys_spec_textureresolution` and
`r_FullscreenWindow` were recognized.

At 18:44:23, after ~2 minutes at the end of the palace load (Game.log stopped
at `CFlashUI::StopRenderThread`; host log showed FMOD threads starting),
footprint jumped from 2125 MB to 4018 MB in one 5 s sample and iOS killed
LiveContainer with `jetsam reason per-process-limit` again. The new diagnostic
IPA (104035516 bytes) logs every guest allocation >=64 MB with its caller and
large D3D11 texture/buffer totals to name the allocator. It also implements
Ryse's legacy ISteamRemoteStorage v008 layout (the runtime previously exposed
only the v012 layout, so `GetFileCount`/`GetQuota`/`FileExists`/`FileWrite`
all returned 0) backed by local files under
`~/Library/Application Support/<data_name>/steam_remote/302510`, reports
`BLoggedOn` true offline and exports `SteamAPI_IsSteamRunning`, so CheckPoint
can create a profile and save.

## 2026-12-30 19:38 — the jump is DXMT/Metal buffer churn

The 64 MB guest-allocation tracer showed the jump to 4915 MB was **not** the
guest heap: guest `VirtualAlloc` regions were only 715 MB virtual / 259 MB
resident, host malloc in use was 887 MB, and `malloc_zone_pressure_relief`
freed 0 MB. At `CFlashUI::StopRenderThread` + FMOD thread startup, footprint
went 2125 -> 4915 MB in under 2 s (`internal` 2409, `compressed` 1679,
`resident` 2569). The same window logged `[metal] buffer 4 MB (total ...)`
rising 1988 -> 5958 MB: thousands of 4 MB `MTLBuffer`s created during the
level-load tail. DXMT calls `MTLDevice_newBuffer` directly from C++ (`[mem]
buffer` guest CreateBuffer count is zero for these), so this is a native DXMT
allocation path.

Ring-allocator logs ruled out the 4 MB argument-buffer heap: only 4 new
4 MB `argbuf` blocks were created (and 7 new 32 MB upload blocks). Two native
issues were identified:

- `MTLD3D11CommandList`'s 2 MB staging ring allocated with `(seq_id=1,
  coherent_id=0)` and `Reset()` called `free_blocks(~0uLL)`. Every recycled
  deferred command list therefore destroyed its 2 MB staging block and
  allocated a new 2 MB `MTLBuffer` on next use (~770 allocations during this
  load). Fixed by adding `RingBumpState::reset_blocks()` (retains fixed-size
  blocks, drops oversized ones, resets cursor/sequence), calling it from
  `Reset()` instead of freeing, and allocating command-list rings with
  `(0, 1)` so retained blocks are reusable.
- The remaining 4 GB is a direct `BufferAllocation`/dynamic-buffer path.
  `BufferAllocation` now logs length/flags/liveMB and `DynamicBuffer::allocate`
  logs misses and FIFO/coherent state; immediate/deferred Map sites log
  discards, `Texture::allocate` logs linear-texture buffers, and the command
  list pool logs new/reuse counts. Clean DXMT + app build produced IPA
  104044886; push is pending until the iPhone is reconnected.

## 2026-12-30 19:50 — why Madeira gets ~6 GB: LiveProcess, not the main process

Madeira's `EntitlementChecker.swift` records that a copy running inside
another app (LiveContainer, `/Documents/Applications/...`) gets ~6 GB on a
12 GB iPhone on iOS 27, while a standalone copy with Memory+ gets ~8 GB.
Its `MemoryHostProtocol.h` explains why: iOS 27's jetsam table gives the
`com.apple.ar.viewer` extension point a much larger allowance, and
LiveContainer runs guest apps there in `LiveProcess.appex` when launched in
**multitask mode** (`LCAppModel.runApp(multitask: true)` ->
`AppSceneViewController` / `LiveProcess`). Classic full-screen launches call
`LCSharedUtils.launchToGuestApp(withClassicMode:)` and run the guest in the
main `LiveContainer` process, which is the process our syslog shows killed
by `jetsam per-process-limit` (~2.4 GB here).

Madeira also carries two extra memory tools we do not have: the
`com.apple.developer.kernel.increased-memory-limit` entitlement (Memory+,
~8 GB standalone when the provisioning profile grants it) and
`MadeiraMemoryHost.appex` / `DonorPool` (512 MB memory entries created in an
extended-owner extension that exits, so the pages are billed to no process's
footprint; optionally backed by a swap file).

Next test: launch Ryse in LiveContainer **multitask mode** so it runs in
`LiveProcess.appex` and gets the larger extension allowance; the IPA now logs
`[ios] proc bundle=... lp_home=... lc_home=... home=... incmem=... extva=...`
at startup to confirm which process/entitlements it has.

## 2026-12-30 20:05 — staging cap fixes the 4 MB flood; tracing behind flags

The 4 MB flood was `StagingResource::tryMap` returning `Renamable` on every
`Map(DISCARD)` of one 4 MB staging buffer (the menu/loading UI) while the
command chunk stayed unresolved, appending a fresh allocation to
`buffer_pool` each time: 768 x 4 MB = 3076 MB live. `tryMap` now allows at
most 4 pool entries (16 MB); after that the Map falls through to the existing
wait path (`StagingMapResult(gpu_occupied_until_finished_seq_id - coherent_seq_id)`)
and reuses the pool. Device result: footprint 1662 MB -> 2638 MB -> 2835 MB
and flat, no memory warnings, 36 -> 77 -> 101-128 fps through palace load.
User confirmed: audio works, touch controls work, several minutes of gameplay,
and classic (non-multitask) launch also works. `lp_home=-` in the classic run
confirmed it ran in the main LiveContainer process (~3.5 GB footprint stable
there too); multitask LiveProcess matches and gives the ~6 GB allowance.

Diagnostic logging is now compiled out by default behind flags instead of
being deleted:

- `DXMT_TRACE` (default 0 in `scripts/build_dxmt_ios.sh`, `dxmt/build-ios.sh`,
  `framework/dxmt/dxmt.mk`): DXMT buffer/dynamic/staging/ring/cmdlist log
  lines and `[metal]` buffer/heap/texture totals. Re-enable with
  `make dxmt PLATFORM=ios BUILD=build-ios DXMT_TRACE=1` (clean dxmt objects).
- `RT_TRACE` (default 0 in `framework/win64/win64.mk`, `-DRT_TRACE=$(RT_TRACE)`):
  D3D11 per-call/GetDesc/CreateTexture2D/CreateSwapChain traces, the guest
  allocator accounting (`rt_mem_alloc_note`, large-alloc logs), `[ios] proc`
  entitlement/process log, ReadFile/pak traces, thread dumps, and
  `rt_vm_report`. Re-enable with `make app PLATFORM=ios BUILD=build-ios
  RT_TRACE=1`.
- `RT_FPS=1` frame-rate and footprint reporting remains a runtime option for
  measurement (no detailed trace strings in the default binary; verified with
  `strings`).

`scripts/livecontainer_push.py` overlay copying fixed to overwrite same-size
files (it previously skipped `autoexec.cfg` when the byte count matched, so a
changed cvar value never reached the device). Next test: clean binary at
`RT_DESKTOP=1748x804` (~1.8x pixels over 1311x603) and
`sys_spec_textureresolution 2`.

## 2026-12-30 20:27 — MetalFX spatial upscaling; stutter and layer fixes

DXMT's swapchain has a MetalFX Spatial path (`DXMT_METALFX_SPATIAL_SWAPCHAIN=1`,
`d3d11.metalSpatialUpscaleFactor` default 2). With `RT_DESKTOP=1311x603` the
game renders half-panel and MetalFX upscales the swapchain to 2622x1206.
Device log: 120.0 fps avg 8.33 ms, worst 17-18 ms in menus/early gameplay;
footprint ~3.1 GB. This is both sharper than CoreAnimation's 2x stretch and
cheaper than rendering 1748x804 natively (the latter was 60-80 fps and ~3.9 GB
with `sys_spec_textureresolution 2`).

Two iOS integration bugs found while enabling it:

- `RT_MEMWATCH` was split from `RT_FPS`: `malloc_zone_statistics` every 5 s
  could stall allocations. `RT_FPS=1` now logs only frame rate/worst frame.
  `RT_WATCHDOG=10` (thread-stack dumps every 10 s) was also removed from the
  deployment env after causing hitches.
- The iOS host's `fitIntoRoot` (host/ios/window.m) reset the CAMetalLayer to
  the runtime window pixels after DXMT had sized the MetalFX drawable, so the
  2622x1206 viewport clipped to the top-left corner. `fitIntoRoot` now keeps
  a drawable whose size differs from the runtime window pixels and sets
  `contentsScale = drawable.width / view.bounds.width`; `_MetalLayer_setProps`
  likewise derives the scale from the drawable and layer bounds on iOS.
- A rare launch fails before boot with `guest image range 0x137000000 is not
  free` (dyld ASLR placed images at that range). The failure log now lists the
  overlapping dyld image names; relaunching gets a fresh layout.

## 2026-12-30 20:35 — save reload works; MetalFX off, 60 fps pacing test

User confirmed save reload works across relaunch (local Steam RemoteStorage
v008 profile survives). MetalFX spatial 2x still looked soft and gameplay
ran 55-109 fps with 24-180 ms worst frames; disabled. Current smoothness test:
`RT_DESKTOP=1536x707` (1.37x pixels over 1311x603, CoreAnimation 1.71x scale
to 2622x1206) plus `DXMT_CONFIG="d3d11.preferredMaxFrameRate = 60"` so
`presentDrawableAfterMinimumDuration(16.67 ms)` paces the 120 Hz panel at a
steady 60 fps, with `RT_FPS=1` only. If drops remain, fall back to 1311x603 at
the same 60 fps cap to separate resolution cost from CPU/GPU spikes.

## 2026-12-30 20:45 — pipeline binary archive and async fps logging

Gameplay still hitched during the first 10-15 s of a level. The existing
DXMT shader SQLite cache only stores compiled shader libraries, not Metal
pipeline states: every launch recompiled the render/compute/mesh pipeline
states the game creates on first use (pipeline tasks run off-thread but each
draw waits for its PSO). Added `PipelineArchive` in DXMT:

- `MTLBinaryArchive` at `$HOME/Library/Caches/dxmt/pipeline_archive.metallib`
  (override `DXMT_BINARY_ARCHIVE_PATH`, disable with `DXMT_BINARY_ARCHIVE=0`).
- Render, compute, geometry and tessellation pipelines look up the archive
  with `MTLPipelineOptionFailOnBinaryArchiveMiss`; a miss compiles normally and
  records the pipeline with `binary_archive_for_serialization`.
- Mesh pipeline archive support in `winemetal_unix.c` now also covers iOS 18+
  (was gated to macOS 15 only, so geometry/tessellation pipelines never used
  archives on iOS).
- A background thread serializes to a temp file and renames after 5 s without
  new pipelines; shared/exclusive lock keeps serialization from racing PSO
  creation.

Also moved `RT_FPS=1` output off the render thread: `log_frame()` formats the
line and hands it to a writer pthread, so the unbuffered `rt_log` file write no
longer stalls a frame every 5 s. Logs show `worst` ~185-216 ms in every 5 s
window from the old synchronous logger.

Device env for the test: `RT_DESKTOP=1536x707`, `DXMT_CONFIG=d3d11.preferredMaxFrameRate = 60`,
`RT_FPS=1`, `RT_LOGTIME=1`. First launch fills the archive; second launch is
the warm run. Archive file not yet present (device not relaunched yet).

## 2026-12-30 21:30 — archive save moved off gameplay; fragment-less pipelines skipped

Warm-run log (`device-warm1.log`) showed the archive was created (640 KB) and loaded, but:

- 5 s idle auto-serialization still ran during play and stalled a frame: warning at 55.7 s, then the 60.7 s window had 1130 ms worst frame.
- `MTLBinaryArchive` serialization failed: `cannot pack ... expecting 'fragment' stage in pipeline no. '206'` — depth-only mesh/render pipelines have no fragment function, which the Metal archiver rejects, so the archive never saved the later pipelines.

Fixes:
- `PipelineArchive::flush()` is no longer on a 5 s timer. It runs only when the host enters background/terminates (`dxmt_pipeline_archive_flush()` weak hook in `host/ios/app.m`), so serialization cannot stall gameplay.
- Render and mesh pipeline creation skips archive lookup/serialization when `fragment_function` is null, so the archive stays packable.
- `flush()` logs `Pipeline archive <path>: N hit, M miss, K skipped` once per background transition.
- Old partial archive deleted on device; test build pushed with `RT_DESKTOP=1536x707`, 60 fps cap, `RT_FPS=1`, `RT_LOGTIME=1`.

Warm run still had a ~56-85 ms worst frame in every 5 s window: after moving
RT_FPS to a writer thread the 5 s hitch shrank from ~200 ms to ~70 ms, so the
unbuffered file write itself is the cost. RT_FPS lines are now buffered in
memory on iOS and flushed by `rt_fps_flush()` on background/termination next
to the pipeline archive flush; nothing writes the log during gameplay.

## 2026-12-30 21:40 — clean cold+warm archive measurement

Cold run (archive deleted, current binary 104033226): archive saved 12.32 MB;
`37 hit, 336 miss`; tutorial 58-107 fps with 184-241 ms PSO compile spikes in
the first windows.

Warm run: `366 hit, 12 miss` — archive covers the tutorial pipelines. The
large compile spikes are gone (worst 42-113 ms) but tutorial gameplay is
47-76 fps with a 50-100 ms hitch in every 5 s window. Serialization of the 12
new pipelines failed (`missing 'vertex' stage in pipeline no. '337'`), so the
archive on disk stayed at the cold-run snapshot. Resolution is now being
tested at 1311x603 with the same binary/archive.

## 2026-12-30 21:43 — 1311x603 result; real 60 fps pacing and archive sealing

At 1311x603 the tutorial ran 64-95 fps (mostly 75-90) with a 27-67 ms
worst frame in almost every 5 s window. The configured
`d3d11.preferredMaxFrameRate = 60` never actually capped: menu stayed at
119.6 fps and gameplay at 85 fps, so `presentDrawableAfterMinimumDuration`
is not honored on this layer. Add explicit frame pacing in
`d3d11_swapchain.cpp` Present1 (`clock_gettime` + `nanosleep` until the next
1/rate deadline) and use plain `presentDrawable` when preferredMaxFrameRate
is set.

Also: seal the binary archive on serialization failure (stop retrying a
poisoned archive; the last saved file remains usable), and buffer worst-frame
phase (`at X s`) so periodic hitches can be located. New IPA 104035948 pushed
at 1311x603, existing archive retained.

Docs updated to the 1311x603 + explicit 60 fps pacer settings and sealed
archive behaviour. Device binary verified to contain `worst ... at ... s` and
archive-sealing strings. Remaining: one device run on the installed build
(ROOT CAUSE of residual 30-100 ms hitches to be confirmed from `worst_at`).

## 2026-12-30 22:05 — paced run: mesh archive poison, TEST presents, remaining data

Paced run (`device-paced3.log`, 1311x603):
- The archive loaded (`381 hit, 46 miss`) but serialization failed again with
  `missing 'vertex' stage in pipeline no. '336'`, this time from a geometry or
  tessellation **mesh** pipeline (MTLMeshRenderPipelineDescriptor has no vertex
  stage, and Apple's binary archive rejects it at serialize time). That
  poisoned the archive for every later pipeline. Geometry and tessellation
  pipelines no longer use the archive; render/compute pipelines keep it.
- The fps counter also counted `Present(flags = DXGI_PRESENT_TEST)` occlusion
  polls as frames, which inflated readings above the 60 fps cap. TEST calls are
  excluded now; swapchain creation logs `preferredMaxFrameRate` and display
  refresh so the effective cap is visible in the log.
- 46 misses in that run: pipelines first used in the tutorial and the next
  stage. Once serialization stops failing, each background flush saves all new
  render/compute pipelines, so the warm tutorial/next-stage PSO compiles should
  go away. Mesh PSOs (geometry/tessellation) still compile per launch.

## 2026-12-30 22:20 — app icon and pipeline archive rebuild

App icon from SteamGridDB icon 27110 (`scripts/make_app_icons.py`): dark gray
background (20,20,20) with the red eagle scaled into a 60% box (20% margin on
every side, centered), generated as AppIcon*.png sizes; LiveContainer's cached
LCAppIconLight.png is refreshed from AppIcon60x60@3x.png on push.

Pipeline archive: applied the Metal iOS 27 workaround (MTLBinaryArchive loaded
from disk fails to serialize after appends, "missing vertex stage in pipeline
no. N"). winemetal_unix.c now records every render/compute descriptor created
through the archive and, when serializing fails, writes a fresh archive
containing all of them. Verified true 1311x603 frame rate from the paced run:
30-50 fps (mostly 35-45) with 40-65 ms worst frames; one 2nd-stage scene dropped
to 15.6 fps. The earlier 65-95 fps reading was Present(TEST) poll inflation.

## 2026-12-30 22:35 — LiveContainer accent color + archive save on background

Why LiveContainer showed white-on-white for this port (and State of Decay):
LCAppInfo.plist had cachedColor from the first install, when the bundle had no
icon yet (blank white placeholder). LiveContainer's dynamic banner color uses
cachedColor when present and else averages appInfo.icon() to 1x1 hue. Pushing
now clears cachedColor/cachedColorDark whenever the IPA carries AppIcon*, and
refreshes LCAppIconLight/Dark from AppIcon60x60@3x.png.

The archive flush after the 22:28 run never completed: the log ends at
DidEnterBackground with fps lines flushed but no Pipeline archive line, and
pipeline_archive.metallib mtime stayed 16:07 UTC. Changes: recorded descriptors
are copied with binaryArchives=nil, arrays are copied under the lock, rebuild
progress logs, and app.m wraps background flush in
beginBackgroundTaskWithName:@"SaveCaches" so iOS does not suspend mid-save.
Build IPA 104124737 is ready; device was disconnected during push.

## 2026-12-30 23:20 — non-framerate optimizations

Default runtime build no longer emits verbose `[files]` logs (RT_TRACE=1
restores them); a single boot logged 2,120 file lines including 1,658
missing-file probes. On-screen touch controls pause their display link while
hidden and render at 60 Hz instead of 120 Hz. AVAudioSession requests 48 kHz
and a 5 ms I/O buffer. Build IPA 104123650 prepared but not installed (phone
disconnected).
