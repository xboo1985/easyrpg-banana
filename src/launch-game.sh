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
# 退出状态提示：写这个文件，选择器下次打开时在底栏显示一次并清除。
# 仅用于「非正常退出」的可诊断提示，不影响正常启动/重启流程。
STATUS_FILE=/data/roms/easyrpg/.easyrpg-exit.status

# 清掉上次残留的提示（每次启动都是从干净状态开始）
rm -f "$STATUS_FILE" 2>/dev/null

# 崩溃日志：持久化、滚动保留最近 50 条，纯事件驱动（只在崩溃时追加，
# 无周期采样）。RA_LOG 每局都会清空重写，这里负责留下历史现场。
CRASH_LOG=/data/roms/easyrpg/crash.log
append_crash_log() {
    mkdir -p "$(dirname "$CRASH_LOG")" 2>/dev/null || return 0
    {
        printf '==== %s rc=%s game=%s ====\n' \
            "$(date '+%Y-%m-%d %H:%M:%S' 2>/dev/null || echo unknown)" "$1" "$GAME"
        tail -n 30 "$RA_LOG" 2>/dev/null
        printf '\n'
    } >> "$CRASH_LOG" 2>/dev/null || return 0
    # 超过 50 条时裁掉最旧的，避免无限膨胀
    if command -v awk >/dev/null 2>&1; then
        START=$(awk '/^==== /{c++; ln[c]=NR} END{if(c>50) print ln[c-50]; else print 0}' "$CRASH_LOG" 2>/dev/null)
        if [ "${START:-0}" -gt 0 ]; then
            tail -n +"$START" "$CRASH_LOG" > "$CRASH_LOG.tmp" 2>/dev/null \
                && mv -f "$CRASH_LOG.tmp" "$CRASH_LOG" 2>/dev/null
            rm -f "$CRASH_LOG.tmp" 2>/dev/null
        fi
    fi
}

# ---- 单实例守护 ----
# 上一次会话没退干净的 RetroArch/桥接（例如从系统货架原生启动后按 Home 换游戏）
# 会和本次实例同时运行：双核心 + 双桥接在 1GB 内存机型上必然 OOM 死机
# （2026-12-31 实测：game.log 出现 Killed，整机假死）。启动前一律清场——
# 任何残留进程都不属于本次会话，杀掉不影响正常使用。
if command -v pkill >/dev/null 2>&1; then
    pkill -f "easyrpg-ds-bridge" 2>/dev/null || true
    pkill -f "cores/easyrpg_libretro" 2>/dev/null || true
    pkill -f "easyrpg/panel-switcher.sh" 2>/dev/null || true
    pkill -f "easyrpg-restart.request" 2>/dev/null || true
    sleep 1
fi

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

# ---- zip → 可写缓存目录 ----
# 0.8.0 的 RetroArch 下 core 无法可靠地从 zip 里定位嵌套目录的 RPG_RT.ldb
# （日志：跳过游戏加载/实现将自行加载，随后停在前端菜单）。先解包、
# 把 ldb 提升到缓存根，再把目录传给 core，加载稳定且存档落在可写区。
unpack_zip() {
    g="$1"
    KEY=$(printf '%s' "$g" | md5sum | cut -c1-12)
    CACHE=/data/roms/easyrpg/.easyrpg-zipcache/$KEY
    STAMPF="$CACHE/.source-stamp"
    STAMP=$(stat -c '%Y-%s' "$g" 2>/dev/null)

    if [ -f "$CACHE/RPG_RT.ldb" ] && [ -f "$STAMPF" ] && [ "$(cat "$STAMPF" 2>/dev/null)" = "$STAMP" ]; then
        GAME="$CACHE"
        return 0
    fi
    mkdir -p "$CACHE" 2>/dev/null || return 1
    printf '解包游戏，请稍候…\n' > "$D/bin/.unpack.status" 2>/dev/null
    if ! python3 "$D/bin/unpack-zip.py" "$g" "$CACHE"; then
        return 1
    fi
    printf '%s' "$STAMP" > "$STAMPF" 2>/dev/null
    rm -f "$D/bin/.unpack.status" 2>/dev/null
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
*.zip|*.ZIP)
    if ! unpack_zip "$GAME"; then
        echo "launch-game: zip unpack failed: $GAME" >&2
        exit 1
    fi
    ;;
