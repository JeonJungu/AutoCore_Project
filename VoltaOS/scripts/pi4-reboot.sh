#!/bin/sh
# Request a normal reboot from logind through the local kiosk session.
set -eu

id=${1:-}
case "$id" in
    ""|*[!0-9]*) exit 2 ;;
esac

status="${XDG_RUNTIME_DIR:?}/volta-reboot-$id"
umask 077
if /usr/bin/busctl --system --timeout=8 --allow-interactive-authorization=no \
        call org.freedesktop.login1 /org/freedesktop/login1 \
        org.freedesktop.login1.Manager Reboot b false >/dev/null 2>&1; then
    printf 'accepted\n' >"$status"
else
    printf 'failed\n' >"$status"
    exit 1
fi
