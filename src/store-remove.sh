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

# ---- 清理残留进程/挂载/共享内存 ----
# 卸载时若上一局没退干净：桥接/核心/面板切换器还占着 DRM 与内存，
# 核心 .so 删掉后 RetroArch 仍持着映射继续跑。先清场再动文件。
if command -v pkill >/dev/null 2>&1; then
    pkill -f "easyrpg-ds-bridge" 2>/dev/null || true
    pkill -f "cores/easyrpg_libretro" 2>/dev/null || true
    pkill -f "easyrpg/panel-switcher.sh" 2>/dev/null || true
    pkill -f "easyrpg-restart.request" 2>/dev/null || true
    sleep 1
fi
rm -f /dev/shm/easyrpg-top /dev/shm/easyrpg-menu /dev/shm/easyrpg-app-top \
      /dev/shm/easyrpg-app-bottom /dev/shm/easyrpg-idle.rgba 2>/dev/null || true
if command -v mountpoint >/dev/null 2>&1; then
    for m in "$DATA"/roms/easyrpg/.mnt/*; do
        [ -d "$m" ] || continue
        mountpoint -q "$m" 2>/dev/null && umount "$m" 2>/dev/null || true
    done
fi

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