# .lzh / 裸游戏文件夹由 core 自行处理，原样传入。
esac

# ---- 告诉 core 游戏目录在哪（0.8.0+ 的关键修复）----
# 新版 RetroArch 对 EasyRPG core 走「跳过游戏加载，实现将自行加载」
# （日志：SET_SUPPORT_NO_GAME: no / 跳过游戏加载）。core 不从命令行参数拿
# 游戏路径，而是读环境变量 RPG_GAME_PATH 定位含 RPG_RT.ldb 的目录；缺失时
# core 报「没有游戏，启动虚拟核心」并 SHUTDOWN 退回前端菜单——看起来就是
# 「进游戏进了模拟器」。这里显式导出，覆盖裸 ldb 路径与解包后的缓存目录。
case "$GAME" in
*.ldb|*.LDB) GAME_DIR=$(dirname "$GAME") ;;
*)           GAME_DIR="$GAME" ;;
esac
[ -d "$GAME_DIR" ] || GAME_DIR=$(dirname "$GAME")
if [ -f "$GAME_DIR/RPG_RT.ldb" ]; then
    export RPG_GAME_PATH="$GAME_DIR"
fi

# squashfs 已在函数内卸载，这里无挂起点需要清理（保留兼容变量）
trap ':' EXIT

# 新装系统里 /data/retroarch/retroarch.cfg 可能还没有（系统模板在 /etc/banana/）。
if [ ! -f "$CFG" ] && [ -f /etc/banana/retroarch.cfg ]; then
    mkdir -p "$(dirname "$CFG")" 2>/dev/null
    cp /etc/banana/retroarch.cfg "$CFG" 2>/dev/null
fi

# core 必须「存在 + 非空 + 可读」才直接用；否则给出明确提示再走系统回退，
# 避免 core 被系统更新覆盖成空文件/损坏时 RetroArch 静默失败、玩家摸不着头脑。
if [ ! -s "$CORE" ] || [ ! -r "$CORE" ] || [ ! -f "$CFG" ]; then
    printf 'core_unavailable\n%s\n' "$CORE" > "$STATUS_FILE" 2>/dev/null
    exec /usr/libexec/banana/run-retroarch easyrpg "$GAME"
fi

export HOME=/data/retroarch XDG_CONFIG_HOME=/data/retroarch
# v0.8.0 双屏核心为动态链接，运行库由安装器放在 /data/retroarch/lib（受 SHA-256
# 归属台账保护）；显式导出库路径，确保 RetroArch 在任意入口（商店游戏面板、
# 系统原生货架）都能加载核心。
# BANANA_DUALSCREEN=1 启用 /dev/shm/easyrpg-menu：核心把 RPG Maker 菜单/战斗信息
# 发布到该共享内存，并从中读取触摸坐标。
export LD_LIBRARY_PATH="/data/retroarch/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
export BANANA_DUALSCREEN=1

# 纯 app 双屏桥接（参考 PocketMZ：不修改系统前端、不刷系统分区）：
# bin/easyrpg-ds-bridge 在游戏启动时取得 DRM master，独占管理两块屏：
# 上屏 DSI-2 绘制 /dev/shm/easyrpg-top 的游戏帧，下屏 DSI-1 绘制
# /dev/shm/easyrpg-menu 的 RPG Maker 菜单帧，并直读 GT911 触摸写回 SHM。
# RetroArch 配 video_driver="null" 只跑核心与音频，不再访问 DRM/GBM，
# 避免两个进程同时操作 card0 导致二级菜单打开时崩溃（这就是此前按 B
# 「游戏退出」的真正原因）。若系统前端已主动提供 lease（打了双屏补丁的
# banana-ui），直接沿用，不重复抢 master。
BRIDGE=$D/bin/easyrpg-ds-bridge
LEASE_SHIM=/usr/lib/banana/banana-leaseshim.so
LEASE_MONITOR=""
if [ -n "${BANANA_DRM_LEASE_FD:-}" ] && [ -f "$LEASE_SHIM" ]; then
    export LD_PRELOAD="${LD_PRELOAD:+$LD_PRELOAD }$LEASE_SHIM"
    LEASE_MONITOR=1
