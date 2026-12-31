#!/usr/bin/env python3
"""Install an unsigned .ipa or Ryse game data into LiveContainer over USB.

Runs inside the devcontainer (ifuse + LiveContainer's Documents mounted via
usbmuxd). LiveContainer patches/signs the guest binary on first launch with the
on-device JITLess certificate, so xtool auth / Apple ID are never needed.

Usage:
  livecontainer_push.py <ipa> --game <game-dir>
  livecontainer_push.py --data-only --bundle-id <id> --game <game-dir>
  livecontainer_push.py --data-only --bundle-id <id>

`resources/overlays/Ryse/` (user.cfg) is copied over Documents/Ryse after game data.
"""
import argparse
import datetime
import os
import plistlib
import random
import shutil
import subprocess
import sys
import tempfile
import uuid

LC_BUNDLE = os.environ.get("LIVECONTAINER_BUNDLE", "com.kdt.livecontainer")
MOUNT = "/mnt/live"


def resolve_livecontainer_bundle(requested):
    if requested != "com.kdt.livecontainer":
        return requested
    try:
        output = subprocess.check_output(["ifuse", "--list-apps"], text=True, stderr=subprocess.DEVNULL)
    except (OSError, subprocess.CalledProcessError):
        return requested
    candidates = []
    for line in output.splitlines():
        bundle = line.split(",", 1)[0].strip().strip('"')
        if bundle.startswith("com.kdt.livecontainer"):
            candidates.append(bundle)
    if "com.kdt.livecontainer" in candidates:
        return "com.kdt.livecontainer"
    if len(candidates) == 1:
        print(f"Using LiveContainer bundle {candidates[0]}", flush=True)
        return candidates[0]
    if candidates:
        print(f"Multiple LiveContainer bundles {candidates}; using {candidates[0]}", flush=True)
        return candidates[0]
    return requested


def run(cmd, **kw):
    print("+", " ".join(cmd), flush=True)
    subprocess.run(cmd, check=True, **kw)


def mount_livecontainer(bundle):
    os.makedirs(MOUNT, exist_ok=True)
    if os.path.ismount(MOUNT):
        unmount_livecontainer()
    run(["ifuse", "--documents", bundle, MOUNT, "-o", "big_writes,max_write=1048576,max_read=1048576"])


def unmount_livecontainer():
    if not os.path.ismount(MOUNT):
        return
    for cmd in (["fusermount", "-u", MOUNT], ["umount", MOUNT]):
        try:
            subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return
        except subprocess.CalledProcessError:
            pass
    print(f"warning: could not unmount {MOUNT}", file=sys.stderr)


