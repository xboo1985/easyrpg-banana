#!/bin/sh
# 游戏内退出主菜单守护：长按 Select 键约 1 秒后进入 1.5 秒倒计时，
# 倒计时结束仍按住则退出游戏、回到游戏主菜单页面（前端列表页）。
# 由 launch-game.sh 以后台方式拉起，参数 $1 = retroarch PID。
# 必须在同一会话内运行（run-store-app 的会话），保证能拿到显示与输入。

GAME_PID=$1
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

# 用 python 读事件流（纯标准库 struct 解析 evdev input_event）+ SDL 小窗口倒计时
python3 - "$GAME_PID" "$DEV" <<'PYEOF'
import struct, sys, time, os, signal

game_pid = int(sys.argv[1])
dev = sys.argv[2]
KEY_SELECT = 314  # BTN_SELECT（DL 选择键）
EV_KEY = 1
LONG_PRESS = 1.0   # 长按 1 秒后开始倒计时
COUNTDOWN = 1.5    # 倒计时 1.5 秒，仍按住才退出（松手取消）

def alive(pid):
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False

# 倒计时提示：直接写 evdev 可靠性日志，不再开 SDL 窗口。
# 旧实现用 SDL 在同一 KMSDRM 显示上另开一个全屏窗口，抢占了 RetroArch 的
# 显示平面——窗口销毁后显示模式无法恢复，RetroArch 随即退出（"回到主页
# 后游戏退出"的根源）。改为纯 evdev 读键 + 日志打点，倒计时逻辑不变。
import ctypes

def countdown_window():
    end = time.monotonic() + COUNTDOWN
    with open('/tmp/easyrpg-countdown.log', 'a') as lf:
        lf.write('countdown start\n')
    while time.monotonic() < end:
        time.sleep(0.05)
        if not alive(game_pid):
            return False
    return True

fd = open(dev, "rb", buffering=0)
import select
pressed_at = None
select_down = False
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
    # 长按判定：按住满 1 秒进入倒计时；倒计时期间必须一直按住，选择键松开则取消
    if select_down and pressed_at is not None and time.monotonic() - pressed_at >= LONG_PRESS:
        if countdown_window():
            # 倒计时走完且仍按住：退出游戏回主菜单页。
            # 只杀游戏进程本身（不杀进程组）：launch-game.sh 已把 RetroArch
            # 单独放入自己的进程组（setsid），killpg(game_pid) 只会命中它；
            # 万一只杀到自己（校验失败），最多退出守护进程，不伤会话。
            # 旧代码在无 setsid 时 killpg 会打到 run-store-app 整个会话，
            # 把会话本身杀掉——表现为"回到主页后游戏退出"（实为应用退出）。
            try:
                os.kill(game_pid, signal.SIGTERM)
            except Exception:
                pass
            break
        pressed_at = None
        select_down = False
PYEOF
