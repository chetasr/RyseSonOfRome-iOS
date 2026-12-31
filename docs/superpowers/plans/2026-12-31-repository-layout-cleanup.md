# Repository Layout Cleanup Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Move every dependency, local input and generated artifact out of the
repository root, leaving a small, documented project layout without changing
runtime or device behavior.

**Architecture:** Group files by ownership: tracked configuration/resources stay
at the root under `config/` and `resources/`; downloaded upstream checkouts move
under ignored `third_party/`; player data and cached icon art move under ignored
`local/`; all build products, translated code, test builds and the USB socket
move under ignored `build/`. The framework's make module variables are extended
so module translation can write into `build/gen`; the pinned upstream patch is
refreshed for that change.

**Tech Stack:** GNU make, Bash, Python 3, Recomp-Framework, DXMT, xtool/iOS SDK.

**Spec:** `docs/superpowers/specs/2026-12-31-repository-layout-design.md`

## Global Constraints

- Do not change game behavior, runtime behavior, DXMT source patches, or device deployment semantics.
- Never commit or stage changes; leave all moves and edits in the working tree.
- Keep `local/`, `third_party/`, and `build/` ignored; no game data, vendored source or generated output may enter git.
- Device testing is not required for this cleanup; Linux compile/package checks are the acceptance gate.
- Keep existing developer entrypoint names (`scripts/dev.sh`, `scripts/build_ios.sh`, etc.) and the pinned framework/DXMT patch workflow.

## Review Focus

- A script that resolves the repository root with `dirname` still finds its sibling scripts after moves.
- A fresh checkout has no `build/` directory; `scripts/dev.sh`, `prepare_game.sh` and `make` create the directories they need.
- Module translation works when `build/orig` and `build/gen` are empty, and never recreates `orig_*.dll` or `gen_*` at the root.
- `scripts/livecontainer_push.py` still finds the default overlay and never copies from the old `overlays/` path.
- Historical bring-up log entries remain readable without implying old paths are current, and all current README/CI/docs commands use the new layout.

---

### Task 1: Move tracked configuration and resources

**Files:**
- Create: `config/`, `resources/dxmt-generated-ios/`, `resources/overlays/Ryse/`
- Move: `modules.mk` → `config/modules.mk`, `cmake/ios.toolchain.cmake` → `config/ios.toolchain.cmake`, `dxmt-generated-ios/*` → `resources/dxmt-generated-ios/`, `overlays/Ryse/*` → `resources/overlays/Ryse/`
- Delete: `native.txt`, `patches.txt` (both empty)
- Modify: `Makefile`, `scripts/build_dxmt_ios.sh`, `scripts/build_llvm_ios.sh`, `scripts/check_toolchain.sh`, `scripts/livecontainer_push.py`, `tests/ios_dxmt/Makefile`, `.github/workflows/dxmt-ios-headers.yml`

**Interfaces:**
- Consumes: none.
- Produces: `config/modules.mk` as the Makefile module list; `resources/dxmt-generated-ios/` as the DXMT header input; `resources/overlays/Ryse/` as the default device overlay.

- [ ] **Step 1: Move the files and directories**

```sh
mkdir -p config resources/dxmt-generated-ios resources/overlays
mv modules.mk config/modules.mk
mv cmake/ios.toolchain.cmake config/ios.toolchain.cmake
rmdir cmake
mv dxmt-generated-ios/* resources/dxmt-generated-ios/
rmdir dxmt-generated-ios
mv overlays/Ryse resources/overlays/Ryse
rmdir overlays
rm native.txt patches.txt
```

- [ ] **Step 2: Update Makefile and script references**

