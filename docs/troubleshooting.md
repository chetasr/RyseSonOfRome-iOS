# Troubleshooting

## Setup and build

| Symptom | Cause / fix |
|---|---|
| `Missing image stateofdecayios-dev; build it from ../StateOfDecayiOS/.devcontainer first.` | Build the reused container image as shown in [setup.md](setup.md#1-set-up-the-dev-container-and-ios-sdk). |
| `No iPhoneOS*.sdk under .../darwin.artifactbundle` | Install the SDK from Xcode.xip: `./scripts/dev.sh bash -lc 'xtool sdk install /downloads/Xcode.xip'`, then `xtool sdk status`. |
| `prepare_game: unexpected Ryse.exe hash ...` | Not the pinned Steam build. Compare against the table in [setup.md](setup.md#4-prepare-the-game-files); title updates are unsupported. |
| `verify_hashes: missing ...` or hash mismatch | Set `GAME_DIR` to the complete Steam install containing `Bin64/Ryse.exe` and all DLLs; run `scripts/prepare_game.sh` first. |
| `make app` fails with missing `build/ios/dxmt/libdxmt_ios.a` | Build DXMT first: `./scripts/dev.sh bash -lc 'cd /workspace && make -j$(nproc) dxmt PLATFORM=ios BUILD=build/ios D3D11_BACKEND=dxmt'`. |
| Icon generation fails | Needs Pillow and SteamGridDB access (or cached `local/assets/steamgriddb_27110.png`). Run `python3 scripts/make_app_icons.py --out-dir build/icons` in the dev container. |

## Device and launch

| Symptom | Cause / fix |
|---|---|
| `livecontainer_push.sh` cannot mount or find the device | Unlock and trust the iPhone, check USB passthrough and `ifuse`, and pass the correct `--livecontainer-bundle` ID. |
| First LiveContainer launch exits immediately | LiveContainer signs/patches the binary on launch; tap the app again with the phone unlocked. |
| `guest image range 0x137000000 is not free` | Transient ASLR collision at the fixed guest base; relaunch. The log lists overlapping dyld images. |
| Low memory or app dies during play | Check `[mem]` lines with `RT_MEMWATCH=1`. Use 1311x603, close other apps and prefer LiveContainer's multitask mode. |
| Heavy stutter on first area/scene | Metal pipeline archive warming. Play briefly, background the app, then relaunch; keep `Library/Caches/dxmt/pipeline_archive.metallib`. Heavy scenes can also be GPU-bound at 1311x603. |
| LiveContainer banner is white-on-white / no accent color | Stale `cachedColor` from an older icon-less install. Re-run `scripts/livecontainer_push.sh` or clear LiveContainer's icon cache; the script clears `cachedColor` and refreshes `LCAppIconLight.png`. |
| Blank icon | Run `scripts/make_app_icons.py` before `build_ios.sh`; `make app` picks up `build/icons/*.png`. |

Fetch the runtime log with
`./scripts/device_logs.sh --livecontainer-bundle <YOUR_LIVECONTAINER_BUNDLE_ID> --out build/Ryse-recomp.log`.
See [runtime.md](runtime.md) for settings and diagnostics.
