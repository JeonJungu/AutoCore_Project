#!/bin/sh
set -eu
archive="$1"
release="$2"
case "$release" in
    ''|*[!a-zA-Z0-9._-]*) echo "Invalid release identifier" >&2; exit 2 ;;
esac

install_root="${XDG_DATA_HOME:-$HOME/.local/share}/autocore"
config_root="${XDG_CONFIG_HOME:-$HOME/.config}/autostart"
release_dir="$install_root/releases/$release"
entry="$config_root/autocore.desktop"
if [ -f "$entry" ] && ! grep -qx 'X-AutoCore-Managed=true' "$entry"; then
    echo "An unmanaged AutoCore desktop entry already exists: $entry" >&2
    exit 1
fi
mkdir -p "$install_root/releases" "$config_root"
mkdir "$release_dir"
tar -xzf "$archive" -C "$release_dir"
chmod 755 "$release_dir/tools/start_pi.sh"
cd "$release_dir"
PYTHONDONTWRITEBYTECODE=1 python3 -B -m tools.smoke_ui

link="$install_root/current.$release"
ln -s "$release_dir" "$link"
mv -Tf "$link" "$install_root/current"
tmp_entry="$entry.$release"
cat >"$tmp_entry" <<EOF
[Desktop Entry]
Type=Application
Name=AutoCore
Exec="$install_root/current/tools/start_pi.sh"
Terminal=false
X-AutoCore-Managed=true
EOF
mv -f "$tmp_entry" "$entry"
printf 'Active release: %s\nDesktop autostart: %s\n' "$release_dir" "$entry"