In `Makefile`, delete the `NATIVE` and `PATCHES` assignments and change the
module include to `-include config/modules.mk` (set `NATIVE`/`PATCHES` only if a
future project actually supplies non-empty files). In
`scripts/build_dxmt_ios.sh`, set `headers=${DXMT_IOS_HEADERS:-$root/resources/dxmt-generated-ios}`.
In `scripts/build_llvm_ios.sh`, change the toolchain path to
`$root/config/ios.toolchain.cmake`. In `scripts/check_toolchain.sh`, change the
CMake toolchain argument to `/workspace/config/ios.toolchain.cmake`. In
`scripts/livecontainer_push.py`, change the default overlay path to
`resources/overlays/Ryse` and update its docstring. In
`tests/ios_dxmt/Makefile`, set `DXMT_IOS_HEADERS = $(CURDIR)/../../resources/dxmt-generated-ios`.
In `.github/workflows/dxmt-ios-headers.yml`, keep cloning the pinned DXMT
checkout under `third_party/dxmt`, call
`./scripts/gen_dxmt_metal_headers.sh third_party/dxmt build/dxmt-generated-ios`,
and upload `build/dxmt-generated-ios` (the exact clone path is completed in
Task 2).

- [ ] **Step 3: Verify there are no stale references**

Run:

```sh
rg -n 'dxmt-generated-ios|overlays/Ryse|cmake/ios.toolchain|native\.txt|patches\.txt' \
  Makefile scripts tests .github
```

Expected: only `resources/dxmt-generated-ios`, `resources/overlays/Ryse`,
`config/ios.toolchain.cmake`, or deliberately optional-comment references remain.
Run `bash -n scripts/*.sh tests/ios_smoke/check.sh` and
`python3 -m py_compile scripts/*.py tools/*.py`; both exit 0.

### Task 2: Move pinned dependency checkouts under `third_party/`

**Files:**
- Move: `framework/` → `third_party/framework/`, `dxmt/` → `third_party/dxmt/`
- Modify: `Makefile`, `scripts/build_dxmt_ios.sh`, `scripts/dev.sh`, `tests/ios_dxmt/Makefile`, `tests/ios_dxmt_device/Makefile`, `docs/README-ios.md`, `README.md`

**Interfaces:**
- Consumes: Task 1's `resources/dxmt-generated-ios` and `config/modules.mk`.
- Produces: `third_party/framework` as `FW`; `third_party/dxmt` as `DXMT_DIR`; all existing patch files still apply relative to each checkout root.

- [ ] **Step 1: Move the checkouts and update Makefile**

```sh
mv framework third_party/framework
mv dxmt third_party/dxmt
```

In `Makefile`, set `FW = third_party/framework` and `DXMT_DIR = third_party/dxmt`
(`DXMT_DIR` is normally supplied by the framework; setting it explicitly keeps
the project path explicit). Update `DXMT_IOS_HEADERS` in `tests/ios_dxmt/Makefile`
and `DXMT`/`FW` in `tests/ios_dxmt_device/Makefile` to use
`../../third_party/framework` and `../../third_party/dxmt`. In
`scripts/build_dxmt_ios.sh`, set the defaults:

```sh
dxmt=${DXMT_SRC:-$root/third_party/dxmt}
build=${DXMT_IOS_BUILD:-$root/build/dxmt-ios-build}
llvm=${LLVM_IOS_INSTALL:-$root/third_party/llvm-ios-install}
headers=${DXMT_IOS_HEADERS:-$root/resources/dxmt-generated-ios}
```

- [ ] **Step 2: Update setup instructions**

Update the two clone commands in `README.md` and `docs/README-ios.md` to clone
into `third_party/framework` and `third_party/dxmt`; update any path checks in
those documents (`dxmt/` → `third_party/dxmt/`, `framework/` →
`third_party/framework/`). Do not rewrite historical entries in
`docs/ios-bringup-log.md`; Task 5 adds a layout note there.

- [ ] **Step 3: Verify checkout identity and patch applicability**

Run:

```sh
git -C third_party/framework status --short
git -C third_party/dxmt status --short
git -C third_party/framework diff HEAD --stat
git -C third_party/dxmt diff HEAD --stat
```

Expected: both checkouts still show the existing Ryse/DXMT modifications; no
new files were copied into the root. Run both patch apply checks with a
temporary worktree:

```sh
git -C third_party/framework worktree add --detach /tmp/fw-check HEAD
git -C third_party/dxmt worktree add --detach /tmp/dxmt-check HEAD
git -C /tmp/fw-check apply --check "$PWD/patches/0001-recomp-linux-ios.patch"
git -C /tmp/dxmt-check apply --check "$PWD/patches/0002-dxmt-ios-port.patch"
git -C third_party/framework worktree remove --force /tmp/fw-check
git -C third_party/dxmt worktree remove --force /tmp/dxmt-check
```

