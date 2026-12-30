#!/usr/bin/env python3
"""Print the latest Ryse-recomp.log (and DXMT logs) from a LiveContainer guest."""
import argparse
import os
import shutil
import sys

from livecontainer_push import MOUNT, load_plist, mount_livecontainer, resolve_livecontainer_bundle, unmount_livecontainer


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--livecontainer-bundle", default="com.kdt.livecontainer")
    parser.add_argument("--bundle-id", default="local.ryse.recomp")
    parser.add_argument("--log-name", default="Ryse-recomp.log")
    parser.add_argument("--out", help="copy the log to this path instead of printing it")
    parser.add_argument("--all", action="store_true", help="also print previous session logs")
    parser.add_argument("--tail", type=int, default=0, help="print only the last N lines")
    args = parser.parse_args()
    args.livecontainer_bundle = resolve_livecontainer_bundle(args.livecontainer_bundle)
    mount_livecontainer(args.livecontainer_bundle)
    try:
        app_dir = os.path.join(MOUNT, "Applications", args.bundle_id + ".app")
        data_uuid = load_plist(os.path.join(app_dir, "LCAppInfo.plist")).get("LCDataUUID")
        if not data_uuid:
            print(f"no LCDataUUID for {args.bundle_id}", file=sys.stderr)
            return 1
        data_dir = os.path.join(MOUNT, "Data", "Application", data_uuid)
        logs = os.path.join(data_dir, "Library", "Logs")
        paths = [os.path.join(logs, args.log_name)]
        if args.all:
            paths += sorted(
                os.path.join(logs, name) for name in os.listdir(logs)
                if name.startswith(args.log_name[:-4]) and name != args.log_name
            )
        found = False
        for path in paths:
            if not os.path.isfile(path):
                continue
            found = True
            if args.out and path == paths[0]:
                shutil.copyfile(path, args.out)
                print(path, "->", args.out, flush=True)
            else:
                print(f"===== {path} =====", flush=True)
                with open(path, errors="replace") as f:
                    text = f.read()
                if args.tail > 0:
                    text = "".join(text.splitlines(keepends=True)[-args.tail:])
                sys.stdout.write(text)
        if not found:
            print(f"no {args.log_name} in {logs}", file=sys.stderr)
            return 1
    finally:
        unmount_livecontainer()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
