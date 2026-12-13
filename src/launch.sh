#!/bin/sh
# EasyRPG 商店应用启动器（在 run-store-app 的会话里运行）：
# 装核心/注册系统后打开选择器；选择器里按 Y → 开中文设置面板，
# 面板关闭后自动回到选择器（不碰 RetroArch 英文菜单）。
D=/data/store/apps/easyrpg
[ -f "$D/install.sh" ] && sh "$D/install.sh" >/dev/null 2>&1
if [ "$#" -gt 0 ]; then
    exec python3 "$D/easyrpg-picker.py" "$@"
fi
while true; do
    python3 "$D/easyrpg-picker.py"
    rc=$?
    [ "$rc" = 42 ] || exit "$rc"
    [ -f "$D/easyrpg-menu.py" ] && python3 "$D/easyrpg-menu.py"
done
