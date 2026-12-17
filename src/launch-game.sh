#!/bin/sh
# 启动 EasyRPG 游戏 + 游戏内重启守护（长按 Select 约 1 秒重启当前游戏）。
# 由选择器的 launch() 以子进程方式调用，参数 $1 = 游戏路径。
#
# .squashfs/.sqsh 包：游戏本体在只读 squashfs 里。EasyRPG 核心只有当「游戏目录可写」
#   时才把 SaveNN.lsd 写在游戏目录旁；只读时它向上找可写父目录建 <路径>.save，
#   这条路径受中文目录名/挂载层级影响，实测存档失败。
#   故：挂载 squashfs → 找含 RPG_RT.ldb 的目录 → 整个复制到 /data 下纯 ASCII 名的
#   可写缓存目录（ldb 提升到缓存根）→ 把该可写目录传给核心。存档就写在缓存目录里，
#   重启不丢。用源文件 mtime+size 做缓存失效；游戏更新后自动重建。
#   缓存目录长期保留（存档在其中），仅源变化时清空重建。
# 长按 Select 重启：panel-switcher 写标记文件并终止游戏，
# 本脚本在标记存在时用同一路径立刻重新拉起（不回选择器、不回系统前端）。
D=/data/store/apps/easyrpg
CORE=/data/retroarch/cores/easyrpg_libretro.so
CFG=/data/retroarch/retroarch.cfg
GAME=$1
SQMNT=""
RESTART_MARKER=/tmp/easyrpg-restart.request

# 自动封面：系统货架入口（run = launch-game.sh %ROM%）不经过 launch.sh，
# 所以在这里也后台补一次——为缺封面的新游戏生成系统货架图标（幂等，已有秒过）。
# setsid 完全脱离本脚本会话，避免被后面的 setsid retroarch / trap / wait 影响；
# 锁目录防并发、timeout 防卡死、输出丢弃，不阻塞游戏启动。
if [ -f "$D/bin/auto-cover.py" ] && mkdir /tmp/easyrpg-autocover.lock 2>/dev/null; then
    setsid sh -c 'timeout 90 python3 /data/store/apps/easyrpg/bin/auto-cover.py >/dev/null 2>&1; rmdir /tmp/easyrpg-autocover.lock 2>/dev/null' >/dev/null 2>&1 &
fi

# ---- squashfs → 可写缓存目录 ----
unpack_squashfs() {
    g="$1"
    GD=$(dirname "$g")
    # 稳定缓存目录：按游戏全路径 md5 命名（纯 ASCII），放 /data 持久分区
    KEY=$(printf '%s' "$g" | md5sum | cut -c1-12)
    CACHE=/data/roms/easyrpg/.easyrpg-sqcache/$KEY
    STAMPF="$CACHE/.source-stamp"
    STAMP=$(stat -c '%Y-%s' "$g" 2>/dev/null)

    # 缓存有效：根目录有 ldb 且源未变化 → 直接用
    if [ -f "$CACHE/RPG_RT.ldb" ] && [ -f "$STAMPF" ] && [ "$(cat "$STAMPF" 2>/dev/null)" = "$STAMP" ]; then
        GAME="$CACHE"
        return 0
    fi

    # 挂载只读源
    MNT=/data/roms/easyrpg/.mnt/$KEY
    mkdir -p "$MNT" 2>/dev/null || return 1
    mountpoint -q "$MNT" 2>/dev/null && umount "$MNT" 2>/dev/null
    if ! mount -t squashfs -o loop,ro "$g" "$MNT" 2>/dev/null; then
        umount "$MNT" 2>/dev/null
        return 1
    fi

    # 找最浅的 RPG_RT.ldb（用 awk 按路径深度排序，绕开中文字符匹配）
    LDB=$(find "$MNT" -iname 'RPG_RT.ldb' 2>/dev/null | awk -F/ '{print NF, $0}' | sort -n | head -n1 | cut -d' ' -f2-)
    if [ -z "$LDB" ] || [ ! -f "$LDB" ]; then
        umount "$MNT" 2>/dev/null
        return 1
    fi

    # 重建缓存：清旧目录 → 把 ldb 所在目录内容整体复制到 CACHE 根
    TMP="$CACHE.tmp.$$"
    rm -rf "$TMP" "$CACHE" 2>/dev/null
    mkdir -p "$TMP" 2>/dev/null || { umount "$MNT" 2>/dev/null; return 1; }
    cp -a "$(dirname "$LDB")"/. "$TMP"/ 2>/dev/null
    umount "$MNT" 2>/dev/null
    if [ ! -f "$TMP/RPG_RT.ldb" ]; then
        rm -rf "$TMP" 2>/dev/null
        return 1
    fi
    # 前面已 rm -rf "$CACHE"，此处 CACHE 必然不存在，直接 mv 原子改名即可：
    # 既避免二次 cp -a 把整个游戏再复制一遍（大游戏可省数百 MB 的重复写入），
    # 也不会出现"CACHE 已存在时 mv 套一层目录"的问题。
    if ! mv "$TMP" "$CACHE" 2>/dev/null; then
        rm -rf "$TMP" 2>/dev/null
        return 1
    fi
    [ -f "$CACHE/RPG_RT.ldb" ] || { rm -rf "$CACHE"; return 1; }
    printf '%s' "$STAMP" > "$STAMPF" 2>/dev/null
    GAME="$CACHE"
    return 0
}

