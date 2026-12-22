#!/bin/sh
# Store pre-remove hook (rocknixds-store "pre_remove").
# Undo the native-shelf registration, but leave the app folder itself in place:
# the Store removes it afterwards, keeping the files its "keep" list names.
# Games, saves and caches under /data/roms/easyrpg are deliberately untouched.
set -u
DATA=${DATA:-/data}
D=$DATA/store/apps/easyrpg
SYS=$DATA/banana/systems.conf
SETCONF=$DATA/banana/settings.conf

PY=python3
command -v python3 >/dev/null 2>&1 || PY=python

if [ -f "$SYS" ] && [ -f "$D/bin/merge-systems.py" ] && command -v "$PY" >/dev/null 2>&1; then
    "$PY" "$D/bin/merge-systems.py" "$SYS" --remove >/dev/null 2>&1 || true
fi
if [ -f "$SETCONF" ]; then
    grep -v '^[[:space:]]*core\.easyrpg[[:space:]]*=' "$SETCONF" > "$SETCONF.easyrpgtmp" 2>/dev/null || true
    [ -f "$SETCONF.easyrpgtmp" ] && mv -f "$SETCONF.easyrpgtmp" "$SETCONF"
fi
if [ -f "$D/bin/shelf-icon.py" ] && command -v "$PY" >/dev/null 2>&1; then
    "$PY" "$D/bin/shelf-icon.py" uninstall "$SETCONF" >/dev/null 2>&1 || true
fi

# Remove only core/covers we created and that still match their recorded
# SHA-256; also clear the CN wizard's .cn-easyrpg marker.
if [ -f "$D/bin/owned-files.py" ] && command -v "$PY" >/dev/null 2>&1; then
    "$PY" "$D/bin/owned-files.py" remove "$DATA" || true
fi
if [ -f /run/banana/systems.conf ] && [ -x /usr/libexec/banana/systems-merge ]; then
    /usr/libexec/banana/systems-merge >/dev/null 2>&1 || true
fi
sync
exit 0
