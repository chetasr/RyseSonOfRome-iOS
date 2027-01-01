# Runtime settings and architecture

> [!IMPORTANT]
> The tested defaults are `RT_DESKTOP=1311x603` and
> `DXMT_CONFIG="d3d11.preferredMaxFrameRate = 60"`. Higher resolutions such as
> `1536x707` render sharper but lower the frame rate.

> [!WARNING]
> Performance is not locked to 60 fps. Normal gameplay runs around 35-45 fps at
> 1311x603, and heavy scenes can drop to 20-30 fps. The first visit to a new
> area may also hitch while Metal pipelines compile.

## Settings and environment

Settings are passed with `--env-kv` and stored in `Documents/userdata/env.txt`:

| Setting | Meaning |
|---|---|
| `RT_DESKTOP=1311x603` | Emulated desktop and render resolution (half the phone panel). `1536x707` is sharper but slower; the host scales the window to the screen. |
| `DXMT_CONFIG=d3d11.preferredMaxFrameRate = 60` | 60 fps present pacing. The Metal minimum-duration path did not limit the layer on iOS, so DXMT uses an explicit sleep deadline. |
| `RT_FPS=1` | Log fps, average and worst frame every 5 seconds (buffered until the app backgrounds). |
| `RT_LOGTIME=1` | Prefix runtime log lines with seconds since launch. |
| `RT_MEMWATCH=1` | Log process footprint and remaining memory every 5 seconds. |
| `DXMT_PROFILE=1` | Log 5-second CPU/GPU, pass, clear, blit and merge-rejection profile windows; buffered until background. |
| `RT_EXTRA_ARGS=...` | Whitespace-separated extra game cvars appended after the built-in arguments; useful for temporary A/B tests. |
| `RT_WATCHDOG=N` | Debug only: dump guest thread state every N seconds; causes hitches. |
| `DXMT_BINARY_ARCHIVE=0` | Disable the persistent Metal pipeline archive. |
| `DXMT_BINARY_ARCHIVE_PATH=...` | Use a different archive path. |
| `DXMT_METALFX_SPATIAL_SWAPCHAIN=1` | Experimental MetalFX spatial upscale; soft image and lower fps in Ryse, off by default. |

## Runtime notes

- **Resolution:** `1311x603` is half the 2622x1206 panel (1.5x host scale);
  `1536x707` is 1.37x its pixels.
- **Performance:** at `1311x603` with a warm archive and no MetalFX, tutorial
  gameplay runs at 35-45 fps with 40-65 ms worst frames; a heavy 2nd-stage scene
  drops to 20-30 fps. Earlier 65-100 fps logs counted `Present(TEST)` occlusion
  polls as frames.
- **Frame pacing:** `preferredMaxFrameRate = 60` uses an explicit `nanosleep`
  deadline in `MTLD3DSwapChain::Present1` and plain `presentDrawable`.
- **FPS logging:** `RT_FPS=1` lines are buffered in memory and written when the
  app backgrounds; direct file writes caused 60-200 ms hitches every 5 seconds.
  `RT_MEMWATCH=1` is separate so fps logging does not sample malloc statistics.