Expected: both `git apply --check` commands exit 0.

### Task 3: Move local inputs and unify build/test output under `build/`

**Files:**
- Move: `game/` → `local/game/`, `assets/` → `local/assets/`
- Modify: `Makefile`, `scripts/dev.sh`, `scripts/prepare_game.sh`, `scripts/verify_hashes.py`, `scripts/make_app_icons.py`, `scripts/build_ios.sh`, `tests/ios_dxmt/Makefile`, `tests/ios_smoke/Makefile`, `tests/ios_smoke/check.sh`, `tests/ios_dxmt_device/Makefile`

**Interfaces:**
- Consumes: `third_party/` dependencies from Task 2; `local/game` holds the player's Steam install, `local/assets` holds the icon cache.
- Produces: all generated output paths under `build/`; `dev.sh` mounts the game at `/workspace/local/game` and bridges USB at `/workspace/build/.usbmuxd.sock`.

- [ ] **Step 1: Move local inputs and remove the old root symlinks**

```sh
mkdir -p local
mv game local/game
mv assets local/assets
rm -f orig.exe orig_*.dll
```

The old `orig*.dll` links pointed into `game/Bin64`; the framework will recreate
them under `build/orig` in Task 4. Do not recreate them at the root.

- [ ] **Step 2: Update local input and build paths**

- `Makefile`: set `BUILD ?= build/ios`, `GAME_EXE = build/orig/Ryse.exe`,
  `GEN_DIR = build/gen/game`, `MODULE_EXE = local/game/Bin64/Ryse.exe`,
  `DXMT_IOS_HEADERS = resources/dxmt-generated-ios`,
  `DXMT_IOS_LLVM = third_party/llvm-ios-install`,
  `DXMT_IOS_BUILD_SCRIPT = scripts/build_dxmt_ios.sh`.
- `scripts/dev.sh`: mount the host Steam folder at `/workspace/local/game`;
  create `$root/build` before creating the bridge socket; use
  `$root/build/.usbmuxd.sock` and `USBMUXD_SOCKET_ADDRESS=UNIX:/workspace/build/.usbmuxd.sock`.
- `scripts/prepare_game.sh`: default `default_game="$root/local/game"` before
  falling back to `$HOME/.steam/debian-installation/steamapps/common/Ryse Son of Rome`.
- `scripts/verify_hashes.py`: use `local/game` as `--game` default when it
  exists, otherwise keep the existing Steam path default.
- `scripts/make_app_icons.py`: default source cache
  `repo / "local/assets" / "steamgriddb_27110.png"`.
- `scripts/build_ios.sh`: use `BUILD=build/ios`, patch
  `build/ios/RyseSonOfRome.app/RyseSonOfRome`, package
  `--app build/ios/RyseSonOfRome.app --out build/RyseSonOfRome.ipa`, and print
  those paths. Remove the old `ln -sfn build/orig/Ryse.exe orig.exe` line.
- Test output paths: `tests/ios_dxmt/Makefile`,
  `tests/ios_smoke/Makefile` and `tests/ios_dxmt_device/Makefile` use
  `BUILD = ../../build/tests/<test-name>`; `tests/ios_smoke/check.sh` uses
  `../../build/tests/ios_smoke` for the app and IPA. `tests/ios_dxmt_device/Makefile`
  links the main staged archive at `../../build/ios/dxmt/libdxmt_ios.a` and reads
  `../../build/ios/dxmt/link.txt` instead of `../../dxmt/build-ios/...`.

- [ ] **Step 3: Verify local files are ignored and no stale path remains**

Run:

```sh
rg -n '(^|[^a-zA-Z_])game/|assets/|build-ios|/workspace/game|orig_|orig\.exe|usbmuxd\.sock' \
  Makefile scripts tests
find local -maxdepth 3 -type f | head
```

Expected: `local/game` and `local/assets` contain the moved inputs; no script
references the old root `game/`, `assets/`, `build-ios` or root `orig.exe`.
Check `git check-ignore -v local/game local/assets build/ios` exits 0 for all
three after Task 5's `.gitignore` update.

