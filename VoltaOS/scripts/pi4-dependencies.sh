#!/bin/sh
# Raspberry Pi OS Lite 64-bit, Debian 13 (trixie).
set -eu

. /etc/os-release
if [ "${VERSION_CODENAME:-}" != trixie ] || [ "$(dpkg --print-architecture)" != arm64 ]; then
    printf '%s\n' 'This package list requires Raspberry Pi OS Lite 64-bit based on Debian 13 (trixie).' >&2
    exit 1
fi

case "${1:-}" in
    --packages) ;;
    --spotify-python)
        if ! /usr/bin/python3 -c 'from spotipy.oauth2 import SpotifyOAuth; from spotify_scraper import SpotifyClient'; then
            installer=$(mktemp -d)
            trap 'rm -rf -- "$installer"' EXIT
            /usr/bin/python3 -m venv --system-site-packages "$installer"
            "$installer/bin/python" -m pip install --disable-pip-version-check --user \
                'spotipy>=2.24,<3' 'spotifyscraper>=3.9,<4'
        fi
        /usr/bin/python3 -c 'from spotipy.oauth2 import SpotifyOAuth; from spotify_scraper import SpotifyClient'
        exit
        ;;
    --runtime)
        sudo apt-get update
        sudo apt-get install -y --no-install-recommends \
            cage xwayland libgl1-mesa-dri wireplumber pipewire-pulse pulseaudio-utils \
            alsa-utils mpv python3-mpv python3-mutagen python3-flask python3-requests \
            python3-pil python3-numpy python3-segno python3-dbus-next python3-vobject bluez bluez-obexd \
            fonts-noto-cjk python3-venv easyeffects lsp-plugins-lv2 qt6-virtualkeyboard-plugin
        if ! /usr/bin/python3 -c 'from ytmusicapi import YTMusic; import yt_dlp, yt_dlp_ejs'; then
            installer=$(mktemp -d)
            trap 'rm -rf -- "$installer"' EXIT
            /usr/bin/python3 -m venv "$installer"
            "$installer/bin/pip" install --disable-pip-version-check --no-deps \
                --target "$(/usr/bin/python3 -m site --user-site)" 'ytmusicapi>=1.8,<2'
            "$installer/bin/pip" install --disable-pip-version-check \
                --target "$(/usr/bin/python3 -m site --user-site)" 'yt-dlp[default]'
            /usr/bin/python3 -c 'from ytmusicapi import YTMusic; import yt_dlp, yt_dlp_ejs'
        fi
        preset="${XDG_CONFIG_HOME:-$HOME/.config}/easyeffects/output/AutoCore Flat.json"
        if [ ! -e "$preset" ]; then
            source_dir=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
            gsettings set com.github.wwmm.easyeffects process-all-outputs false
            gsettings set com.github.wwmm.easyeffects process-all-inputs false
            install -Dm644 "$source_dir/packaging/easyeffects/AutoCore Flat.json" "$preset"
        fi
        exit
        ;;
    '') ;;
    *) printf 'Usage: %s [--packages|--runtime|--spotify-python]\n' "$0" >&2; exit 2 ;;
esac

set -- "${1:-}" \
    build-essential cmake ninja-build pkg-config file \
    qt6-base-dev qt6-base-private-dev qt6-declarative-dev qt6-declarative-private-dev \
    qt6-quick3d-dev qt6-webengine-dev \
    qt6-multimedia-dev qt6-websockets-dev qt6-positioning-dev qt6-location-dev \
    qt6-virtualkeyboard-dev qt6-wayland-dev qt6-tools-dev qt6-l10n-tools \
    libqt6opengl6-dev qt6-svg-plugins qt6-wayland \
    libwayland-dev wayland-protocols libx11-dev libxkbcommon-dev libusb-1.0-0-dev \
    libavcodec-dev libavutil-dev libswresample-dev libssl-dev libprotobuf-dev protobuf-compiler \
    qml6-module-qtqml qml6-module-qtqml-models qml6-module-qtqml-workerscript \
    qml6-module-qtquick qml6-module-qtquick-controls qml6-module-qtquick-templates \
    qml6-module-qtquick-layouts qml6-module-qtquick-dialogs qml6-module-qtquick-window \
    qml6-module-qtquick-shapes qml6-module-qtquick-effects \
    qml6-module-qtquick3d qml6-module-qtquick3d-assetutils qml6-module-qtquick3d-helpers \
    qml6-module-qtwebengine qml6-module-qt5compat-graphicaleffects \
    qml6-module-qtwayland-compositor qml6-module-qtquick-virtualkeyboard qt6-virtualkeyboard-plugin \
    qml6-module-qtmultimedia qml6-module-qtwebsockets qml6-module-qtpositioning \
    dbus python3

action=$1
shift
if [ "$action" = --packages ]; then
    printf '%s\n' "$@"
    exit 0
fi

sudo apt-get update
sudo apt-get install -y --no-install-recommends "$@"
