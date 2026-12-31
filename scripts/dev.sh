#!/usr/bin/env bash
# Run commands inside the Ryse iOS devcontainer.
#
#   scripts/dev.sh                 interactive shell
#   scripts/dev.sh <command...>    run a command in the container
#   scripts/dev.sh --recreate      recreate the container
#
# Reuses the StateOfDecayiOS toolchain image and its persistent SDK/toolchain
# volume (xtool + Darwin Swift SDK live in sod-ios-home).
set -euo pipefail

root=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
image=${RYSE_DEV_IMAGE:-stateofdecayios-dev}
container=${RYSE_DEV_CONTAINER:-ryse-ios-dev}
home_volume=${RYSE_HOME_VOLUME:-sod-ios-home}
downloads_dir=${RYSE_DOWNLOADS_DIR:-$HOME/Downloads}
game_dir=${RYSE_GAME_DIR:-$HOME/.steam/debian-installation/steamapps/common/Ryse Son of Rome}

recreate=0
if [ "${1:-}" = "--recreate" ]; then
    recreate=1
    shift
fi

if ! docker image inspect "$image" >/dev/null 2>&1; then
    echo "Missing image $image; build it from ../StateOfDecayiOS/.devcontainer first." >&2
    exit 1
fi

if [ "$recreate" = 1 ]; then
    docker rm -f "$container" >/dev/null 2>&1 || true
fi

if ! docker container inspect "$container" >/dev/null 2>&1; then
    mounts=(
        --mount "type=volume,source=$home_volume,target=/root"
        --mount "type=bind,source=$root,target=/workspace"
    )
    if [ -d "$downloads_dir" ]; then
        mounts+=(--mount "type=bind,source=$downloads_dir,target=/downloads,readonly")
    fi
    if [ -d "$game_dir/Bin64" ]; then
        mounts+=(--mount "type=bind,source=$game_dir,target=/workspace/local/game,readonly")
    fi
    if [ -d /dev/bus/usb ]; then
        mounts+=(--mount "type=bind,source=/dev/bus/usb,target=/dev/bus/usb")
    fi
    docker run -d \
        --name "$container" \
        --hostname "$container" \
        --restart unless-stopped \
        --privileged \
        -e START_USBMUXD=1 \
        -w /workspace \
        "${mounts[@]}" \
        "$image" \
        sleep infinity >/dev/null
elif [ "$(docker inspect -f '{{.State.Running}}' "$container" 2>/dev/null || echo false)" != "true" ]; then
    docker start "$container" >/dev/null
fi

usb_env=()
mkdir -p "$root/build"
bridge_socket="$root/build/.usbmuxd.sock"
if [ -S /run/usbmuxd ] && command -v socat >/dev/null 2>&1; then
    if ! pgrep -f -- "UNIX-LISTEN:$bridge_socket" >/dev/null 2>&1; then
        rm -f "$bridge_socket"
        setsid socat "UNIX-LISTEN:$bridge_socket,fork" UNIX-CONNECT:/run/usbmuxd \
            </dev/null >/tmp/ryse-usbmuxd-bridge.log 2>&1 &
        for _ in 1 2 3 4 5 6 7 8 9 10; do
            [ -S "$bridge_socket" ] && break
            sleep 0.1
        done
    fi
    if [ -S "$bridge_socket" ]; then
        usb_env=(-e "USBMUXD_SOCKET_ADDRESS=UNIX:/workspace/build/.usbmuxd.sock")
    fi
fi

if [ "$#" -eq 0 ]; then
    exec docker exec -it ${usb_env[@]+"${usb_env[@]}"} "$container" bash
fi

if [ -t 0 ] && [ -t 1 ]; then
    exec docker exec -it ${usb_env[@]+"${usb_env[@]}"} "$container" "$@"
else
    exec docker exec ${usb_env[@]+"${usb_env[@]}"} "$container" "$@"
fi
