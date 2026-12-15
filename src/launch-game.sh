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
# 实测该项单独不足以让进程退出（只关内容、停菜单），故再打开网络命令
# 端口，由 panel-switcher 查询 CONTENTLESS 后发 QUIT 兜底退出（见守护）。
# config_save_on_exit=false 防止追加项被写回主配置。
RA_CMD_PORT=55455
DRV=/tmp/easyrpg-picker-drivers.cfg
printf 'video_driver = "gl"\naudio_driver = "alsa"\ninput_driver = "udev"\nquit_on_close_content = "true"\nconfig_save_on_exit = "false"\nnetwork_cmd_enable = "true"\nnetwork_cmd_port = "%s"\n' "$RA_CMD_PORT" > "$DRV" 2>/dev/null || DRV=""

# 游戏主循环：正常退出直接结束；收到重启标记则立即用同一游戏重新拉起。
# 走系统启动器 run-retroarch easyrpg（与 GBA 等系统同一条路）：它负责
# 屏幕租约/单屏、stdin 命令通道和退出收尾。直启 /usr/bin/retroarch 在这台
# 机器上会 KMS 模式切换失败（Error when switching mode）直接闪退，已弃用。
# 启动器内部以 setsid 的会话等待 RetroArch 退出，守护的 SIGTERM 只需命中
# 游戏进程组，不会误杀 run-store-app 的会话。
export BANANA_SYSTEM=${BANANA_SYSTEM:-easyrpg}
while :; do
    rm -f "$RESTART_MARKER" 2>/dev/null
    setsid /usr/libexec/banana/run-retroarch easyrpg "$GAME" &
    GPID=$!
    sh "$D/panel-switcher.sh" "$GPID" "$RESTART_MARKER" "$RA_CMD_PORT" >/dev/null 2>&1 &
    SPID=$!
    # 外部信号（系统关应用）时同时收拾游戏和守护，避免残留进程占屏
    trap 'kill -TERM $SPID $GPID 2>/dev/null; wait $GPID 2>/dev/null; exit 0' TERM INT HUP
    wait $GPID
    RC=$?
    kill $SPID 2>/dev/null
    wait $SPID 2>/dev/null
    trap - TERM INT HUP
    if [ -f "$RESTART_MARKER" ]; then
        rm -f "$RESTART_MARKER" 2>/dev/null
        continue
    fi
    exit $RC
done