elif [ -x "$BRIDGE" ]; then
    LEASE_MONITOR=1
    BRIDGE_MODE=1
    # 清掉系统级单屏熄屏标记并点亮两屏背光（同 PocketMZ 的做法），
    # 保证下屏菜单全程可见，退出后由系统前端接管恢复。
    rm -f /run/banana/panel-off 2>/dev/null
    _ds_bl_path() {
        _ph=$(od -An -tx1 "/proc/device-tree/dsi@$1/panel@0/backlight" 2>/dev/null | tr -d ' \n')
        [ -n "$_ph" ] || return 0
        for _b in /proc/device-tree/backlight*; do
            [ "$(od -An -tx1 "$_b/phandle" 2>/dev/null | tr -d ' \n')" = "$_ph" ] && {
                printf '/sys/class/backlight/%s/bl_power\n' "${_b##*/}"; return 0;
            }
        done
    }
    for _dsi in fe060000 fe070000; do
        _bl=$(_ds_bl_path "$_dsi")
        [ -n "$_bl" ] && [ -w "$_bl" ] && echo 0 > "$_bl" 2>/dev/null
    done
fi

# P1 逐游戏 profile：读 assets/gameprofiles.json，生成/清理下屏加载期闲置
# 封面卡（/dev/shm/easyrpg-idle.rgba，ds_bridge 在核心出帧前显示），并在
# 情报条被逐款关闭时导出 BANANA_DS_INFO=0（双屏核心读取）。任何失败都不
# 阻塞启动。
eval "$(python3 "$D/bin/game-profile.py" "$GAME" "$D" 2>/dev/null)" || true

FIFO=/tmp/easyrpg-retroarch.cmd
# 0.8.0 的系统主配置把 quit_on_close_content 设回 "0"，而且新增了
# /data/retroarch/config/<core>/ 按核心配置目录；用 --appendconfig 临时覆盖
# 键不再可靠（按核心配置/主配置的优先级会盖回来），结果游戏内容关闭后
# RetroArch 停在 Ozone 前端菜单，看起来就是“进游戏进了模拟器”。
# 因此这里从主配置复制出一份完整 cfg，直接改键值后用 --config 传入：
# 优先级最高、确定生效，且不改动系统主配置本身。
DRV=/data/roms/easyrpg/.easyrpg-ra.cfg
FONT=/usr/share/banana/rnds/fonts/fusion-pixel-12px-proportional-zh_hans.ttf
python3 - "$CFG" "$DRV" "$FONT" "$LEASE_MONITOR" "${BRIDGE_MODE:-0}" <<'PYEOF' 2>/dev/null || DRV=""
import sys, re
src, dst, font, lease_mon, bridge_mode = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5]
try:
    lines = open(src, encoding="utf-8", errors="replace").read().splitlines()
except Exception:
    lines = []
want = {
    "quit_on_close_content": '"true"',
    "config_save_on_exit": '"false"',
    "stdin_cmd_enable": '"true"',
    "menu_show_load_content": '"false"',
    # App bridge owns both panels: RetroArch must not touch DRM/GBM at all.
    "video_driver": '"null"' if bridge_mode == "1" else '"gl"',
    "audio_driver": '"alsa"',
    "input_driver": '"udev"',
}
# 有租借时 lease 内只有上屏一个连接器（monitor 1）；无租借时 card0 的
# monitor 2 = 上屏 DSI-2、monitor 1 = 下屏 DSI-1，保底固定上屏。
want["video_monitor_index"] = '"1"' if lease_mon == "1" else '"2"'
# 按 RG DS (640x480) / RG DS Plus (1024x768) 的实际面板分辨率铺满显示，
# 与下屏 SHM 菜单的铺满缩放保持一致；关闭平滑以保持 320x240 点阵清晰。
want["aspect_ratio_index"] = '"0"'
want["video_scale_integer"] = '"false"'
want["video_smooth"] = '"false"'
want["video_aspect_ratio"] = '"1.333300"'
if font:
    want["ozone_font"] = '"%s"' % font
    want["video_font_path"] = '"%s"' % font
    want["video_font_size"] = '"24"'
