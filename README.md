# Ryse: Son of Rome — iOS static recompilation

Bring your own Windows copy of Ryse: Son of Rome (Steam app 302510) to a physical
arm64 iPhone/iPad using Recomp-Framework and an iOS build of DXMT.

- Build/package/deploy runs on Linux inside Docker.
- The only one-time macOS/CI step is generating DXMT's four Metal shader headers.
- Game files and generated C are never committed.

Design: `docs/superpowers/specs/2026-12-30-ryse-ios-design.md`
Plan: `docs/superpowers/plans/2026-12-30-ryse-ios.md`

## Quick start

```sh
./scripts/dev.sh bash -lc 'cd /workspace && ./scripts/build_ios.sh'
./scripts/livecontainer_push.sh build/RyseSonOfRome.ipa --game game
```
