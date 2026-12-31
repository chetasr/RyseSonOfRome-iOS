# Repository Layout Cleanup Design

**Goal:** Make the workspace root describe the project, not the build machine.

**Why:** The repository root currently mixes tracked source with downloaded
checkouts, generated translation output, build products, the user's game files,
device sockets, and empty placeholder files. This makes the project hard to
navigate, obscures what is safe to commit, and makes setup instructions
inconsistent after every build.

## Constraints

- Keep the build on Linux inside the existing `ryse-ios-dev` dev container.
- Preserve the pinned upstream checkouts and the existing patch workflow.
- Do not change game/runtime behavior, the DXMT patch contents, or device
  deployment behavior.
- Keep the game and all generated game-derived files ignored and out of git.
- No changes to a connected iPhone are required for the cleanup itself.
- Do not create git commits or stage files as part of this work.

## Approaches considered

1. **Only add `.gitignore` entries and clean the root.** Tempting, but the next
   build recreates the same root-level folders and symlinks.
2. **Move the whole build into a separate project directory.** Clean for
   generated files, but breaks the `dev.sh` `/workspace` bind, the framework's
   relative paths, and every documented command for little benefit.
3. **Group by ownership: config, resources, dependencies, local inputs, and
   build output.** Recommended. Tracked project code stays where users expect;
   ignored directories get one clear home each.

## Selected layout

```text
.
├── config/                 # tracked build configuration
│   ├── ios.toolchain.cmake
│   └── modules.mk
├── docs/                   # current docs; historical plans remain under superpowers/
├── patches/                # upstream patches
├── resources/              # tracked non-code resources
│   ├── dxmt-generated-ios/
│   └── overlays/Ryse/
├── scripts/                # build, packaging and device entrypoints (flat)
├── src/                    # Ryse-specific C runtime
├── tests/                  # smoke/DXMT test apps
├── tools/                  # PE/Mach-O/runtime analysis helpers (flat)
├── third_party/            # ignored: framework/, dxmt/, LLVM checkouts/builds
├── local/                  # ignored: game/, assets/
└── build/                  # ignored: every generated/build artifact
```

`.github/` stays at the root because GitHub requires it. `scripts/` and
`tools/` remain top-level on purpose: they are tracked project code and their
names are part of the documented command surface.

### Ownership rules

- `config/`: Makefile fragments and toolchain files only.
- `resources/`: tracked files consumed by the build or copied to the device:
  DXMT generated headers and `Ryse` config overlays.
- `third_party/`: downloaded code only (`framework/`, `dxmt/` and LLVM source,
  build, install trees). Never commit anything from this directory.
- `local/`: player-supplied or cached local input only (`local/game/`, icon
  source cache under `local/assets/`). Never commit.
- `build/`: all generated output, logs, translated code, app bundles, IPAs,
  test builds, caches and the host usbmuxd socket. Never commit.

### Build output paths

- `build/orig/Ryse.exe` and `build/orig/orig_<module>.dll` links.
- `build/gen/game/` and `build/gen/gen_<module>/` translation output.
- `build/ios/RyseSonOfRome.app`, `build/ios/dxmt/` and
  `build/ios/dxmt-ios-build/`.
- `build/icons/`, `build/tests/<test>/`, `build/RyseSonOfRome.ipa`, logs.
- `build/.usbmuxd.sock` for the dev-container USB bridge.
- `local/assets/steamgriddb_27110.png` for the cached icon source.

### Framework path change

The pinned framework hardcodes `orig_<module>.dll` and `gen_<module>/` at the
make working directory. The project needs two optional make variables in the
framework patch so translation output can live under `build/`:

- `MODULE_LINK_DIR` (default `.`) for `orig_<module>.dll`.
- `MODULE_GEN_DIR` (default `.`) for the generated module directory.

The project Makefile sets `MODULE_LINK_DIR = build/orig`,
`MODULE_GEN_DIR = build/gen`, `GEN_DIR = build/gen/game`, and
`GAME_EXE = build/orig/Ryse.exe`. Defaults keep upstream behavior unchanged for
other projects.

## Migration order

1. Move tracked configuration/resources and update references.
2. Move dependency checkouts into `third_party/` and update paths.
3. Move local inputs into `local/` and unify all generated output under
   `build/`.
4. Add the framework path knobs and move translation outputs under `build/`.
5. Update tests, CI, docs and `.gitignore`; remove stale root artifacts.
6. Run the full Linux build and smoke checks to prove the new layout works.