def copy_file(src, dst, progress=None):
    size = os.path.getsize(src)
    done = 0
    with open(src, "rb") as fi, open(dst, "wb") as fo:
        while True:
            chunk = fi.read(4 << 20)
            if not chunk:
                break
            fo.write(chunk)
            done += len(chunk)
            if progress and (done == size or done // (64 << 20) != (done - len(chunk)) // (64 << 20)):
                progress(done, size)
    if progress:
        progress(size, size)


def copy_tree(src, dst, skip_same_size=True):
    """Recursively copy without preserving permissions/timestamps; optionally skip files present with the same size."""
    os.makedirs(dst, exist_ok=True)
    total = 0
    skipped = 0
    for root, dirs, files in os.walk(src):
        rel = os.path.relpath(root, src)
        out_dir = dst if rel == "." else os.path.join(dst, rel)
        os.makedirs(out_dir, exist_ok=True)
        for name in files:
            in_path = os.path.join(root, name)
            out_path = os.path.join(out_dir, name)
            if os.path.islink(in_path):
                if os.path.lexists(out_path):
                    os.unlink(out_path)
                os.symlink(os.readlink(in_path), out_path)
                continue
            size = os.path.getsize(in_path)
            if skip_same_size and os.path.isfile(out_path) and os.path.getsize(out_path) == size:
                skipped += size
                continue
            if size >= (64 << 20):
                rel_name = os.path.join(rel, name) if rel != "." else name
                print(f"  copying {rel_name} ({size >> 20} MiB)", flush=True)
                copy_file(in_path, out_path, progress=lambda done, total_size, n=rel_name: print(
                    f"    {n}: {done >> 20}/{total_size >> 20} MiB", flush=True)
                    if done == total_size or done // (256 << 20) != (done - (4 << 20)) // (256 << 20) else None)
            else:
                copy_file(in_path, out_path)
            total += size
    print(f"  copied {total} bytes, skipped {skipped} bytes already present", flush=True)


def load_plist(path):
    with open(path, "rb") as f:
        return plistlib.load(f)


def save_plist(path, data):
    tmp = path + ".tmp"
    with open(tmp, "wb") as f:
        plistlib.dump(data, f, fmt=plistlib.FMT_BINARY)
    os.replace(tmp, path)


def find_app(extracted):
    payload = os.path.join(extracted, "Payload")
    for name in os.listdir(payload):
        if name.endswith(".app"):
            return os.path.join(payload, name)
    raise SystemExit("IPA has no Payload/*.app")


def sync_data(documents, game, env_file, env_kvs, overlay):
    if game:
        if not os.path.isfile(os.path.join(game, "Bin64", "Ryse.exe")):
            raise SystemExit(f"no Bin64/Ryse.exe in {game}")
        game_dest = os.path.join(documents, "Ryse")
        print(f"Copying game data {game} -> {game_dest}", flush=True)
        copy_tree(game, game_dest)
    if overlay and os.path.isdir(overlay):
        game_dest = os.path.join(documents, "Ryse")
        print(f"Applying overlay {overlay} -> {game_dest}", flush=True)
        copy_tree(overlay, game_dest, skip_same_size=False)
    env_lines = []
    if env_file:
        with open(env_file) as f:
            env_lines.extend(line.rstrip("\n") for line in f)
    env_lines.extend(env_kvs or [])
    if env_lines:
        userdata = os.path.join(documents, "userdata")
        os.makedirs(userdata, exist_ok=True)
        with open(os.path.join(userdata, "env.txt"), "w") as f:
            f.write("\n".join(env_lines) + "\n")


def current_documents(bundle_id):
    app_dir = os.path.join(MOUNT, "Applications", bundle_id + ".app")
    info = load_plist(os.path.join(app_dir, "LCAppInfo.plist"))
    data_uuid = info.get("LCDataUUID")
    if not data_uuid:
        raise SystemExit(f"{bundle_id} has no LCDataUUID yet; launch it in LiveContainer once first")
    data_dir = os.path.join(MOUNT, "Data", "Application", data_uuid)
    for sub in ("Documents", "Library", "SystemData", "tmp"):
        sub_path = os.path.join(data_dir, sub)
        if not os.path.lexists(sub_path):
            os.makedirs(sub_path, exist_ok=True)
    print(f"{bundle_id} -> container {data_uuid}", flush=True)
    return os.path.join(data_dir, "Documents")


def install(ipa, game, env_file, env_kvs, overlay):
    if not os.path.isfile(ipa):
        raise SystemExit(f"no IPA at {ipa}")
    apps_root = os.path.join(MOUNT, "Applications")
    data_root = os.path.join(MOUNT, "Data", "Application")
    os.makedirs(apps_root, exist_ok=True)
    os.makedirs(data_root, exist_ok=True)

    tmp = tempfile.mkdtemp(prefix="lc_push_")
    try:
        run(["unzip", "-q", "-o", ipa, "-d", tmp])
        src_app = find_app(tmp)
        info = load_plist(os.path.join(src_app, "Info.plist"))
        bundle_id = info.get("CFBundleIdentifier")
        executable = info.get("CFBundleExecutable")
        if not bundle_id or not executable:
            raise SystemExit("IPA Info.plist lacks CFBundleIdentifier/CFBundleExecutable")

        dest_app = os.path.join(apps_root, bundle_id + ".app")
        old_lc_app_info = None
        src_has_icons = any(name.startswith("AppIcon") and name.endswith(".png") for name in os.listdir(src_app))
        if os.path.isdir(dest_app):
            old_info_path = os.path.join(dest_app, "LCAppInfo.plist")
            if os.path.isfile(old_info_path):
                old_lc_app_info = load_plist(old_info_path)
            print(f"Updating existing {bundle_id} bundle in place", flush=True)
            keep = {"LCAppInfo.plist"}
            for name in os.listdir(dest_app):
                if name.startswith("LCAppIcon"):
                    keep.add(name)
            for root_dir, dirs, files in os.walk(src_app):
                rel = os.path.relpath(root_dir, src_app)
                target_dir = dest_app if rel == "." else os.path.join(dest_app, rel)
                os.makedirs(target_dir, exist_ok=True)
                for name in files:
                    copy_file(os.path.join(root_dir, name), os.path.join(target_dir, name))
            for name in os.listdir(dest_app):
                path = os.path.join(dest_app, name)
                if name in keep:
                    continue
                if os.path.isdir(path) and not os.path.isdir(os.path.join(src_app, name)):
                    shutil.rmtree(path)
                elif os.path.isfile(path) and not os.path.exists(os.path.join(src_app, name)):
                    os.unlink(path)
            # LiveContainer caches the home-screen icon in LCAppIcon*.png; refresh it from the new bundle.
            icon_source = os.path.join(src_app, "AppIcon60x60@3x.png")
            if os.path.isfile(icon_source):
                for name in os.listdir(dest_app):
                    if name.startswith("LCAppIcon"):
                        copy_file(icon_source, os.path.join(dest_app, name))
        else:
            staging_app = os.path.join(apps_root, "." + bundle_id + ".app.staging")
            if os.path.isdir(staging_app):
                shutil.rmtree(staging_app)
            print(f"Copying {src_app} -> {dest_app}", flush=True)
            copy_tree(src_app, staging_app)
            if os.path.isdir(dest_app):
                shutil.rmtree(dest_app)
            os.rename(staging_app, dest_app)
        pkg_info = os.path.join(dest_app, "PkgInfo")
        if not os.path.exists(pkg_info):
            with open(pkg_info, "w") as f:
                f.write("APPL????")

        if old_lc_app_info is not None:
            app_info = old_lc_app_info
            if src_has_icons:
                # A color cached from the pre-icon white placeholder makes LiveContainer's banner
                # white text on white; drop it so LiveContainer recomputes the accent color from
                # the refreshed LCAppIcon.
                app_info.pop("cachedColor", None)
                app_info.pop("cachedColorDark", None)
            data_uuid = app_info.get("LCDataUUID")
            print(f"Updating existing guest ({bundle_id}), data container {data_uuid}", flush=True)
        else:
            data_uuid = str(uuid.uuid4()).upper()
            app_info = {
                "LCDataUUID": data_uuid,
                "LCContainers": [{"name": data_uuid, "folderName": data_uuid}],
                "installationDate": datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None),
                "isJITNeeded": False,
                "spoofSDKVersion": 0,
            }
            print(f"New guest {bundle_id}, data container {data_uuid}", flush=True)

        app_info["LCPatchRevision"] = -1
        app_info["isJITNeeded"] = False
        save_plist(os.path.join(dest_app, "LCAppInfo.plist"), app_info)

        data_dir = os.path.join(data_root, data_uuid)
        for sub in ("Documents", "Library", "SystemData", "tmp"):
            sub_path = os.path.join(data_dir, sub)
            if not os.path.lexists(sub_path):
                os.makedirs(sub_path, exist_ok=True)
        container_info_path = os.path.join(data_dir, "LCContainerInfo.plist")
        if not os.path.isfile(container_info_path):
            save_plist(container_info_path, {
                "appIdentifier": bundle_id,
                "name": data_uuid,
                "keychainGroupId": random.randint(0, 120),
                "isolateAppGroup": False,
                "spoofIdentifierForVendor": False,
            })

        documents = os.path.join(data_dir, "Documents")
        sync_data(documents, game, env_file, env_kvs, overlay)

        print(f"Installed {bundle_id} into LiveContainer")
        print(f"  app:       {dest_app}")
        print(f"  documents: {documents}")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("ipa", nargs="?")
    parser.add_argument("--data-only", action="store_true",
                        help="copy game/env into the app's current LiveContainer container")
    parser.add_argument("--livecontainer-bundle", default=LC_BUNDLE,
                        help="LiveContainer host app bundle id (default: $LIVECONTAINER_BUNDLE or %(default)s)")
    parser.add_argument("--bundle-id")
    parser.add_argument("--game", help="game directory copied to Documents/Ryse")
    parser.add_argument("--env", help="file of KEY=VALUE lines copied to Documents/userdata/env.txt")
    parser.add_argument("--env-kv", action="append", default=[])
    parser.add_argument("--overlay",
                        default=os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                                             "resources", "overlays", "Ryse"),
                        help="directory copied over Documents/Ryse after game data (default: %(default)s)")
    args = parser.parse_args()
    if not args.data_only and not args.ipa:
        parser.error("ipa is required unless --data-only is used")
    if args.data_only and not args.bundle_id:
        parser.error("--data-only requires --bundle-id")
    args.livecontainer_bundle = resolve_livecontainer_bundle(args.livecontainer_bundle)
    mount_livecontainer(args.livecontainer_bundle)
    try:
        if args.data_only:
            documents = current_documents(args.bundle_id)
            sync_data(documents, args.game, args.env, args.env_kv, args.overlay)
        else:
            install(args.ipa, args.game, args.env, args.env_kv, args.overlay)
    finally:
        unmount_livecontainer()


if __name__ == "__main__":
    main()
