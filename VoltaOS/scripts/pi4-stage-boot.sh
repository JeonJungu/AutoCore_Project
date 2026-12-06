#!/bin/sh
# Prepare reviewable boot files in an output directory.
set -eu
if [ "$#" -ne 1 ]; then
    printf 'Usage: %s output-directory\n' "$0" >&2
    exit 2
fi

boot=/boot/firmware
[ -r "$boot/config.txt" ] && [ -r "$boot/cmdline.txt" ]
umask 077
mkdir -p -- "$1"
output=$(CDPATH= cd -- "$1" && pwd -P)
case "$output/" in
    /boot/*) printf '%s\n' 'Use a working directory outside /boot.' >&2; exit 2 ;;
esac
stage=$(mktemp -d "$output/boot.XXXXXX")

cp "$boot/config.txt" "$stage/config.txt.original"
cp "$boot/cmdline.txt" "$stage/cmdline.txt.original"
cp "$stage/config.txt.original" "$stage/config.txt"
printf '\n[all]\ndisable_splash=1\n' >> "$stage/config.txt"
awk '
    {
        for (i = 1; i <= NF; ++i) {
            if ($i ~ /^console=tty0(,|$)/ || $i ~ /^console=tty1(,|$)/ ||
                $i == "quiet" || $i == "logo.nologo" || $i ~ /^loglevel=/ ||
                $i ~ /^systemd.show_status=/ || $i ~ /^vt.global_cursor_default=/) continue
            printf "%s%s", separator, $i
            separator = " "
        }
    }
    END {
        printf "%squiet logo.nologo loglevel=3 systemd.show_status=false vt.global_cursor_default=0\n", separator
    }
' "$stage/cmdline.txt.original" > "$stage/cmdline.txt"

printf 'Staged boot configuration in %s\n' "$stage"