### Task 4: Parameterize module translation paths and move generated code under `build/`

**Files:**
- Modify: `third_party/framework/win64/win64.mk`
- Refresh: `patches/0001-recomp-linux-ios.patch`
- Modify: `Makefile`, `scripts/build_ios.sh`, `scripts/translate.sh`

**Interfaces:**
- Consumes: Task 2 framework checkout; Task 3 `GAME_EXE`, `MODULE_EXE` and `BUILD` paths.
- Produces: framework make variables `MODULE_LINK_DIR` and `MODULE_GEN_DIR` with defaults `.`; project translation at `build/gen/game/*.c` and `build/gen/gen_<module>/*.c`; module DLL links at `build/orig/orig_<module>.dll`.

- [ ] **Step 1: Patch the framework module rules**

In `third_party/framework/win64/win64.mk`, add `MODULE_LINK_DIR ?= .` and
`MODULE_GEN_DIR ?= .` beside `MODULE_EXE`. Change the module-from-game rule to
create `$(MODULE_LINK_DIR)/orig_$(1).dll` (creating its parent directory first)
and pass `$(MODULE_LINK_DIR)/orig_$(module).dll` and
`$(MODULE_GEN_DIR)/gen_$(module)` to `MODULE_RULES`. The source link target
must still resolve the DLL relative to `$(MODULE_EXE)` using the existing
`readlink` expression. Keep upstream defaults (`?= .`) so other projects remain
unchanged.

- [ ] **Step 2: Configure the project paths**

In `Makefile`, add:

```make
MODULE_LINK_DIR = build/orig
MODULE_GEN_DIR  = build/gen
```

Keep `GEN_DIR = build/gen/game` and `GAME_EXE = build/orig/Ryse.exe` from Task 3.
In `scripts/build_ios.sh`, replace the old `gen/` staleness check with
`build/gen/game/tables.c` and `find build/gen -name '*.c' -newer build/orig/Ryse.exe`.
In `scripts/translate.sh`, keep `make gen`; its log remains
`build/translation.log`.

- [ ] **Step 3: Migrate existing generated translation output for local testing**

Before deleting the old local output, move the generated trees so the first
build after the reorganisation does not need to translate everything again:

```sh
mkdir -p build/gen
[ -d gen ] && mv gen build/gen/game
for d in gen_*; do [ -d "$d" ] && mv "$d" build/gen/; done
rm -rf build-ios
```

On a fresh checkout there is no `gen*` directory; `make gen` creates everything
under `build/gen`. Existing `build/orig/Ryse.exe` is reused by
`scripts/prepare_game.sh`.

- [ ] **Step 4: Refresh the framework patch**

After editing `third_party/framework/win64/win64.mk`, refresh the tracked
framework patch exactly as before, preserving the untracked runtime file:

```sh
{ git -C third_party/framework diff HEAD; \
  git -C third_party/framework diff --no-index /dev/null win64/runtime/msvcr100_auto.c || true; } \
  > patches/0001-recomp-linux-ios.patch.new
mv patches/0001-recomp-linux-ios.patch.new patches/0001-recomp-linux-ios.patch
```

- [ ] **Step 5: Verify make resolves all new paths**

Run:

```sh
./scripts/dev.sh bash -lc 'cd /workspace && make -n gen PLATFORM=ios BUILD=build/ios' | head -5
./scripts/dev.sh bash -lc 'cd /workspace && make -n app PLATFORM=ios BUILD=build/ios D3D11_BACKEND=dxmt' | grep -E 'build/gen|build/orig|build/ios' | head
```

Expected: `make -n gen` targets `build/orig` and `build/gen` paths; `make -n app`
references `build/orig/Ryse.exe`, `build/gen`, `build/ios/fw` and
`build/ios/dxmt/libdxmt_ios.a`; no root `gen_*` or `orig_*` paths appear.

### Task 5: Update docs, CI, ignore rules and remove stale root artifacts

**Files:**
- Move: `docs/README-ios.md` → `docs/development.md`
- Modify: `.gitignore`, `.github/workflows/dxmt-ios-headers.yml`, `README.md`, `docs/development.md`, `docs/ios-bringup-log.md`

