#!/bin/sh
# One-time / idempotent install: core + native shelf registration.
# All writes stay under DATA (default /data), so nothing touches the OS image.
# The Chinese dual-screen picker remains the app entry; the shelf entry is a
# convenience fallback for BananaOS's native game list.
set -eu
DATA=${DATA:-/data}
D=$DATA/store/apps/easyrpg
CORE_DST=$DATA/retroarch/cores/easyrpg_libretro.so
SYS=$DATA/banana/systems.conf
SETCONF=$DATA/banana/settings.conf

PY=python3
command -v python3 >/dev/null 2>&1 || PY=python
command -v "$PY" >/dev/null 2>&1 || {
    echo "缺少 python3，无法安全合并 systems.conf" >&2
    exit 1
}
[ -f "$D/bin/merge-systems.py" ] || {
    echo "缺少 $D/bin/merge-systems.py（请用完整安装包）" >&2
    exit 1
}

mkdir -p "$DATA/retroarch/cores" "$(dirname "$SYS")" "$(dirname "$SETCONF")"

# Fresh BananaOS images ship the RetroArch template in /etc but no user copy;
# launching the core directly needs the user copy. Never edit the system one.
if [ ! -f "$DATA/retroarch/retroarch.cfg" ] && [ -f /etc/banana/retroarch.cfg ]; then
    cp /etc/banana/retroarch.cfg "$DATA/retroarch/retroarch.cfg" 2>/dev/null || true
fi

# Game folders on both cards. Existing uppercase EASYRPG is the same folder.
for base in "$DATA/roms" /run/sd2/Roms; do
    [ -d "$base" ] || continue
    mkdir -p "$base/easyrpg" 2>/dev/null || continue
    d="$base/easyrpg"
    [ -f "$d/README.txt" ] || cat > "$d/README.txt" <<'EOF'
把 RPG Maker 2000/2003 的游戏文件夹（含 RPG_RT.ldb）放进这个目录，
或把游戏打包成 .zip / .squashfs，放进本目录即可。打开 EasyRPG 应用即可游玩。

Put your RM2000/2003 game folders (containing RPG_RT.ldb) here,
or drop .zip / .squashfs packs here. Open the EasyRPG app to play.
EOF
done

if [ ! -f "$CORE_DST" ] && [ -f "$D/runtime/easyrpg_libretro.so" ]; then
    cp "$D/runtime/easyrpg_libretro.so" "$CORE_DST"
fi

# Keep one pristine copy of the user's file before our first modification.
touch "$SYS"
if [ ! -f "$SYS.before-easyrpg" ]; then
    cp -f "$SYS" "$SYS.before-easyrpg"
fi

# Replace the whole [easyrpg] block; older stale keys cannot linger.
"$PY" "$D/bin/merge-systems.py" "$SYS" --install

# The native shelf fallback uses run-retroarch <short core name>.
grep -v '^[[:space:]]*core\.easyrpg[[:space:]]*=' "$SETCONF" > "$SETCONF.easyrpgtmp" 2>/dev/null || true
printf 'core.easyrpg = easyrpg\n' >> "$SETCONF.easyrpgtmp"
mv -f "$SETCONF.easyrpgtmp" "$SETCONF"

# Cover art: the shelf (banana-ui) shows roms/easyrpg/media/box/<stem>.png.
# Ship covers made from each game's own title screen (or a text fallback).
# Only install a cover when its game is actually present, and never overwrite
# one the user already has, so custom art survives a reinstall.
"$PY" - "$D/covers" "$DATA/roms/easyrpg" <<'PY'
import os, shutil, sys
src, roms = sys.argv[1], sys.argv[2]
manifest = os.path.join(src, "manifest.txt")
if not os.path.isfile(manifest) or not os.path.isdir(roms):
    sys.exit(0)
# names of the game files present (without extension), lowercased
games = set()
for n in os.listdir(roms):
    low = n.lower()
    for ext in (".squashfs", ".sqsh", ".zip", ".lzh", ".ldb"):
        if low.endswith(ext):
            games.add(n[:-len(ext)].lower())
            break
box = os.path.join(roms, "media", "box")
added = 0
try:
    names = [l.strip() for l in open(manifest, encoding="utf-8") if l.strip()]
except OSError:
    names = []
for fn in names:
    stem = fn[:-4] if fn.lower().endswith(".png") else fn
    if stem.lower() not in games:
        continue
    srcp = os.path.join(src, fn)
    if not os.path.isfile(srcp):
        continue
    try:
        os.makedirs(box, exist_ok=True)
    except OSError:
        break
    dstp = os.path.join(box, fn)
    if os.path.exists(dstp):
        continue
    try:
        shutil.copyfile(srcp, dstp)
        added += 1
    except OSError:
        pass
if added:
    print("installed %d game covers" % added)
PY

# Shelf icon: banana-ui maps system icons from the active theme's json. Built-in
# dark/light have no json, so shelf-icon.py creates a minimal user theme that
# keeps the same look and adds our icon, remembering the previous theme so the
# uninstaller can restore it. Custom themes just get the icon mapping added.
if [ -f "$D/bin/shelf-icon.py" ]; then
    "$PY" "$D/bin/shelf-icon.py" install "$SETCONF" || true
fi

# Ask the running frontend to rebuild its merged system list.
if [ -f /run/banana/systems.conf ] && [ -x /usr/libexec/banana/systems-merge ]; then
    /usr/libexec/banana/systems-merge >/dev/null 2>&1 || true
fi

sync
exit 0
