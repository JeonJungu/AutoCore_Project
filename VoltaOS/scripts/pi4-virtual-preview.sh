#!/bin/sh
# Run a single VoltaOS view on a virtual 1920x720 output without touching HDMI.
set -eu

if [ "$#" -lt 1 ] || [ "$#" -gt 2 ]; then
    printf 'Usage: %s output-directory [app[:page]]\n' "$0" >&2
    exit 2
fi

source_dir=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
binary="$source_dir/build/Release/VoltaOS"
if [ ! -x "$binary" ]; then
    printf 'Build %s first.\n' "$binary" >&2
    exit 1
fi
if ! command -v weston >/dev/null; then
    printf '%s\n' 'The virtual preview requires Weston.' >&2
    exit 1
fi
if [ -z "${DBUS_SESSION_BUS_ADDRESS:-}" ]; then
    exec dbus-run-session -- sh "$0" "$@"
fi

umask 077
mkdir -p -- "$1"
output_dir=$(CDPATH= cd -- "$1" && pwd)
run_dir=$(mktemp -d "$output_dir/run.XXXXXX")
mkdir -m 700 "$run_dir/runtime" "$run_dir/config" "$run_dir/project"
mkdir "$run_dir/project/data"
for entry in assets services scripts third_party; do
    ln -s "$source_dir/$entry" "$run_dir/project/$entry"
done
printf '1\n' > "$run_dir/project/data/setup_done"

export XDG_RUNTIME_DIR="$run_dir/runtime"
export XDG_CONFIG_HOME="$run_dir/config"
export WAYLAND_DISPLAY=volta-preview
export QT_QPA_PLATFORM=wayland
export QT_WAYLAND_CLIENT_BUFFER_INTEGRATION=wayland-egl
export QT_MESSAGE_PATTERN='[%{time process}] %{message}'
export VOLTA_OPENGL_ES=1
export VOLTA_DIR="$run_dir/project"
export VOLTA_DEBUG=1
export VOLTA_OPEN="${2:-}"
export VOLTA_SHOT="$run_dir/screen.png:45000"

weston --backend=headless-backend.so --shell=kiosk-shell.so --no-config \
    --socket="$WAYLAND_DISPLAY" --width=1920 --height=720 --use-gl \
    > "$run_dir/weston.log" 2>&1 &
compositor=$!
trap 'kill "$compositor" 2>/dev/null || true; wait "$compositor" 2>/dev/null || true' EXIT
trap 'exit 130' INT TERM

attempt=0
while [ ! -S "$XDG_RUNTIME_DIR/$WAYLAND_DISPLAY" ]; do
    attempt=$((attempt + 1))
    if [ "$attempt" -ge 30 ] || ! kill -0 "$compositor" 2>/dev/null; then
        tail -30 "$run_dir/weston.log" >&2
        exit 1
    fi
    sleep 1
done

printf 'Preview logs: %s\n' "$run_dir"
result=0
timeout -k 5s 80s "$binary" > "$run_dir/volta.log" 2>&1 || result=$?
if [ "$result" -ne 0 ] && [ "$result" -ne 124 ]; then
    tail -35 "$run_dir/volta.log" >&2
    exit "$result"
fi
grep -m 1 'FIRST FRAME shown' "$run_dir/volta.log"
grep -m 1 'logical window 1920x720' "$run_dir/volta.log"
if [ -n "$VOLTA_OPEN" ]; then
    app=${VOLTA_OPEN%%:*}
    grep -m 1 -F "[APP] $app" "$run_dir/volta.log"
fi
test -s "$run_dir/screen.png"
file "$run_dir/screen.png"