**Interfaces:**
- Consumes: final directory names from Tasks 1–4.
- Produces: root listing containing only tracked project directories plus ignored `build/`, `local/`, `third_party/`.

- [ ] **Step 1: Replace `.gitignore` with the ownership-based rules**

Use:

```gitignore
# Local caches and secrets
/.apple/
/.cache/
/.venv/
/.superpowers/
*.log
*.ipa
*.app
.DS_Store
selfIdentity.plist
__pycache__/
*.pyc

# Downloaded dependencies, local game data, and all build output
/third_party/
/local/
/build/
```

- [ ] **Step 2: Update current docs and CI**

- Rename `docs/README-ios.md` to `docs/development.md`; update its commands and
  path references (`dxmt/` → `third_party/dxmt/`, `dxmt-generated-ios/` →
  `resources/dxmt-generated-ios/`, `overlays/` → `resources/overlays/`,
  `game/` → `local/game/`, `build-ios` → `build/ios`, `assets/` →
  `local/assets/`).
- Update every README command, output path and the "Repository layout" section
  to the same mapping. Mention `local/`, `third_party/` and `build/` are ignored.
- Add a short note at the top of `docs/ios-bringup-log.md` that commands and
  paths in historical entries describe the pre-cleanup layout; measurements are
  unchanged. Do not rewrite the historical measurements.
- Ensure `.github/workflows/dxmt-ios-headers.yml` checks out DXMT at
  `third_party/dxmt`, writes `build/dxmt-generated-ios`, and uploads that path.

- [ ] **Step 3: Remove stale root artifacts**

Remove anything left from the old layout after the moves and verification:

```sh
rm -f .usbmuxd.sock
rm -rf build-ios gen gen_* orig* assets game framework dxmt cmake
rm -rf tests/ios_dxmt/build-ios tests/ios_smoke/build-ios tests/ios_dxmt_device/build-ios
```

Do not delete `local/game` or `local/assets`; these are the moved inputs. Remove
old test logs only if they were generated (`tests/*/*.log`); tracked test
sources under `tests/` stay.

- [ ] **Step 4: Verify root layout and ignore rules**

Run:

```sh
find . -maxdepth 1 -mindepth 1 -printf '%f\n' | sort
git check-ignore -v local/game local/assets third_party/framework third_party/dxmt build/ios
git status --short
```

Expected root entries are only `.github`, `.gitignore`, `.superpowers` (ignored),
`.venv` (ignored), `Makefile`, `README.md`, `build`, `config`, `docs`, `local`,
`patches`, `resources`, `scripts`, `src`, `tests`, `third_party`, `tools`.
No `gen*`, `orig*`, `game`, `assets`, `framework`, `dxmt`, `cmake`,
`build-ios`, `native.txt`, `patches.txt` or `.usbmuxd.sock` at the root.

### Task 6: Build and smoke-check the reorganized tree

**Files:** none (verification only).

- [ ] **Step 1: Run static checks**

```sh
bash -n scripts/*.sh tests/ios_smoke/check.sh
python3 -m py_compile scripts/*.py tools/*.py
```

Expected: exit 0.

- [ ] **Step 2: Run the Linux build and packaging path**

```sh
./scripts/check_toolchain.sh
./scripts/build_ios.sh
```

Expected: `build/ios/RyseSonOfRome.app/RyseSonOfRome` and
`build/RyseSonOfRome.ipa` are produced; the build leaves nothing named `gen*` or
`orig*` at the repository root. If `build/gen` was not migrated from an old
checkout, the translation step may take longer but must still write only under
`build/gen`.

- [ ] **Step 3: Run the iOS smoke test**

```sh
./scripts/dev.sh bash -lc 'cd /workspace/tests/ios_smoke && ./check.sh'
```

Expected: `ios-smoke-ok`; the app and IPA are under `build/tests/ios_smoke/`.

- [ ] **Step 4: Verify hashes and final root cleanliness**

```sh
python3 scripts/verify_hashes.py
find . -maxdepth 1 -mindepth 1 -printf '%f\n' | sort
git status --short
```

Expected: `verify_hashes.py` reports the pinned hashes; the root listing matches
Task 5 Step 4; no generated files appear in `git status --short` (ignored
directories are not shown).
