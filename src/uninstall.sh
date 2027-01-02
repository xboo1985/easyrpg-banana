#!/bin/sh
# Remove the EasyRPG BananaOS integration. Games, caches and saves under
# /data/roms/easyrpg are deliberately left untouched.
set -u
DATA=${DATA:-/data}
D=$DATA/store/apps/easyrpg
SYS=$DATA/banana/systems.conf
SETCONF=$DATA/banana/settings.conf
TILE=$DATA/store/tiles/EasyRPG.sh
LOG=$DATA/roms/easyrpg-install.log

PY=python3
command -v python3 >/dev/null 2>&1 || PY=python

say() {
    printf '%s\n' "$*"
    mkdir -p "$(dirname "$LOG")" 2>/dev/null || true
    printf '%s\n' "$*" >> "$LOG" 2>/dev/null || true
}

say "卸载 EasyRPG for BananaOS（保留 /roms/easyrpg 下的游戏与存档）"

# 0) 清理残留进程/挂载/共享内存——卸载时若上一局没退干净：桥接/核心/
#    面板切换器还占着 DRM 与内存，核心 .so 删掉后 RetroArch 仍持映射
#    继续跑。先清场再动文件。
say "0) 清理残留 EasyRPG 进程（若有）"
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

say "1) 移除 $SYS 中的 [easyrpg] 段"
if [ -f "$SYS" ]; then
    if [ -f "$D/bin/merge-systems.py" ] && command -v "$PY" >/dev/null 2>&1; then
        res=$("$PY" "$D/bin/merge-systems.py" "$SYS" --remove 2>/dev/null || echo failed)
        say "   [easyrpg] → $res"
    else
        # Fallback when merge-systems.py is missing: write a small remover
        # to a temp file first, so command substitution stays POSIX-clean.
        FALLBACK=$(mktemp) || FALLBACK=/tmp/easyrpg-remove-section.py
        cat > "$FALLBACK" <<'PY'
import os, re, sys
p = sys.argv[1]
try:
    lines = open(p, encoding="utf-8", newline="").readlines()
except FileNotFoundError:
    print("absent")
    sys.exit(0)
sec_re = re.compile(r"^\s*\[\s*([^\]]+?)\s*\]\s*$")
out, current, removed = [], None, False
for line in lines:
    m = sec_re.match(line)
    if m:
        current = m.group(1).strip().lower()
    if current != "easyrpg":
        out.append(line)
    else:
        removed = True
while out and not out[-1].strip():
    out.pop()
if removed:
    tmp = p + ".easyrpgtmp"
    with open(tmp, "w", encoding="utf-8", newline="") as fh:
        fh.writelines(out)
    os.replace(tmp, p)
print("removed" if removed else "absent")
PY
        res=$("$PY" "$FALLBACK" "$SYS" 2>/dev/null || echo failed)
        rm -f "$FALLBACK"
        say "   [easyrpg] → $res"
    fi
fi

say "2) 移除 $SETCONF 中的 core.easyrpg"
if [ -f "$SETCONF" ]; then
    # grep -v returns 1 when no lines remain, so never gate mv on its status.
    grep -v '^[[:space:]]*core\.easyrpg[[:space:]]*=' "$SETCONF" > "$SETCONF.easyrpgtmp" 2>/dev/null || true
    [ -f "$SETCONF.easyrpgtmp" ] && mv -f "$SETCONF.easyrpgtmp" "$SETCONF"
fi

say "3) 还原系统货架图标（主题映射/主题设置）"
if command -v "$PY" >/dev/null 2>&1 && [ -f "$D/bin/shelf-icon.py" ] && [ -f "$SETCONF" ]; then
    "$PY" "$D/bin/shelf-icon.py" uninstall "$SETCONF" || true
fi

say "4) 仅清理有归属记录且内容未变的核心与封面"
# Ownership ledger protects pre-existing, user-replaced and legacy files.
if [ -f "$D/bin/owned-files.py" ] && command -v "$PY" >/dev/null 2>&1; then
    "$PY" "$D/bin/owned-files.py" remove "$DATA" || true
fi

say "5) 删除磁贴与应用本体（完整卸载；游戏与存档保留）"
rm -f "$TILE" \
    "$DATA/store/tiles/media/box/EasyRPG.png" \
    "$DATA/store/tiles/media/label/EasyRPG.png"
# Also clear legacy Ports shortcuts left behind by older (<0.6.3) installs;
# new packages no longer ship any roms/ports entries.
rm -f "$DATA/roms/ports/EasyRPG安装.sh" \
      "$DATA/roms/ports/EasyRPG卸载.sh" \
      "$DATA/roms/ports/EasyRPG测试.sh"
rm -rf "$D"

if [ -f /run/banana/systems.conf ] && [ -x /usr/libexec/banana/systems-merge ]; then
    /usr/libexec/banana/systems-merge >/dev/null 2>&1 || true
fi
sync
say "卸载完成，应用文件已全部移除。重启一次菜单生效；游戏与存档保留。"