seen, out = set(), []
for ln in lines:
    m = re.match(r"\s*([A-Za-z0-9_]+)\s*=", ln)
    if m and m.group(1) in want:
        out.append("%s = %s" % (m.group(1), want[m.group(1)]))
        seen.add(m.group(1))
    else:
        out.append(ln)
for k, v in want.items():
    if k not in seen:
        out.append("%s = %s" % (k, v))
open(dst, "w", encoding="utf-8").write("\n".join(out) + "\n")
PYEOF

while :; do
    rm -f "$RESTART_MARKER" 2>/dev/null
    # 日志写到 /data（SFTP 可读），便于核对加载/卸载信号；守护也从这里读。
    RA_LOG=/data/roms/easyrpg/.easyrpg-retroarch.log
    : > "$RA_LOG" 2>/dev/null || RA_LOG=/dev/null
    # 游戏面板模式下 banana-ui 已提供命令管道，RetroArch 直接接它；
    # 否则自建 FIFO，保证 stdin 不会读到 EOF。
    if [ -n "${BANANA_RA_CMD:-}" ] && [ -p "$BANANA_RA_CMD" ]; then
        RA_STDIN="$BANANA_RA_CMD"
        FIFO=""
    else
        RA_STDIN="$FIFO"
        rm -f "$FIFO" 2>/dev/null
        if ! mkfifo -m 600 "$FIFO" 2>/dev/null; then
            echo "launch-game: cannot create FIFO $FIFO, refusing to start without quit channel" >&2
            exit 1
        fi
        exec 3<>"$FIFO"
    fi
    # DRV 是从主配置派生出的完整 cfg（关键键已改），直接用 --config 传入。
    # 失败才回退到主配置，保证任何情况下都能起游戏。
    # 纯 app 桥接模式：优先由 bin/easyrpg-ds-bridge 拉起 RetroArch；
    # 桥接不可用时直接启动（无下屏菜单，游戏仍保底在上屏）。
    set -- --config "${DRV:-$CFG}" --verbose --log-file "$RA_LOG" -L "$CORE" "$GAME"
    USE_BRIDGE=0
    if [ -z "${BANANA_DRM_LEASE_FD:-}" ] && [ -x "$BRIDGE" ]; then
        USE_BRIDGE=1
    fi
    if [ "$USE_BRIDGE" = 1 ]; then
        setsid "$BRIDGE" /usr/bin/retroarch "$@" < "$RA_STDIN" &
    else
        setsid /usr/bin/retroarch "$@" < "$RA_STDIN" &
    fi
    GPID=$!
    sh "$D/bin/panel-switcher.sh" "$GPID" "$RESTART_MARKER" "${FIFO:-/dev/null}" "$RA_LOG" >/dev/null 2>&1 &
    SPID=$!
    trap 'kill -TERM $SPID $GPID 2>/dev/null; wait $GPID 2>/dev/null; exit 0' TERM INT HUP
    wait $GPID
    RC=$?
    kill $SPID 2>/dev/null
    wait $SPID 2>/dev/null
    trap - TERM INT HUP
    exec 3>&- 2>/dev/null
    [ -n "$FIFO" ] && rm -f "$FIFO" 2>/dev/null
    if [ -f "$RESTART_MARKER" ]; then
        rm -f "$RESTART_MARKER" 2>/dev/null
        continue
    fi
    # 非重启退出：只有「意外退出」才写提示。
    # 正常退出路径：panel-switcher 检测到 SHUTDOWN 后对 RetroArch 发 SIGKILL，
    #   wait 返回 137（128+9）——这是设计内的正常退出，不能误报为崩溃。
    # 重启路径已在上面按 marker continue，不会走到这里。
    # 真正的崩溃/加载失败：RetroArch 自行退出且 RC 为其它非零值（如 139/1）。
    if [ "$RC" -ne 0 ] && [ "$RC" -ne 137 ]; then
        printf 'game_crash\nrc=%s\n' "$RC" > "$STATUS_FILE" 2>/dev/null
        # 崩溃现场持久化（追加式，滚动 50 条），供事后排查
        append_crash_log "$RC"
    fi
    exit $RC
done
