#!/bin/sh
set -eu
state_dir="${XDG_STATE_HOME:-$HOME/.local/state}/autocore"
mkdir -p "$state_dir"
exec 9>"$state_dir/window.lock"
flock -n 9 || exit 0
exec >>"$state_dir/session.log" 2>&1
printf '\n%s AutoCore desktop start\n' "$(date -Iseconds)"
cd "$(dirname "$0")/.."
intro_dir="${XDG_CONFIG_HOME:-$HOME/.config}/autocore"
exec python3 -B -m autocore --fullscreen --settings "$state_dir/ui.ini" --intro "$intro_dir/intro.mp4"
