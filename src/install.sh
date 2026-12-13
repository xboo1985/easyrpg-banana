#!/bin/sh
# 一次性安装/注册（幂等）：核心就位 + 在用户配置里追加 [easyrpg] 系统段。
# 核心已在 /data/retroarch/cores 时跳过；系统段已存在时不重复添加。
set -eu
D=/data/store/apps/easyrpg
CORE_DST=/data/retroarch/cores/easyrpg_libretro.so
mkdir -p /data/retroarch/cores /data/roms/EASYRPG
if [ ! -f "$CORE_DST" ] && [ -f "$D/runtime/easyrpg_libretro.so" ]; then
    cp "$D/runtime/easyrpg_libretro.so" "$CORE_DST"
fi
SYS=/data/banana/systems.conf
mkdir -p "$(dirname "$SYS")"
touch "$SYS"
if ! grep -qi '^\[easyrpg\]' "$SYS"; then
    {
        echo ''
        echo '[easyrpg]'
        echo 'name = EasyRPG (RPG Maker 2000/2003)'
        echo 'maker = EasyRPG'
        echo 'ext = ldb zip lzh easyrpg'
        echo 'run = /usr/libexec/banana/run-retroarch easyrpg %ROM%'
        echo 'perf = balanced'
    } >> "$SYS"
fi
# 让正在运行的前端立刻重读系统列表：删除合并缓存由 systems-merge 在前端下次启动时重建；
# 若前端支持热重扫，文件变化事件会自动触发（实测 tiles 目录有变化事件，系统列表同理）。
[ -f /run/banana/systems.conf ] && /usr/libexec/banana/systems-merge >/dev/null 2>&1 || true
exit 0
