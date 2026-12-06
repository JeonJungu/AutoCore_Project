#!/bin/sh
# Launch from the active Pi console or the dedicated Volta systemd service.
set -eu

source_dir=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
binary="$source_dir/build/Release/VoltaOS"
if [ ! -x "$binary" ]; then
    printf 'Build %s first.\n' "$binary" >&2
    exit 1
fi
if [ ! -d "${XDG_RUNTIME_DIR:-}" ]; then
    printf '%s\n' 'VoltaOS requires a login session with an XDG runtime directory.' >&2
    exit 1
fi
if [ -z "${DBUS_SESSION_BUS_ADDRESS:-}" ]; then
    exec dbus-run-session -- sh "$0" "$@"
fi

export VOLTA_DIR="$source_dir"
export VOLTA_OPENGL_ES=1
export QT_QPA_PLATFORM=wayland
export QT_WAYLAND_CLIENT_BUFFER_INTEGRATION=wayland-egl

exec cage -d -m last -- sh -c '
    if command -v easyeffects >/dev/null &&
        [ -r "${XDG_CONFIG_HOME:-$HOME/.config}/easyeffects/output/AutoCore Flat.json" ]; then
        GDK_BACKEND=wayland easyeffects --gapplication-service &
    fi
    exec "$@"
' sh "$binary" "$@"
