<div align="center">

# Ryse: Son of Rome on iOS

### Native arm64 iOS port built by static recompilation

A static recompilation of Ryse: Son of Rome built from your own Windows copy.
CryEngine and the game code run natively; Direct3D 11 calls cross
Recomp-Framework and DXMT to render on Metal, with no Wine, x86 emulation or
JIT at run time.

[Status](#status) · [Features](#features) · [Requirements](#requirements) · [Build and install](#build-and-install) · [Documentation](#documentation) · [Credits](#credits)

</div>

---

> [!IMPORTANT]
> **No game files, translated code or prebuilt IPA are included.** You must own
> a Steam copy of Ryse: Son of Rome (app 302510) and build the app from your own
> files. Other Steam builds are rejected; the pinned hashes are in
> [docs/setup.md](docs/setup.md#4-prepare-the-game-files). Do not distribute a
> built IPA, because it contains code translated from your copy of the game.

> [!WARNING]
> **Work in progress.** The menu, campaign tutorial, audio, touch and physical
> controller input, and offline saves work on a physical device. Performance is
> not locked to 60 fps: normal gameplay measured 35-45 fps at 1311x603, and
> heavy scenes can drop to 20-30 fps. Online/multiplayer, cloud saves,
> achievements and on-screen keyboard input are not supported.

> [!NOTE]
> This project is AI-assisted: the port's code, patches, tooling and
> documentation were developed with AI coding agents under human direction,
> testing and review.

## Features

- **Static recompilation:** `Ryse.exe` and its five helper DLL modules are
  translated from x86-64 Windows code into C and compiled for
  `arm64-apple-ios18.0`. CryEngine, FMOD audio and the game logic run natively.
- **Direct3D 11 on Metal:** Direct3D 11 calls go through Recomp-Framework's
  `d3d11_dxmt` bridge into a static DXMT library, which uses Metal for rendering
  and a persistent pipeline archive for faster later launches.
- **iOS runtime:** Recomp-Framework supplies the Windows runtime, an
  UIKit/CAMetalLayer host, touch controls and XInput controller mapping.
- **Offline play:** local Steam saves are stored in the app container and
  survive relaunches and IPA updates without a Steam connection.

## Status

| Area | State |
| --- | --- |
| Boot and menus | Works on a physical arm64 device |
| Campaign | Tutorial and following stages are playable; heavy scenes still stutter |
| Audio | FMOD music and effects work |
| Input | Touch controls and physical GCController gamepads work |
| Saves | Offline local saves persist across relaunches and IPA updates |
| Rendering | 1311x603 internal desktop, 60 fps present cap, Low textures |
| Online features | Not supported |

## Requirements

| Requirement | Details |
| --- | --- |
| Device | An arm64 iPhone or iPad running iOS 18.0 or later, with about 26 GB of free storage and 8 GB of RAM recommended. Install [LiveContainer](https://github.com/LiveContainer/LiveContainer) to run the unsigned app. |
| Build host | A Linux x86-64 machine with Docker; a Mac is not required. The build uses the reused `stateofdecayios-dev` container, an iOS SDK installed with `xtool`, pinned Recomp-Framework and DXMT checkouts, and LLVM 15.0.7 for iOS. |
| Game | Your own pinned Steam copy of Ryse: Son of Rome (app 302510). See [docs/setup.md](docs/setup.md#4-prepare-the-game-files) for the required hashes. |

## Build and install

The full environment setup is in [docs/setup.md](docs/setup.md). Once the
dependencies are built and the game files are in `local/game` or `GAME_DIR`,
use these commands:

```sh
./scripts/prepare_game.sh
python3 scripts/verify_hashes.py

# Build the DXMT iOS archive once, then translate and package the app:
./scripts/dev.sh bash -lc 'cd /workspace && make -j$(nproc) dxmt PLATFORM=ios BUILD=build/ios D3D11_BACKEND=dxmt'
./scripts/build_ios.sh

# First install; omit --game on later updates:
./scripts/livecontainer_push.sh build/RyseSonOfRome.ipa \
  --livecontainer-bundle <YOUR_LIVECONTAINER_BUNDLE_ID> \
  --game /workspace/local/game \
  --env-kv RT_DESKTOP=1311x603 \
  --env-kv "DXMT_CONFIG=d3d11.preferredMaxFrameRate = 60"
```

Open LiveContainer on the phone and tap **Ryse: Son of Rome** to launch the
app. LiveContainer signs the guest binary on launch, so keep the phone unlocked
until the game starts.

## Documentation

| Document | Contents |
| --- | --- |
| [docs/setup.md](docs/setup.md) | Dev container, iOS SDK, pinned dependencies, LLVM build, game preparation, IPA build and device installation. |
| [docs/runtime.md](docs/runtime.md) | Environment settings, performance notes, controls, saves, logs, architecture and repository layout. |
| [docs/troubleshooting.md](docs/troubleshooting.md) | Fixes for common build, device and launch problems. |
| [docs/ios-bringup-log.md](docs/ios-bringup-log.md) | Bring-up measurements and investigation notes. |

## Credits

- [Recomp-Framework](https://github.com/NightSightProductions/Recomp-Framework)
  provides the Windows runtime and static recompilation tooling (MIT).
- [DXMT](https://github.com/3Shain/dxmt) provides the Direct3D 11 to Metal
  translation layer (LGPL-2.1) and is linked statically from the pinned commit
  plus `patches/0002-dxmt-ios-port.patch`.
- [LLVM](https://llvm.org/) 15.0.7 is built as iOS static libraries for DXMT's
  shader compiler (Apache-2.0 with LLVM exceptions).
- [LiveContainer](https://github.com/LiveContainer/LiveContainer) hosts and signs
  the unsigned app on device.
- The app icon comes from [SteamGridDB #27110](https://www.steamgriddb.com/icon/27110).

## Legal

This is an unofficial community project, not affiliated with or endorsed by
Crytek, Microsoft or Valve. Ryse: Son of Rome and its assets belong to their
respective owners; this repository ships no game files.