case "$GAME" in
*.squashfs|*.sqsh|*.SQUASHFS|*.SQSH)
    if ! unpack_squashfs "$GAME"; then
        echo "launch-game: squashfs unpack failed: $GAME" >&2
        exit 1
    fi
    ;;
esac

# squashfs 已在函数内卸载，这里无挂起点需要清理（保留兼容变量）
trap ':' EXIT

# 新装系统里 /data/retroarch/retroarch.cfg 可能还没有（系统模板在 /etc/banana/）。
if [ ! -f "$CFG" ] && [ -f /etc/banana/retroarch.cfg ]; then
    mkdir -p "$(dirname "$CFG")" 2>/dev/null
    cp /etc/banana/retroarch.cfg "$CFG" 2>/dev/null
fi

[ -f "$CORE" ] && [ -f "$CFG" ] || exec /usr/libexec/banana/run-retroarch easyrpg "$GAME"

export HOME=/data/retroarch XDG_CONFIG_HOME=/data/retroarch
FIFO=/tmp/easyrpg-retroarch.cmd
DRV=/tmp/easyrpg-picker-drivers.cfg
# RetroArch 的 built-in 字体没有 CJK 字形，中文设置项会显示成 "?????"。
# BananaOS 的 run-retroarch 会为其他系统注入中文字体，但本脚本直接拉起
# RetroArch，绕开了那段逻辑，因此在这里用 appendconfig 补上（不改持久 cfg，
# 不影响其他机种）。字体缺失时留空，保证游戏仍能启动。
FONT=/usr/share/banana/rnds/fonts/fusion-pixel-12px-proportional-zh_hans.ttf
FONT_LINE=""
if [ -f "$FONT" ]; then
    FONT_LINE="ozone_font = \"$FONT\"\nvideo_font_path = \"$FONT\"\nvideo_font_size = \"24\"\n"
fi
printf 'video_driver = "gl"\naudio_driver = "alsa"\ninput_driver = "udev"\nquit_on_close_content = "true"\nconfig_save_on_exit = "false"\nstdin_cmd_enable = "true"\n%b' "$FONT_LINE" > "$DRV" 2>/dev/null || DRV=""

while :; do
    rm -f "$RESTART_MARKER" 2>/dev/null
    RA_LOG=/tmp/easyrpg-retroarch.log
    : > "$RA_LOG" 2>/dev/null || RA_LOG=/dev/null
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
    sh "$D/bin/panel-switcher.sh" "$GPID" "$RESTART_MARKER" "$FIFO" "$RA_LOG" >/dev/null 2>&1 &
    SPID=$!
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
