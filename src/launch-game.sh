#!/bin/sh
# 启动 EasyRPG 游戏 + 中文面板守护（长按 HOME 呼出）。
# 由选择器的 launch() 以 exec 方式调用，参数 $1 = 游戏路径。
D=/data/store/apps/easyrpg
CORE=/data/retroarch/cores/easyrpg_libretro.so
CFG=/data/retroarch/retroarch.cfg
GAME=$1

[ -f "$CORE" ] && [ -f "$CFG" ] || exec /usr/libexec/banana/run-retroarch easyrpg "$GAME"

export HOME=/data/retroarch XDG_CONFIG_HOME=/data/retroarch
# 防 null 污染复发：显式三驱动（只读追加，不回写主配置）
DRV=/tmp/easyrpg-picker-drivers.cfg
printf 'video_driver = "gl"\naudio_driver = "alsa"\ninput_driver = "udev"\n' > "$DRV" 2>/dev/null || DRV=""

# 后台起游戏，再起面板守护盯着它
if [ -n "$DRV" ]; then
    /usr/bin/retroarch --config "$CFG" --appendconfig "$DRV" -L "$CORE" "$GAME" &
else
    /usr/bin/retroarch --config "$CFG" -L "$CORE" "$GAME" &
fi
GPID=$!
sh "$D/panel-switcher.sh" "$GPID" >/dev/null 2>&1 &
SPID=$!
trap 'kill -TERM $SPID $GPID 2>/dev/null; wait $GPID 2>/dev/null; exit 0' TERM INT HUP
wait $GPID
RC=$?
kill $SPID 2>/dev/null
exit $RC
