#!/usr/bin/env python3
"""首次启动语言选择页：中文 / English 二选一，记住选择供选择器与设置页共用。

- 配置文件：/data/store/apps/easyrpg/ui-lang.conf（一行 lang=zh|en）
- 屏幕已打开时由选择器调用（同进程）；无窗口时也可独立运行（CLI 模式）。

纯 Python 标准库 + ctypes SDL2（与选择器共用同一套渲染底座）。
"""
import ctypes
import os
import sys

APP_DIR = os.path.dirname(os.path.abspath(__file__))
LANG_FILE = os.path.join(APP_DIR, "ui-lang.conf")
FONT_PATH = "/usr/share/banana/rnds/fonts/fusion-pixel-12px-proportional-zh_hans.ttf"


def saved_lang():
    try:
        with open(LANG_FILE, encoding="utf-8") as fh:
            for line in fh:
                if line.startswith("lang="):
                    v = line.strip()[5:].strip()
                    if v in ("zh", "en"):
                        return v
    except OSError:
        pass
    return None


def save_lang(v):
    try:
        with open(LANG_FILE, "w", encoding="utf-8") as fh:
            fh.write("lang=%s\n" % v)
    except OSError:
        pass


def tr(zh, en):
    return zh if (saved_lang() or "zh") == "zh" else en


class Color(ctypes.Structure):
    _fields_ = [("r", ctypes.c_ubyte), ("g", ctypes.c_ubyte), ("b", ctypes.c_ubyte), ("a", ctypes.c_ubyte)]


class Rect(ctypes.Structure):
    _fields_ = [("x", ctypes.c_int), ("y", ctypes.c_int), ("w", ctypes.c_int), ("h", ctypes.c_int)]


VP = ctypes.c_void_p


class SurfHead(ctypes.Structure):
    _fields_ = [("flags", ctypes.c_uint32), ("format", VP), ("w", ctypes.c_int), ("h", ctypes.c_int)]


def _load(sdl_mod=None):
    sdl = sdl_mod or ctypes.CDLL("libSDL2-2.0.so.0")
    ttf = ctypes.CDLL("libSDL2_ttf-2.0.so.0")
    for fn in ("SDL_CreateWindow", "SDL_CreateRenderer", "SDL_CreateTextureFromSurface", "SDL_JoystickOpen"):
        getattr(sdl, fn).restype = VP
    for fn in ("TTF_OpenFont", "TTF_RenderUTF8_Blended"):
        getattr(ttf, fn).restype = VP
    ttf.TTF_OpenFont.argtypes = [ctypes.c_char_p, ctypes.c_int]
    ttf.TTF_RenderUTF8_Blended.argtypes = [VP, ctypes.c_char_p, Color]
    sdl.SDL_CreateWindow.argtypes = [ctypes.c_char_p, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_uint32]
    sdl.SDL_CreateRenderer.argtypes = [VP, ctypes.c_int, ctypes.c_uint32]
    sdl.SDL_CreateTextureFromSurface.argtypes = [VP, VP]
    sdl.SDL_RenderCopy.argtypes = [VP, VP, VP, ctypes.POINTER(Rect)]
    sdl.SDL_JoystickOpen.argtypes = [ctypes.c_int]
    sdl.SDL_PollEvent.argtypes = [VP]
    sdl.SDL_PollEvent.restype = ctypes.c_int
    sdl.SDL_SetRenderDrawColor.argtypes = [VP, ctypes.c_ubyte, ctypes.c_ubyte, ctypes.c_ubyte, ctypes.c_ubyte]
    sdl.SDL_RenderClear.argtypes = [VP]
    sdl.SDL_RenderPresent.argtypes = [VP]
    sdl.SDL_RenderFillRect.argtypes = [VP, ctypes.POINTER(Rect)]
    sdl.SDL_DestroyTexture.argtypes = [VP]
    sdl.SDL_FreeSurface.argtypes = [VP]
    sdl.SDL_Delay.argtypes = [ctypes.c_uint32]
    sdl.SDL_JoystickGetButton.restype = ctypes.c_uint8
    sdl.SDL_JoystickGetButton.argtypes = [VP, ctypes.c_int]
    sdl.SDL_JoystickGetAxis.restype = ctypes.c_int16
    sdl.SDL_JoystickGetAxis.argtypes = [VP, ctypes.c_int]
    ttf.TTF_CloseFont.argtypes = [VP]
    return sdl, ttf


class _DisplayMode(ctypes.Structure):
    _fields_ = [("format", ctypes.c_uint32), ("w", ctypes.c_int),
                ("h", ctypes.c_int), ("refresh_rate", ctypes.c_int),
                ("driverdata", VP)]


