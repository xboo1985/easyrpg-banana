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

# 退出兜底：游戏里选“退出”后核心卸载内容（日志出现 Unloading game），
# 但 quit_on_close_content 只关内容、进程停在前端菜单不退出。守护盯日志
# 新行，见到卸载就往 stdin FIFO 发 QUIT 让进程真退出，选择器随即重开列表。
# FIFO 由 launch-game.sh 预先打开（fd 3），写端不会阻塞等读者。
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
    return b"Unloading game" in chunk

def send_quit():
    try:
        fdw = os.open(fifo, os.O_WRONLY | os.O_NONBLOCK)
        os.write(fdw, b"QUIT\n")
        os.close(fdw)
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
    # 内容已卸载（游戏里选了退出）→ 发 QUIT 直退进程，回到游戏列表
    now = time.monotonic()
    if now - last_log_at >= 0.5:
        last_log_at = now
        if check_log_unloaded():
            send_quit()
PYEOF
