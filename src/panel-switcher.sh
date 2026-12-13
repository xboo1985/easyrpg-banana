#!/bin/sh
# 游戏内退出主菜单守护：长按 Select 键约 1 秒后显示 3 秒倒计时，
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
COUNTDOWN = 3.0    # 倒计时 3 秒，仍按住才退出

def alive(pid):
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False

# 倒计时小窗（独立于游戏画面）：仅在触发后显示，松手即取消
import ctypes

def countdown_window():
    sdl = ctypes.CDLL("libSDL2-2.0.so.0")
    ttf = ctypes.CDLL("libSDL2_ttf-2.0.so.0")
    VP = ctypes.c_void_p

    class Color(ctypes.Structure):
        _fields_ = [("r", ctypes.c_ubyte), ("g", ctypes.c_ubyte), ("b", ctypes.c_ubyte), ("a", ctypes.c_ubyte)]

    class Rect(ctypes.Structure):
        _fields_ = [("x", ctypes.c_int), ("y", ctypes.c_int), ("w", ctypes.c_int), ("h", ctypes.c_int)]

    class SurfHead(ctypes.Structure):
        _fields_ = [("flags", ctypes.c_uint32), ("format", VP), ("w", ctypes.c_int), ("h", ctypes.c_int)]

    sdl.SDL_CreateWindow.restype = VP
    sdl.SDL_CreateRenderer.restype = VP
    sdl.SDL_CreateTextureFromSurface.restype = VP
    ttf.TTF_OpenFont.restype = VP
    ttf.TTF_RenderUTF8_Blended.restype = VP
    ttf.TTF_OpenFont.argtypes = [ctypes.c_char_p, ctypes.c_int]
    ttf.TTF_RenderUTF8_Blended.argtypes = [VP, ctypes.c_char_p, Color]
    sdl.SDL_CreateWindow.argtypes = [ctypes.c_char_p, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_uint32]
    sdl.SDL_CreateRenderer.argtypes = [VP, ctypes.c_int, ctypes.c_uint32]
    sdl.SDL_CreateTextureFromSurface.argtypes = [VP, VP]
    sdl.SDL_RenderCopy.argtypes = [VP, VP, VP, ctypes.POINTER(Rect)]
    sdl.SDL_SetRenderDrawColor.argtypes = [VP, ctypes.c_ubyte, ctypes.c_ubyte, ctypes.c_ubyte, ctypes.c_ubyte]
    sdl.SDL_RenderClear.argtypes = [VP]
    sdl.SDL_RenderPresent.argtypes = [VP]
    sdl.SDL_DestroyTexture.argtypes = [VP]
    sdl.SDL_FreeSurface.argtypes = [VP]
    sdl.SDL_DestroyRenderer.argtypes = [VP]
    sdl.SDL_DestroyWindow.argtypes = [VP]
    sdl.SDL_Delay.argtypes = [ctypes.c_uint32]
    sdl.SDL_PollEvent.argtypes = [VP]
    sdl.SDL_PollEvent.restype = ctypes.c_int
    ttf.TTF_CloseFont.argtypes = [VP]

    sdl.SDL_Init(0x00000020)
    ttf.TTF_Init()
    win = sdl.SDL_CreateWindow(b"EasyRPG", 0, 0, 1024, 768, 0x00000004)
    if not win:
        sdl.SDL_Quit()
        return False
    ren = sdl.SDL_CreateRenderer(win, -1, 0x02 | 0x04) or sdl.SDL_CreateRenderer(win, -1, 0x01)
    font = ttf.TTF_OpenFont(b"/usr/share/banana/rnds/fonts/fusion-pixel-12px-proportional-zh_hans.ttf", 36)
    texes = {}
    for n in (3, 2, 1):
        surf = ttf.TTF_RenderUTF8_Blended(font, ("按住 Select 退出 %d" % n).encode("utf-8"), Color(255, 220, 100, 255))
        if surf:
            head = ctypes.cast(surf, ctypes.POINTER(SurfHead)).contents
            tex = sdl.SDL_CreateTextureFromSurface(ren, surf)
            sdl.SDL_FreeSurface(surf)
            texes[n] = (tex, head.w, head.h)
    ev = ctypes.create_string_buffer(128)
    end = time.monotonic() + COUNTDOWN
    confirmed = False
    while time.monotonic() < end:
        sdl.SDL_PollEvent(ev)  # drain；Select 状态由主循环的 evdev 读判定
        left = int(end - time.monotonic()) + (1 if end - time.monotonic() % 1 > 0.05 else 0)
        n = max(1, min(3, left))
        sdl.SDL_SetRenderDrawColor(ren, 18, 18, 26, 255)
        sdl.SDL_RenderClear(ren)
        if n in texes:
            tex, w, h = texes[n]
            sdl.SDL_RenderCopy(ren, tex, None, ctypes.byref(Rect(340, 340, w, h)))
        sdl.SDL_RenderPresent(ren)
        sdl.SDL_Delay(50)
        if not alive(game_pid):
            break
    else:
        confirmed = True
    for tex, _w, _h in texes.values():
        if tex:
            sdl.SDL_DestroyTexture(tex)
    if font:
        ttf.TTF_CloseFont(font)
    if ren:
        sdl.SDL_DestroyRenderer(ren)
    if win:
        sdl.SDL_DestroyWindow(win)
    sdl.SDL_Quit()
    return confirmed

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
            # 倒计时走完且仍按住：退出游戏回主菜单页
            try:
                os.killpg(game_pid, signal.SIGTERM)
            except Exception:
                try:
                    os.kill(game_pid, signal.SIGTERM)
                except Exception:
                    pass
            break
        pressed_at = None
        select_down = False
PYEOF