def _display_size(sdl):
    """Query the active panel resolution (RG DS 640x480, RG DS Plus 1024x768)."""
    try:
        sdl.SDL_GetCurrentDisplayMode.argtypes = [ctypes.c_int, ctypes.POINTER(_DisplayMode)]
        sdl.SDL_GetCurrentDisplayMode.restype = ctypes.c_int
        mode = _DisplayMode()
        if sdl.SDL_GetCurrentDisplayMode(0, ctypes.byref(mode)) == 0 and mode.w >= 320 and mode.h >= 240:
            return mode.w, mode.h
    except Exception:
        pass
    return 1024, 768


def _set_logical_size(sdl, ren, w=1024, h=768):
    try:
        sdl.SDL_RenderSetLogicalSize.argtypes = [VP, ctypes.c_int, ctypes.c_int]
        sdl.SDL_RenderSetLogicalSize.restype = ctypes.c_int
        return sdl.SDL_RenderSetLogicalSize(ren, w, h)
    except Exception:
        return -1


def _tex(sdl, ttf, ren, font, text, color=(235, 235, 235)):
    surf = ttf.TTF_RenderUTF8_Blended(font, text.encode("utf-8"), Color(color[0], color[1], color[2], 255))
    if not surf:
        return None, 0, 0
    head = ctypes.cast(surf, ctypes.POINTER(SurfHead)).contents
    tex = sdl.SDL_CreateTextureFromSurface(ren, surf)
    sdl.SDL_FreeSurface(surf)
    return tex, head.w, head.h


