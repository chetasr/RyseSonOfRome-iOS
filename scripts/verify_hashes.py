#!/usr/bin/env python3
"""Verify the Steam install and unwrapped Ryse.exe against the pinned hashes."""
import argparse
import hashlib
import json
import os
import sys


def sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(4 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main():
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    local_game = os.path.join(root, "local", "game")
    default_game = local_game if os.path.isfile(os.path.join(local_game, "Bin64", "Ryse.exe")) else os.path.join(
        os.path.expanduser("~"), ".steam/debian-installation/steamapps/common/Ryse Son of Rome")
    parser = argparse.ArgumentParser()
    parser.add_argument("--game", default=default_game,
                        help="Ryse install folder containing Bin64/Ryse.exe")
    parser.add_argument("--unwrapped", default=os.path.join(root, "build", "orig", "Ryse.exe"))
    parser.add_argument("--manifest", default=os.path.join(root, "build", "game-manifest.json"))
    args = parser.parse_args()

    with open(args.manifest) as f:
        manifest = json.load(f)
    wrapped_sha = manifest["wrapped_sha256"]
    unwrapped_sha = manifest["unwrapped_sha256"]
    errors = []

    wrapped = os.path.join(args.game, "Bin64", "Ryse.exe")
    if not os.path.isfile(wrapped):
        errors.append(f"missing {wrapped}")
    else:
        got = sha256(wrapped)
        if got not in (wrapped_sha, unwrapped_sha):
            errors.append(f"wrapped Ryse.exe hash {got} (expected {wrapped_sha} or {unwrapped_sha})")

    if not os.path.isfile(args.unwrapped):
        errors.append(f"missing {args.unwrapped} (run scripts/prepare_game.sh)")
    else:
        got = sha256(args.unwrapped)
        if got != unwrapped_sha:
            errors.append(f"unwrapped Ryse.exe hash {got} (expected {unwrapped_sha})")

    for entry in manifest.get("files", []):
        name = os.path.basename(entry["file"])
        path = os.path.join(args.game, "Bin64", name)
        if not os.path.isfile(path):
            errors.append(f"missing {path}")
            continue
        got = sha256(path)
        if got != entry["sha256"]:
            errors.append(f"{name}: hash {got} (expected {entry['sha256']})")

    if errors:
        for error in errors:
            print(f"verify_hashes: {error}", file=sys.stderr)
        return 1
    print(f"verify_hashes: ok ({1 + len(manifest.get('files', []))} files)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
