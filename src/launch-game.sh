#!/bin/sh
# 启动 EasyRPG 游戏 + 游戏内重启守护（长按 Select 约 1 秒重启当前游戏）。
# 由选择器的 launch() 以子进程方式调用，参数 $1 = 游戏路径。
# .squashfs/.sqsh 包：先挂到临时目录，找 RPG_RT.ldb 再传给核心；结束自动卸载。
# 长按 Select 重启：panel-switcher 写标记文件并终止游戏，
# 本脚本在标记存在时用同一路径立刻重新拉起（不回选择器、不回系统前端）。
D=/data/store/apps/easyrpg
CORE=/data/retroarch/cores/easyrpg_libretro.so
CFG=/data/retroarch/retroarch.cfg
GAME=$1
SQMNT=""
RESTART_MARKER=/tmp/easyrpg-restart.request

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
# 防 null 污染复发：显式三驱动（只读追加，不回写主配置）。
# quit_on_close_content=true：游戏内选“退出”关闭内容后直接退出 RetroArch，
# 回到选择器游戏列表，不停在 RetroArch 前端菜单（主配置里该项为 "0"）。
# stdin 命令（与系统启动器同一接法）：守护从日志发现内容已卸载时往 FIFO
# 发 QUIT 让进程真正退出（单靠上面一项实测只会停在前端菜单）。
# config_save_on_exit=false 防止追加项被写回主配置。
FIFO=/tmp/easyrpg-retroarch.cmd
DRV=/tmp/easyrpg-picker-drivers.cfg
printf 'video_driver = "gl"\naudio_driver = "alsa"\ninput_driver = "udev"\nquit_on_close_content = "true"\nconfig_save_on_exit = "false"\nstdin_cmd_enable = "true"\n' > "$DRV" 2>/dev/null || DRV=""

# 游戏主循环：正常退出直接结束；收到重启标记则立即用同一游戏重新拉起。
# 用 setsid 把 RetroArch 放进它自己的会话/进程组：守护的 SIGTERM 只会命中
# RetroArch 本身，不会误杀 run-store-app 的会话。
while :; do
    rm -f "$RESTART_MARKER" 2>/dev/null
    RA_LOG=/tmp/easyrpg-retroarch.log
    : > "$RA_LOG" 2>/dev/null || RA_LOG=/dev/null
    # FIFO 必须建成功：建失败时把命令直接打到日志并中止本局，而不是
    # 静默降级到 /dev/null 后假装 QUIT 已发送（06 事故：mkfifo 失败导致
    # FIFO=/dev/null，QUIT 消失，菜单残留进程等不到退出）。
    rm -f "$FIFO" 2>/dev/null
    if ! mkfifo -m 600 "$FIFO" 2>/dev/null; then
        echo "launch-game: cannot create FIFO $FIFO, refusing to start without quit channel" >&2
        exit 1
    fi
    exec 3<>"$FIFO"
    if [ -n "$DRV" ]; then
        setsid /usr/bin/retroarch --config "$CFG" --appendconfig "$DRV" --verbose --log-file "$RA_LOG" -L "$CORE" "$GAME" < "$FIFO" &
    else
        setsid /usr/bin/retroarch --config "$CFG" --verbose --log-file "$RA_LOG" -L "$CORE" "$GAME" < "$FIFO" &
    fi
    GPID=$!
    sh "$D/panel-switcher.sh" "$GPID" "$RESTART_MARKER" "$FIFO" "$RA_LOG" >/dev/null 2>&1 &
    SPID=$!
    # 外部信号（系统关应用）时同时收拾游戏和守护，避免残留进程占屏
    trap 'kill -TERM $SPID $GPID 2>/dev/null; wait $GPID 2>/dev/null; exit 0' TERM INT HUP
    wait $GPID
    RC=$?
    kill $SPID 2>/dev/null
    wait $SPID 2>/dev/null
    trap - TERM INT HUP
    exec 3>&- 2>/dev/null; rm -f "$FIFO" 2>/dev/null
    if [ -f "$RESTART_MARKER" ]; then
        rm -f "$RESTART_MARKER" 2>/dev/null
        continue
    fi
    exit $RC
done
