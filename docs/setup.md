# Setup and iPhone installation

This guide builds and installs the iOS port from your own Steam copy. All build
steps run on Linux x86-64 in Docker, so a Mac is not required.

> [!IMPORTANT]
> Setup and builds use your own pinned Steam copy of Ryse: Son of Rome
> (app 302510). Other builds are rejected, and the game data stays local under
> ignored `local/` and `build/` directories.

## 1. Set up the dev container and iOS SDK

Clone the repository, then create the reused container image if missing:

```sh
git clone https://github.com/chetasr/RyseSonOfRome-iOS.git RyseSonOfRomeiOS
cd RyseSonOfRomeiOS

git clone https://github.com/chetasr/StateOfDecayiOS.git ../StateOfDecayiOS
docker build --build-arg XTOOL_VERSION=1.26.0 -t stateofdecayios-dev \
  -f ../StateOfDecayiOS/.devcontainer/Dockerfile ../StateOfDecayiOS/.devcontainer
```

`scripts/dev.sh` starts the `ryse-ios-dev` container, mounts this repository at
`/workspace`, keeps its root filesystem in the `sod-ios-home` volume, mounts
`~/Downloads` read-only at `/downloads`, and bridges USB when available.

Install the iPhoneOS SDK once from your Xcode.xip:

```sh
./scripts/dev.sh bash -lc 'xtool sdk install /downloads/Xcode.xip'
./scripts/dev.sh bash -lc 'xtool sdk status'
```

If Xcode.xip is not in `~/Downloads`, set `RYSE_DOWNLOADS_DIR` before the first
`scripts/dev.sh` run. The SDK stays in `sod-ios-home` across container rebuilds.

Verify the toolchain:

```sh
./scripts/check_toolchain.sh
```

The host needs Docker; USB installation needs `usbmuxd`, `ifuse` and `socat`
(or a working usbmuxd bridge). Icon generation needs Python 3 with Pillow; the
dev container includes `python3-pil`.

## 2. Get the pinned dependencies

`third_party/` is ignored. Check out the pinned revisions and apply the patches:

```sh
# Recomp-Framework (MIT)
git clone https://github.com/NightSightProductions/Recomp-Framework.git third_party/framework
git -C third_party/framework checkout 71aa9fae79a0b9bcdca6d847e604cc7819c933ec
git -C third_party/framework apply "$PWD/patches/0001-recomp-linux-ios.patch"

# DXMT (LGPL-2.1)
git clone https://github.com/3Shain/dxmt.git third_party/dxmt
git -C third_party/dxmt checkout 0060b56d03e841f345dd6c261342b43a8cf8ad4a
git -C third_party/dxmt submodule update --init --recursive include/native/directx external/nvapi
git -C third_party/dxmt apply "$PWD/patches/0002-dxmt-ios-port.patch"
```

`0001-recomp-linux-ios.patch` has the Linux/iOS framework changes and Ryse
runtime shims. `0002-dxmt-ios-port.patch` has the iOS DXMT port and Metal fixes.
Four generated DXMT Metal shader headers are committed in
`resources/dxmt-generated-ios/` with `SHA256SUMS`. Regenerate them on macOS or
with `.github/workflows/dxmt-ios-headers.yml` only after changing DXMT shaders.

## 3. Build LLVM 15.0.7 for iOS

DXMT's airconv needs LLVM 15.0.7 static libraries for arm64 iOS. Build a host
`llvm-tblgen`, then cross-build with the script:

```sh
git clone --depth 1 --branch llvmorg-15.0.7 --filter=blob:none --sparse \
  https://github.com/llvm/llvm-project.git third_party/llvm-project
git -C third_party/llvm-project sparse-checkout set llvm cmake third-party

./scripts/dev.sh bash -lc '
  cd /workspace &&
  cmake -G Ninja -S third_party/llvm-project/llvm -B third_party/llvm-host-build \
    -DCMAKE_BUILD_TYPE=Release -DLLVM_TARGETS_TO_BUILD= -DLLVM_BUILD_TOOLS=Off \
    -DLLVM_INCLUDE_TESTS=Off -DLLVM_INCLUDE_BENCHMARKS=Off -DLLVM_INCLUDE_EXAMPLES=Off &&
  ninja -C third_party/llvm-host-build llvm-tblgen &&
  JOBS=$(nproc) ./scripts/build_llvm_ios.sh
'
```

This produces `third_party/llvm-ios-install/` (`lib/libLLVM*.a` and headers).
It is a one-time build; later builds reuse it.

## 4. Prepare the game files

Keep the Steam copy at the default Linux path
(`~/.steam/debian-installation/steamapps/common/Ryse Son of Rome`, mounted by
`scripts/dev.sh` at `/workspace/local/game`), place it in this repository's
ignored `local/game/`, or set `GAME_DIR`.

Only the pinned Steam release is supported:

| File | SHA-256 |
|---|---|
| `Bin64/Ryse.exe` (Steam-wrapped) | `7e9685d77940dfcdfa0f15529242bf3e2c1bb744b44506720db94c1c4b17a20d` |
| Unwrapped `build/orig/Ryse.exe` | `a1a08590d662320c7a5fc6bec6e1047b35f9397913c247f368e5db19619c719f` |

Verify the install, unwrap the SteamStub wrapper into ignored
`build/orig/Ryse.exe`, and write the manifest:

```sh
./scripts/prepare_game.sh
python3 scripts/verify_hashes.py
```

`verify_hashes.py` checks the wrapped and unwrapped `Ryse.exe` plus the seven
`Bin64` DLLs in `build/game-manifest.json` (9 files). Other builds and title
updates are rejected. Never commit `local/`, `third_party/`, `build/` or
generated code.

## 5. Build the IPA

Generate the optional app icon. The script fetches SteamGridDB icon 27110 into
`local/assets/` and writes `AppIcon*.png` on a dark gray background with a 10%
margin:

```sh
./scripts/dev.sh bash -lc 'cd /workspace && python3 scripts/make_app_icons.py --out-dir build/icons'
```

Build the DXMT archive once, then translate and package:

```sh
./scripts/dev.sh bash -lc 'cd /workspace && make -j$(nproc) dxmt PLATFORM=ios BUILD=build/ios D3D11_BACKEND=dxmt'
./scripts/build_ios.sh
```

`build_ios.sh` unwraps `Ryse.exe`, translates it and its modules on first run
into ignored `build/gen_live/` (live-register translation, `-O3 -mcpu=apple-a18`,
relaxed FP memory ordering), builds the app, patches the guest Mach-O for
LiveContainer and writes `build/RyseSonOfRome.ipa`.

The unsigned IPA is about 100 MB (runtime, recompiled code, DXMT archive and
your unwrapped game image; the 26 GB of game data is copied separately).

> [!WARNING]
> Do not distribute the built IPA. It contains code translated from your copy of
> the game; share this repository and let others build from their own copy.

If DXMT source changes, rebuild its archive cleanly, then rerun
`build_ios.sh`:

```sh
./scripts/dev.sh bash -lc 'cd /workspace && rm -rf build/ios/dxmt-ios-build build/ios/dxmt/libdxmt_ios.a &&
  make -j$(nproc) dxmt PLATFORM=ios BUILD=build/ios D3D11_BACKEND=dxmt'
```

## 6. Install and play on your iPhone

1. Install LiveContainer on the unlocked, trusted iPhone and make USB visible to
   the dev container.
2. Push the IPA and copy the game folder on first install:

   ```sh
   ./scripts/livecontainer_push.sh build/RyseSonOfRome.ipa \
     --livecontainer-bundle <YOUR_LIVECONTAINER_BUNDLE_ID> \
     --game /workspace/local/game \
     --env-kv RT_DESKTOP=1311x603 \
     --env-kv "DXMT_CONFIG=d3d11.preferredMaxFrameRate = 60"
   ```

   `--livecontainer-bundle` defaults to `com.kdt.livecontainer`; if your
   LiveContainer installation uses a suffixed bundle ID, find it under
   LiveContainer's Documents and pass it here. The first `--game` copy transfers
   about 26 GB over USB to `Documents/Ryse`; omit `--game` on later updates.
3. Open **LiveContainer** and tap **Ryse: Son of Rome**. LiveContainer patches
   and signs the guest binary on launch; if the first tap exits, tap it again
   with the phone unlocked.
4. For more memory headroom, enable LiveContainer's multitask mode (LiveProcess)
   if available; classic mode also works with the current memory fixes.

Update only the app (game data, saves, overlay and env settings are kept):

```sh
./scripts/livecontainer_push.sh build/RyseSonOfRome.ipa \
  --livecontainer-bundle <YOUR_LIVECONTAINER_BUNDLE_ID> \
  --env-kv RT_DESKTOP=1311x603 \
  --env-kv "DXMT_CONFIG=d3d11.preferredMaxFrameRate = 60"
```

Force-quit Ryse in the app switcher before updating; the running process keeps
the old signed image. The push script updates the bundle in place and keeps its
data container (`LCDataUUID`). Refresh game data separately with
`--data-only --bundle-id local.ryse.recomp`.

### What the push script writes

| Target | Contents |
| --- | --- |
| Guest `Documents/Ryse/` | Game data (about 26 GB on the first `--game` push). |
| Guest `Documents/Ryse/autoexec.cfg` and `user.cfg` | Overlay from `resources/overlays/Ryse/`; `autoexec.cfg` sets `sys_spec_textureresolution 1` and `r_FullscreenWindow 0`. |
| Guest `Documents/userdata/env.txt` | Environment settings passed with `--env-kv`. |
| App bundle and LiveContainer cache | `AppIcon*.png` and `LCAppIconLight.png`; stale `cachedColor` values are cleared so LiveContainer recomputes the banner accent from the new icon. |

For runtime settings, controls, saves and logs, see [runtime.md](runtime.md).
For failures, see [troubleshooting.md](troubleshooting.md).