- **Pipeline archive:** stored at
  `Library/Caches/dxmt/pipeline_archive.metallib` inside the app container. It
  caches render/compute pipeline states (not depth-only or mesh pipelines,
  which Metal's archiver rejects). It is filled on background and reused on
  later launches. If an archive fails to serialize, DXMT rebuilds it from all
  descriptors recorded during the run. Set `DXMT_BINARY_ARCHIVE=0` to disable
  or `DXMT_BINARY_ARCHIVE_PATH` to move it; it is GPU/OS-specific.
- **Diagnostics:** off by default. Build with `make dxmt ... DXMT_TRACE=1` for
  DXMT logs, or `make app ... RT_TRACE=1` for D3D11 call/texture/GetDesc traces,
  allocation accounting (`RT_MEMALLOC=1`) and the `[ios] proc` entitlement log.
  Rebuild cleanly after changing `DXMT_TRACE`.

## Controls

- **Touch:** Touch input uses TouchController on iOS 26 and later, or
  GCVirtualController on earlier versions.
- **Controller:** Any `GCController.extendedGamepad` device (MFi, Xbox,
  PlayStation or telescopic) maps to XInput player slots 0-3 and hides the
  touch overlay while connected.
- **Mouse and keyboard:** Mouse and hardware keyboard input work as on macOS
  within the limits in `third_party/framework/docs/ios.md`. There is no
  on-screen keyboard.

## Saves

Offline `ISteamRemoteStorage` v008 files live under the app container's
`Library/Application Support/ryse-recomp/steam_remote/302510`. Steam is offline
(`BLoggedOn` is shimmed); cloud saves and multiplayer are unavailable. Local
saves survive relaunches and IPA updates.

## Logs

```sh
./scripts/device_logs.sh --livecontainer-bundle <YOUR_LIVECONTAINER_BUNDLE_ID> \
  --out build/Ryse-recomp.log
```

The on-device log is `Library/Logs/Ryse-recomp.log` inside the guest data
container.

## Limitations

- The unsigned IPA is for LiveContainer or self-signing; it is not on the App
  Store.
- Performance is capped at 60 fps only when frames finish within 16.7 ms.
  Normal gameplay is 35-45 fps at 1311x603; heavy scenes drop to 20-30 fps.
- Memory footprint is about 3.3 GB. An 8 GB device is recommended;
  LiveContainer's multitask mode gives a larger jetsam allowance.
- The guest loads at fixed base `0x137000000`. An iOS ASLR collision can fail
  the launch with `guest image range 0x137000000 is not free`; relaunching gets
  a new layout and the log lists overlapping images.
- Online/multiplayer, Steam Cloud, achievements and Steam sign-in are not
  supported. Only the pinned Steam executable is supported
  ([setup.md](setup.md#4-prepare-the-game-files)).
- Game files are never committed; generated code, the unwrapped executable,
  IPAs, logs and caches live under ignored `build/` and `local/`.

## How it works

- **Recompilation:** [Recomp-Framework](https://github.com/NightSightProductions/Recomp-Framework)
  translates `Ryse.exe` and its DLL modules (`CryD3DCompilerStub`,
  `d3dcompiler_46`, `fmod_event64`, `fmodex64`, `nvDXTLibrary`) to C for
  `arm64-apple-ios18.0`.
- **Runtime:** Recomp's Windows runtime provides guest memory, threads, file
  system, Win32/COM shims, XInput mapping, audio, input and a UIKit/CAMetalLayer
  host with touch controls.
- **Rendering:** D3D11 calls cross Recomp's `d3d11_dxmt` bridge into a static
  DXMT archive (D3D11/DXGI/D3D10, airconv and LLVM 15.0.7) and present through
  Metal. DXMT adds UIKit/ColorSync shims, shared storage mode, staging/ring
  allocator fixes, MetalFX support and a persistent pipeline archive.
- **Pins:** Recomp-Framework `71aa9fae79a0b9bcdca6d847e604cc7819c933ec`, DXMT
  `0060b56d03e841f345dd6c261342b43a8cf8ad4a`, LLVM `llvmorg-15.0.7`
  (`8dfdcc7b7bf66834a761bd8de445840ef68e4d1a`), plus xtool's iPhoneOS SDK.

## Repository layout

| Path | Contents |
| --- | --- |
| `config/` | The translated module list and iOS toolchain file. |
| `resources/` | Committed DXMT Metal headers and the `overlays/Ryse/` config files. |
| `src/` | Ryse-specific runtime and game settings. |
| `scripts/` | Build, translation, packaging, icon and device tools. |
| `tools/` | PE analysis, SteamStub unwrapping and Mach-O patching tools. |
| `patches/` | The framework and DXMT patches applied to pinned upstreams. |
| `docs/` | Setup, runtime, troubleshooting and bring-up documents. |
| `third_party/`, `local/`, `build/` | Ignored directories for dependencies, local game files and generated output. |

## Upstream licences

- Recomp-Framework — MIT (`third_party/framework/LICENSE`).
- DXMT — LGPL-2.1 (`third_party/dxmt/LICENSE`); linked statically into the app.
- LLVM 15.0.7 — Apache-2.0 with LLVM exceptions.
- Ryse: Son of Rome and its assets belong to their respective owners.
