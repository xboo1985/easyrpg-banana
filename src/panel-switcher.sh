#!/bin/sh
# 游戏内重启守护：长按 Select 键约 1 秒（仍按住）重启当前游戏（从标题画面
# 重新开始，存档不受内存状态影响）；按住不到 1 秒就松手则取消，游戏继续。
# 触发时先写重启标记文件，再终止游戏进程，launch-game.sh 看到标记后会
# 立即用同一游戏路径重新拉起 RetroArch（不回选择器、不回系统前端）。
# 由 launch-game.sh 以后台方式拉起，参数 $1 = retroarch PID，$2 = 标记文件。
# 必须在同一会话内运行（run-store-app 的会话），保证能拿到显示与输入。

GAME_PID=$1
RESTART_MARKER=${2:-/tmp/easyrpg-restart.request}
FIFO=${3:-/tmp/easyrpg-retroarch.cmd}
RA_LOG=${4:-/tmp/easyrpg-retroarch.log}
D=/data/store/apps/easyrpg
[ -n "$GAME_PID" ] || exit 0

# 直接读 evdev：Select 键在 retrogame_joypad 上为 BTN_SELECT（evdev 码 314 KEY_GRAVE，
# 与 SDL 码 8 对应同一物理键）；节点号可能漂移，找带 retrogame_joypad 的 event 设备。
DEV=
for e in /sys/class/input/event*/device/name; do
    case "$(cat "$e" 2>/dev/null)" in
        *retrogame_joypad*) DEV=/dev/input/$(basename "$(dirname "$(dirname "$e")")"); break ;;
    esac
done
[ -n "$DEV" ] && [ -r "$DEV" ] || exit 0

# 用 python 读事件流（纯标准库 struct 解析 evdev input_event）
python3 - "$GAME_PID" "$DEV" "$RESTART_MARKER" "$FIFO" "$RA_LOG" <<'PYEOF'
import struct, sys, time, os, signal

game_pid = int(sys.argv[1])
dev = sys.argv[2]
restart_marker = sys.argv[3]
fifo = sys.argv[4]
ra_log = sys.argv[5]
KEY_SELECT = 314  # BTN_SELECT（DL 选择键）
EV_KEY = 1
LONG_PRESS = 1.0   # 按住满 1 秒且仍按住，直接退出（无倒计时）；松手取消

def alive(pid):
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False

# 退出兜底：游戏里选“退出”后核心调用 SHUTDOWN 并卸载内容（日志出现
# Unloading game），RetroArch 切到虚拟核心、停在 Ozone 菜单。这时它已不再
# 处理 stdin 命令——实测往 FIFO 发 QUIT 无效，菜单会留下。因此守护检测到
# 卸载后给 RetroArch 进程发 SIGKILL：进程在 launch-game.sh 的独立 setsid
# 进程组里，只 kill 进程本身不会伤到会话。用 SIGKILL 而非 SIGTERM 是为了
# 避免 RetroArch 走完整退出流程、加载虚拟核心并重设帧缓冲（那正是屏幕
# 闪一下的来源）——日志中 Unloading game 后约 30 行才到 New FB，有一段
# 窗口；把日志轮询压到 0.1s 并立即 SIGKILL，可抢在 modeset 之前退出。
# 不写重启标记 → launch-game.sh 的 wait 返回后退出，选择器随即重开列表。
log_offset = 0

def check_log_unloaded():
    global log_offset
    try:
        size = os.path.getsize(ra_log)
    except OSError:
        return False
    if size < log_offset:
        log_offset = 0
    if size == log_offset:
        return False
    try:
        with open(ra_log, "rb") as fh:
            fh.seek(log_offset)
            chunk = fh.read(size - log_offset)
            log_offset = size
    except OSError:
        return False
    # SHUTDOWN 是 core 请求退出的最早信号（比 Unloading game 还早两行，
    # 远在 RetroArch 加载虚拟核心/重建帧缓冲之前）。命中它就立刻 kill，
    # 抢在 modeset 前，彻底消除退出瞬间的屏幕闪烁；Unloading game 作兜底。
    return b"[Environ] SHUTDOWN" in chunk or b"Unloading game" in chunk

def terminate_game():
    # SIGKILL 不可捕获：RetroArch 来不及加载虚拟核心/重建帧缓冲就被终止，
    # 消除退出瞬间的屏幕闪烁。核心选项此前已由 RetroArch 自己保存，游戏存档
    # 也已落盘（EasyRPG 存档写在可写缓存目录），强杀不影响存档完整性。
    # 进程的回收由父进程 launch-game.sh 的 `wait $GPID` 负责，这里不 waitpid
    # （守护与 RetroArch 非父子关系，waitpid 只会得到 ECHILD）。
    try:
        os.kill(game_pid, signal.SIGKILL)
    except OSError:
        pass

fd = open(dev, "rb", buffering=0)
import select
pressed_at = None
select_down = False
last_log_at = 0.0
while alive(game_pid):
    r, _, _ = select.select([fd], [], [], 0.05)
    if r:
        data = fd.read(24 * 16)
        if data:
            for off in range(0, len(data) - 23, 24):
                _sec, _usec, etype, code, value = struct.unpack_from("<qqHHi", data, off)
                if etype != EV_KEY or code != KEY_SELECT:
                    continue
                if value == 1:
                    select_down = True
                    pressed_at = time.monotonic()
                elif value == 0:
                    select_down = False
                    pressed_at = None
    # 长按判定：按住满 1 秒且仍按住，重启当前游戏（无倒计时）。
    # 松手（上面的 value==0）会清零 pressed_at，计时取消、游戏继续。
    # 先写重启标记（launch-game.sh 靠它区分“正常退出”和“请求重启”），
    # 再只终止游戏进程本身（不杀进程组）：launch-game.sh 已把 RetroArch
    # 单独放入自己的进程组（setsid）；旧代码在无 setsid 时 killpg 会打到
    # run-store-app 整个会话，把会话本身杀掉（应用整体退出）。
    if select_down and pressed_at is not None and time.monotonic() - pressed_at >= LONG_PRESS:
        try:
            open(restart_marker, 'w').write('restart\n')
        except Exception:
            pass
        try:
            os.kill(game_pid, signal.SIGTERM)
        except Exception:
            pass
        break
    # 内容已卸载（游戏里选了退出）→ 立即 SIGKILL 结束 RetroArch，回到游戏列表。
    # 轮询压到 0.1s：Unloading game 出现在 RetroArch 加载虚拟核心/重建帧缓冲
    # 之前约 30 行日志，尽快 kill 才能抢在 modeset 前，消除屏幕闪烁。
    now = time.monotonic()
    if now - last_log_at >= 0.1:
        last_log_at = now
        if check_log_unloaded():
            terminate_game()
            break
PYEOF