def pick_language(sdl=None, ttf=None, ren=None, win=None, font=None, font_small=None, joy=None):
    """若已有保存的语言直接返回；否则在当前窗口上显示选择页，返回 'zh'/'en'/None(取消)。

    sdl/ttf/ren/win/font/joy 由选择器传入（复用其窗口）；缺省则自开窗口。
    注意：复用窗口时不重绑 argtypes（选择器已绑好自己的 Color 类），只补本页缺的声明。
    """
    saved = saved_lang()
    if saved:
        return saved
    own = False
    _saved = {}
    if sdl is not None:
        # 复用选择器的窗口与句柄：其 SDL 函数 argtypes 已绑选择器自己的 Color/Rect 类；
        # 本页用本模块同名类，ctypes 会严格检查实例类型而报错。
        # 故进入时临时换绑为本模块的类，退出时还原（单线程顺序执行，无并发冲突）。
        for obj, attr in ((ttf.TTF_RenderUTF8_Blended, "blended"),
                          (sdl.SDL_RenderCopy, "copy"),
                          (sdl.SDL_RenderFillRect, "fill")):
            try:
                _saved[attr] = obj.argtypes
            except Exception:
                _saved[attr] = None
        ttf.TTF_RenderUTF8_Blended.argtypes = [VP, ctypes.c_char_p, Color]
        sdl.SDL_RenderCopy.argtypes = [VP, VP, VP, ctypes.POINTER(Rect)]
        sdl.SDL_RenderFillRect.argtypes = [VP, ctypes.POINTER(Rect)]
    else:
        sdl, ttf = _load()
        sdl.SDL_Init(0x00000020 | 0x00002000 | 0x00000200)
        ttf.TTF_Init()
        panel_w, panel_h = _display_size(sdl)
        win = sdl.SDL_CreateWindow(b"EasyRPG", 0, 0, panel_w, panel_h, 0x00000004)
        ren = sdl.SDL_CreateRenderer(win, -1, 0x02 | 0x04) or sdl.SDL_CreateRenderer(win, -1, 0x01)
        _set_logical_size(sdl, ren)
        font = ttf.TTF_OpenFont(FONT_PATH.encode("utf-8"), 32)
        font_small = ttf.TTF_OpenFont(FONT_PATH.encode("utf-8"), 20)
        joy = sdl.SDL_JoystickOpen(0)
        own = True
    # Graphical-profile colours (selection follows the system accent, never
    # a hard-coded yellow). Falls back to the original look on old images.
    try:
        import banana_ui
        _pal = banana_ui.Palette()
        ACCENT = _pal.accent_light
        BG = _pal.bg
        MUTED = _pal.muted
        INK = _pal.ink
        SEL_BG = _pal.card_sel
    except Exception:
        ACCENT, BG, MUTED, INK, SEL_BG = (255, 220, 100), (18, 18, 26), (180, 180, 180), (235, 235, 235), (55, 48, 28)

    # 两选项纹理（始终中英并排，方便识别）
    t_zh, zw, zh_h = _tex(sdl, ttf, ren, font, "中文", INK)
    t_zh_hi, _, _ = _tex(sdl, ttf, ren, font, "▶ 中文", ACCENT)
    t_en, ew, eh = _tex(sdl, ttf, ren, font, "English", INK)
    t_en_hi, _, _ = _tex(sdl, ttf, ren, font, "▶ English", ACCENT)
    t_q, qw, qh = _tex(sdl, ttf, ren, font, "选择语言 / Select language")
    t_hint, hw, hh = _tex(sdl, ttf, ren, font_small, "方向键选择 · A 确认 · B 退出", MUTED)

    sel = 0  # 0=中文 1=English
    prev = [0] * 18
    running = True
    result = None
    ev = ctypes.create_string_buffer(128)

    def draw():
        sdl.SDL_SetRenderDrawColor(ren, BG[0], BG[1], BG[2], 255)
        sdl.SDL_RenderClear(ren)
        y = 120
        if t_q:
            sdl.SDL_RenderCopy(ren, t_q, None, ctypes.byref(Rect(40, y, qw, qh)))
            y += qh + 40
        items = [(t_zh, t_zh_hi, zw), (t_en, t_en_hi, ew)]
        for i, (tn, thi, w) in enumerate(items):
            h = max(zh_h, eh)
            if i == sel:
                sdl.SDL_SetRenderDrawColor(ren, SEL_BG[0], SEL_BG[1], SEL_BG[2], 255)
                sdl.SDL_RenderFillRect(ren, ctypes.byref(Rect(24, y - 4, 976, h + 8)))
                sdl.SDL_SetRenderDrawColor(ren, BG[0], BG[1], BG[2], 255)
                sdl.SDL_RenderCopy(ren, thi, None, ctypes.byref(Rect(40, y, w, h)))
            else:
                sdl.SDL_RenderCopy(ren, tn, None, ctypes.byref(Rect(40, y, w, h)))
            y += h + 24
        if t_hint:
            sdl.SDL_RenderCopy(ren, t_hint, None, ctypes.byref(Rect(40, 768 - 60, hw, hh)))
        sdl.SDL_RenderPresent(ren)

    draw()
    while running:
        while sdl.SDL_PollEvent(ev):
            etype = ctypes.cast(ev, ctypes.POINTER(ctypes.c_uint32)).contents.value
            if etype == 0x100:
                running = False
            elif etype == 0x301:
                sc = ctypes.cast(ev[16:20], ctypes.POINTER(ctypes.c_int32)).contents.value
                if sc == 40:  # RETURN
                    result = "zh" if sel == 0 else "en"
                    running = False
                elif sc == 41:  # ESCAPE
                    running = False
                elif sc in (81, 82):  # DOWN/UP
                    sel = 1 - sel
                    draw()
        if joy:
            for b in range(18):
                cur = sdl.SDL_JoystickGetButton(joy, b)
                if cur and not prev[b]:
                    if b == 1:  # 物理 A：确认
                        result = "zh" if sel == 0 else "en"
                        running = False
                    elif b == 0:  # 物理 B：取消
                        running = False
                    elif b in (13, 14):  # up/down
                        sel = 1 - sel
                        draw()
                prev[b] = cur
        sdl.SDL_Delay(20)

    for t in (t_zh, t_zh_hi, t_en, t_en_hi, t_q, t_hint):
        if t:
            sdl.SDL_DestroyTexture(t)
    if _saved.get("blended") is not None:
        try:
            ttf.TTF_RenderUTF8_Blended.argtypes = _saved["blended"]
            sdl.SDL_RenderCopy.argtypes = _saved.get("copy") or sdl.SDL_RenderCopy.argtypes
            sdl.SDL_RenderFillRect.argtypes = _saved.get("fill") or sdl.SDL_RenderFillRect.argtypes
        except Exception:
            pass
    if own:
        if font: ttf.TTF_CloseFont(font)
        if font_small: ttf.TTF_CloseFont(font_small)
        sdl.SDL_DestroyRenderer(ren)
        sdl.SDL_DestroyWindow(win)
        sdl.SDL_Quit()
    if result:
        save_lang(result)
    # 吞掉确认那次按压：等手柄上之前的全部按钮松开再返回列表，
    # 否则主循环会把同一次按压的上升沿读成“启动第一项”。
    if joy:
        for _i in range(100):
            sdl.SDL_PumpEvents()
            if not any(sdl.SDL_JoystickGetButton(joy, b) for b in range(18)):
                break
            sdl.SDL_Delay(20)
    return result


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "--show":
        print(saved_lang() or "(not set)")
        return 0
    r = pick_language()
    print("lang:", r)
    return 0 if r else 1


if __name__ == "__main__":
    sys.exit(main())
