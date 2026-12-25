#!/bin/sh
# EasyRPG 商店应用启动器（在 run-store-app 的会话里运行）：
# 装核心/注册系统后打开选择器；选择器里按 Y → 开中文设置面板，
# 面板关闭后自动回到选择器（不碰 RetroArch 英文菜单）。
D=/data/store/apps/easyrpg
# Normal launch: skip the idempotent installer when core, user RetroArch cfg
# and system registration are already in place (saves ~1 s on every app open).
# Store install / upgrade / missing-core recovery still runs install.sh.
if [ ! -f /data/retroarch/cores/easyrpg_libretro.so ] || \
   [ ! -f /data/retroarch/retroarch.cfg ] || \
   ! grep -q '^\[easyrpg\]' /data/banana/systems.conf 2>/dev/null; then
    [ -f "$D/install.sh" ] && sh "$D/install.sh" >/dev/null 2>&1
fi

# 自动封面：后台为缺封面的新游戏生成系统货架图标（幂等，已有封面秒过）。
# 用户往 roms/easyrpg 放进新游戏后，下次打开本应用即自动生成封面。
# 用锁目录防并发、timeout 防卡死、输出丢弃，不阻塞选择器启动。
if [ -f "$D/bin/auto-cover.py" ] && mkdir /tmp/easyrpg-autocover.lock 2>/dev/null; then
    (
        timeout 90 python3 "$D/bin/auto-cover.py" >/dev/null 2>&1
        rmdir /tmp/easyrpg-autocover.lock 2>/dev/null
    ) &
fi

if [ "$#" -gt 0 ]; then
    exec python3 "$D/easyrpg-picker.py" "$@"
fi
while true; do
    python3 "$D/easyrpg-picker.py"
    rc=$?
    [ "$rc" = 42 ] || exit "$rc"
    [ -f "$D/easyrpg-menu.py" ] && python3 "$D/easyrpg-menu.py"
done
