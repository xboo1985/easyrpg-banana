#!/bin/sh
# 游戏内中文面板开关：监控 HOME 键长按，挂起游戏并打开中文面板；面板退出后恢复游戏。
# 由 launch-game.sh 以后台方式拉起，参数 $1 = retroarch PID。
# 必须在同一会话内运行（run-store-app 的会话），保证面板能拿到显示。

GAME_PID=$1
D=/data/store/apps/easyrpg
[ -n "$GAME_PID" ] && [ -f "$D/easyrpg-menu.py" ] || exit 0

# 直接读 evdev：HOME 键码 102（KEY_HOME）。retrogame_joypad 是 event6，
# 但节点号可能漂移：找带 \"retrogame_joypad\" 的 event 设备。
DEV=
for e in /sys/class/input/event*/device/name; do
    case "$(cat "$e" 2>/dev/null)" in
        *retrogame_joypad*) DEV=/dev/input/$(basename "$(dirname "$(dirname "$e")")"); break ;;
    esac
done
[ -n "$DEV" ] && [ -r "$DEV" ] || exit 0

# 用 python 读事件流（纯标准库 struct 解析 evdev input_event）
python3 - "$GAME_PID" "$DEV" "$D" <<'PYEOF'
import struct, sys, time, os, signal, subprocess

game_pid = int(sys.argv[1])
dev = sys.argv[2]
appdir = sys.argv[3]
KEY_HOME = 102
EV_KEY = 1

def panel_open():
    # 挂起游戏进程组，让出集合点；面板打开期间游戏冻结（不丢进度）
    try:
        os.killpg(game_pid, signal.SIGSTOP)
    except Exception:
        try:
            os.kill(game_pid, signal.SIGSTOP)
        except Exception:
            pass
    subprocess.run(["python3", os.path.join(appdir, "easyrpg-menu.py")])

def panel_close():
    try:
        os.killpg(game_pid, signal.SIGCONT)
    except Exception:
        try:
            os.kill(game_pid, signal.SIGCONT)
        except Exception:
            pass

fd = open(dev, "rb", buffering=0)
pressed_at = None
in_panel = False
import select
while True:
    # 游戏进程没了就退出
    try:
        os.kill(game_pid, 0)
    except OSError:
        break
    r, _, _ = select.select([fd], [], [], 0.2)
    if not r:
        continue
    data = fd.read(24 * 16)
    if not data:
        continue
    for off in range(0, len(data) - 23, 24):
        _sec, _usec, etype, code, value = struct.unpack_from("<qqHHi", data, off)
        if etype != EV_KEY or code != KEY_HOME:
            continue
        if value == 1:
            pressed_at = time.monotonic()
        elif value == 0:
            if (not in_panel and pressed_at is not None
                    and time.monotonic() - pressed_at >= 0.8):
                in_panel = True
                panel_open()
                panel_close()
                in_panel = False
                pressed_at = None
            pressed_at = None
PYEOF
