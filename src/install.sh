#!/bin/sh
# One-time / idempotent install: core + native shelf registration.
# All writes stay under DATA (default /data), so nothing touches the OS image.
# The Chinese dual-screen picker remains the app entry; the shelf entry is a
# convenience fallback for BananaOS's native game list.
set -eu
DATA=${DATA:-/data}
D=$DATA/store/apps/easyrpg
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

# The core, its aarch64 runtime libraries (/data/retroarch/lib/) and generated
# covers are installed by bin/owned-files.py, which records the digest of each
# file it actually creates so uninstall only removes files we own and that the
# user has not replaced.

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

# Core + cover art with an ownership ledger (see bin/owned-files.py).
# Only files created by this installer are recorded; the CN wizard's
# .cn-easyrpg marker is cleared because the Store now owns the install.
"$PY" "$D/bin/owned-files.py" install "$DATA" "$D"

# Shelf icon: keep banana-ui's built-in default icon for the EasyRPG system.
# Older releases mapped icons.easyrpg inside the active user theme, so upgrades
# kept showing the old custom icon. Remove that leftover mapping idempotently
# (never touches other apps' mappings or /usr). Game boxart inside the shelf
# is handled separately in roms/easyrpg/media/box.
if [ -f "$D/bin/shelf-icon.py" ]; then
    "$PY" "$D/bin/shelf-icon.py" uninstall >/dev/null 2>&1 || true
fi

# Ask the running frontend to rebuild its merged system list.
if [ -f /run/banana/systems.conf ] && [ -x /usr/libexec/banana/systems-merge ]; then
    /usr/libexec/banana/systems-merge >/dev/null 2>&1 || true
fi

sync
exit 0
