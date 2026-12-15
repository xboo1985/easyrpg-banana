#!/bin/sh
# 启动 EasyRPG 游戏 + 游戏内退出守护（长按 Select 倒计时退回主菜单）。
# 由选择器的 launch() 以 exec 方式调用，参数 $1 = 游戏路径。
# .squashfs/.sqsh 包：先挂到临时目录，找 RPG_RT.ldb 再传给核心；结束自动卸载。
D=/data/store/apps/easyrpg
CORE=/data/retroarch/cores/easyrpg_libretro.so
CFG=/data/retroarch/retroarch.cfg
GAME=$1
SQMNT=""

case "$GAME" in
*.squashfs|*.sqsh|*.SQUASHFS|*.SQSH)
    SQMNT=/tmp/easyrpg-sq/$(basename "$GAME")
    mkdir -p "$SQMNT" 2>/dev/null
    if mount -t squashfs -o loop,ro "$GAME" "$SQMNT" 2>/dev/null; then
        LDB=$(find "$SQMNT" -maxdepth 2 -iname 'RPG_RT.ldb' 2>/dev/null | head -n1)
        if [ -n "$LDB" ]; then
            GAME=$LDB
        else
            umount "$SQMNT" 2>/dev/null; SQMNT=""
        fi
    else
        SQMNT=""
    fi
    ;;
esac

cleanup_sq() { [ -n "$SQMNT" ] && umount "$SQMNT" 2>/dev/null; }
trap cleanup_sq EXIT

[ -f "$CORE" ] && [ -f "$CFG" ] || exec /usr/libexec/banana/run-retroarch easyrpg "$GAME"

export HOME=/data/retroarch XDG_CONFIG_HOME=/data/retroarch
# 防 null 污染复发：显式三驱动（只读追加，不回写主配置）
DRV=/tmp/easyrpg-picker-drivers.cfg
printf 'video_driver = "gl"\naudio_driver = "alsa"\ninput_driver = "udev"\n' > "$DRV" 2>/dev/null || DRV=""

# 后台起游戏，再起面板守护盯着它。
# 用 setsid 把 RetroArch 放进它自己的会话/进程组：panel-switcher 的
# killpg(GPID) 只会命中 RetroArch 本身，不会误杀 run-store-app 的会话
# （旧写法下二者同组，SIGTERM 会把整个商店应用会话一起带走，
#  表现为"长按 Select 回到主页后游戏退出"）。
if [ -n "$DRV" ]; then
    setsid /usr/bin/retroarch --config "$CFG" --appendconfig "$DRV" -L "$CORE" "$GAME" &
else
    setsid /usr/bin/retroarch --config "$CFG" -L "$CORE" "$GAME" &
fi
GPID=$!
sh "$D/panel-switcher.sh" "$GPID" >/dev/null 2>&1 &
SPID=$!
trap 'kill -TERM $SPID $GPID 2>/dev/null; wait $GPID 2>/dev/null; exit 0' TERM INT HUP
wait $GPID
RC=$?
kill $SPID 2>/dev/null
exit $RC
