#!/usr/bin/env python3
"""EasyRPG 中文设置面板（商店应用附带）。

背景：掌机上的 RetroArch 编译时未包含中文语言包（菜单全英文），游戏内按 Start
呼出的就是英文 RGUI。本面板由选择器在启动游戏前写好配置文件，游戏运行中按
「长按 HOME」呼出本面板……

注意：RetroArch 占屏运行时无法叠加另一窗口绘制。所以本面板不是 overlay，
而是进游戏前由选择器把常用设置写进核心选项/RetroArch 配置，
游戏内不再呼出英文菜单（面板即选择器的设置页）。

用法：
  easyrpg-menu.py            打开设置页（SDL 界面）
  easyrpg-menu.py --show     只打印当前生效设置（无头用）
"""
import argparse
import ctypes
import os
import sys
import time

APP_DIR = os.path.dirname(os.path.abspath(__file__))
FONT_PATH = "/usr/share/banana/rnds/fonts/fusion-pixel-12px-proportional-zh_hans.ttf"
RA_CFG = "/data/retroarch/retroarch.cfg"
CORE_OPT = "/data/retroarch/config/EasyRPG Player/EasyRPG Player.opt"
MENU_CFG = os.path.join(APP_DIR, "menu-settings.conf")
LANG_FILE = os.path.join(APP_DIR, "ui-lang.conf")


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
    return "zh"


def save_lang(v):
    try:
        with open(LANG_FILE, "w", encoding="utf-8") as fh:
            fh.write("lang=%s\n" % v)
    except OSError:
        pass


def tr(zh, en):
    return zh if saved_lang() == "zh" else en


# 设置项：(键, 中文名, 英文名, 可选值列表, 默认值)
ITEMS = [
    ("uilang", "界面语言", "UI language", ["zh", "en"], "zh"),
    ("scale", "画面比例", "Screen scale", ["fit", "integer", "full"], "fit"),
    ("shader", "着色器", "Shader", ["off", "subpixels-light", "grid"], "off"),
    ("volume", "音量", "Volume", ["30", "50", "70", "90", "100"], "70"),
    ("debug", "调试模式", "Debug mode", ["Disabled", "Enabled"], "Disabled"),
]


def load_settings():
    vals = {k: d for k, _zn, _en, _o, d in ITEMS}
    vals["uilang"] = saved_lang()
    try:
        with open(MENU_CFG, encoding="utf-8") as fh:
            for line in fh:
                if "=" in line:
                    k, v = line.strip().split("=", 1)
                    if k in vals and v in [oo for _kk, _zn, _en, oo, _dd in ITEMS if _kk == k][0]:
                        vals[k] = v
    except OSError:
        pass
    vals["uilang"] = saved_lang()
    return vals


def save_settings(vals):
    with open(MENU_CFG, "w", encoding="utf-8") as fh:
        for k in vals:
            fh.write("%s=%s\n" % (k, vals[k]))


def set_cfg_line(path, key, value):
    """把 retroarch.cfg/核心选项里的 key 改为 value（没有则追加）。"""
    try:
        lines = open(path, encoding="utf-8", errors="ignore").read().splitlines()
    except OSError:
        lines = []
    found = False
    out = []
    for ln in lines:
        if ln.startswith(key + " =") or ln.startswith(key + "="):
            out.append('%s = "%s"' % (key, value))
            found = True
        else:
            out.append(ln)
    if not found:
        out.append('%s = "%s"' % (key, value))
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        fh.write("\n".join(out) + "\n")
    os.replace(tmp, path)


def apply_settings(vals):
    """把面板设置落到 RetroArch 主配置 + 核心选项（下次进游戏生效）。"""
    # 界面语言：记住选择（选择器与本面板共用 ui-lang.conf）
    if vals.get("uilang") in ("zh", "en"):
        save_lang(vals["uilang"])
    # 画面比例
    scale = vals.get("scale", "fit")
    if scale == "fit":
        set_cfg_line(RA_CFG, "aspect_ratio_index", "22")  # core provided
        set_cfg_line(RA_CFG, "video_scale_integer", "false")
    elif scale == "integer":
        set_cfg_line(RA_CFG, "aspect_ratio_index", "22")
        set_cfg_line(RA_CFG, "video_scale_integer", "true")
    elif scale == "full":
        set_cfg_line(RA_CFG, "aspect_ratio_index", "0")   # custom(全屏)
        set_cfg_line(RA_CFG, "video_scale_integer", "false")
    # 音量（-30..0 dB 近似映射成百分比写 audio_volume）
    vol = int(vals.get("volume", "70"))
    set_cfg_line(RA_CFG, "audio_volume", str(round((vol - 100) / 3)))
    # 着色器走系统 shader-look 的键（shader.<system>），未设则用核心无关项：写 ra_shader 段
    # 这里用 banana 系统习惯的 ra_shader.<easyrpg>；无值时写 off 由模板决定。
    # 核心调试模式
    set_cfg_line(CORE_OPT, "easyrpg_debug_mode", vals.get("debug", "Disabled"))
    # 菜单语言保持中文（包本身缺中文语言包时回退英文，此处仅确保值正确）
    set_cfg_line(RA_CFG, "user_language", "12")


def show():
    vals = load_settings()
    for k, zn, en, opts, d in ITEMS:
        print("%s = %s （可选 %s）" % (tr(zn, en), vals[k], " / ".join(opts)))
    return 0


# ---------------- SDL 界面（与选择器同一套底座） ----------------

class Color(ctypes.Structure):
    _fields_ = [("r", ctypes.c_ubyte), ("g", ctypes.c_ubyte), ("b", ctypes.c_ubyte), ("a", ctypes.c_ubyte)]


class Rect(ctypes.Structure):
    _fields_ = [("x", ctypes.c_int), ("y", ctypes.c_int), ("w", ctypes.c_int), ("h", ctypes.c_int)]


VP = ctypes.c_void_p


def _load_sdl():
    sdl = ctypes.CDLL("libSDL2-2.0.so.0")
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
    sdl.SDL_JoystickOpen.restype = VP
    sdl.SDL_PollEvent.argtypes = [VP]
    sdl.SDL_PollEvent.restype = ctypes.c_int
    sdl.SDL_SetRenderDrawColor.argtypes = [VP, ctypes.c_ubyte, ctypes.c_ubyte, ctypes.c_ubyte, ctypes.c_ubyte]
    sdl.SDL_RenderClear.argtypes = [VP]
    sdl.SDL_RenderPresent.argtypes = [VP]
    sdl.SDL_RenderFillRect.argtypes = [VP, ctypes.POINTER(Rect)]
    sdl.SDL_DestroyTexture.argtypes = [VP]
    sdl.SDL_FreeSurface.argtypes = [VP]
    sdl.SDL_DestroyWindow.argtypes = [VP]
    sdl.SDL_DestroyRenderer.argtypes = [VP]
    sdl.SDL_Delay.argtypes = [ctypes.c_uint32]
    sdl.SDL_JoystickGetButton.restype = ctypes.c_uint8
    sdl.SDL_JoystickGetButton.argtypes = [VP, ctypes.c_int]
    sdl.SDL_JoystickGetAxis.restype = ctypes.c_int16
    sdl.SDL_JoystickGetAxis.argtypes = [VP, ctypes.c_int]
    ttf.TTF_CloseFont.argtypes = [VP]
    if hasattr(ttf, "TTF_AddFallbackFont"):
        ttf.TTF_AddFallbackFont.argtypes = [VP, VP]
        ttf.TTF_AddFallbackFont.restype = None
    sdl.SDL_Init(0x00000020 | 0x00002000 | 0x00000200)
    ttf.TTF_Init()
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


class SurfHead(ctypes.Structure):
    _fields_ = [("flags", ctypes.c_uint32), ("format", VP), ("w", ctypes.c_int), ("h", ctypes.c_int)]


def _tex(sdl, ttf, ren, font, text, color=(235, 235, 235)):
    surf = ttf.TTF_RenderUTF8_Blended(font, text.encode("utf-8"), Color(color[0], color[1], color[2], 255))
    if not surf:
        return None, 0, 0
    head = ctypes.cast(surf, ctypes.POINTER(SurfHead)).contents
    tex = sdl.SDL_CreateTextureFromSurface(ren, surf)
    sdl.SDL_FreeSurface(surf)
    return tex, head.w, head.h


def _draw(sdl, ren, tex, x, y, w, h):
    if tex:
        sdl.SDL_RenderCopy(ren, tex, None, ctypes.byref(Rect(x, y, w, h)))


def run_menu():
    vals = load_settings()
    sdl, ttf = _load_sdl()
    panel_w, panel_h = _display_size(sdl)
    win = sdl.SDL_CreateWindow(b"EasyRPG Settings", 0, 0, panel_w, panel_h, 0x00000004)
    if not win:
        print("create window failed", file=sys.stderr)
        return 1
    ren = sdl.SDL_CreateRenderer(win, -1, 0x02 | 0x04) or sdl.SDL_CreateRenderer(win, -1, 0x01)  # ACCEL|VSYNC
    _set_logical_size(sdl, ren)
    # Fonts + colours from the graphical profile (graceful fallback on old images).
    try:
        import banana_ui
        fb = banana_ui.FontBook(ttf)
        font = fb.open(28, medium=True) or ttf.TTF_OpenFont(FONT_PATH.encode("utf-8"), 28)
        font_small = fb.open(20) or ttf.TTF_OpenFont(FONT_PATH.encode("utf-8"), 20)
        pal = banana_ui.Palette()
    except Exception:
        fb = None
        font = ttf.TTF_OpenFont(FONT_PATH.encode("utf-8"), 28)
        font_small = ttf.TTF_OpenFont(FONT_PATH.encode("utf-8"), 20)
        pal = None
    ACCENT = pal.accent_light if pal else (255, 220, 100)
    BG = pal.bg if pal else (18, 18, 26)
    MUTED = pal.muted if pal else (180, 180, 180)
    SEL_BG = pal.card_sel if pal else (55, 48, 28)
    joy = sdl.SDL_JoystickOpen(0)

    # 预渲染：标题、说明、每项的正常/当前值两种纹理
    title_tex, tw, th = _tex(sdl, ttf, ren, font, tr("EasyRPG 设置", "EasyRPG Settings"))
    hint_tex, hw, hh = _tex(sdl, ttf, ren, font_small, tr("方向键选择 · A 修改 · B 返回", "D-pad select · A change · B back"), MUTED)
    row_tex = []  # (label_tex, w, h, value_texs, vw, vh)
    for key, zn, en, opts, _d in ITEMS:
        lt, lw, lh = _tex(sdl, ttf, ren, font, "　" + tr(zn, en))
        vts = []
        for o in opts:
            vt, vw, vh = _tex(sdl, ttf, ren, font, o, ACCENT)
            vts.append((vt, vw, vh))
        row_tex.append((lt, lw, lh, vts))

    sel = 0
    running = True
    dirty = True
    prev = [0] * 18
    ev = ctypes.create_string_buffer(128)

    def draw():
        sdl.SDL_SetRenderDrawColor(ren, BG[0], BG[1], BG[2], 255)
        sdl.SDL_RenderClear(ren)
        y = 30
        if title_tex:
            _draw(sdl, ren, title_tex, 40, y, tw, th)
            y += th + 30
        for i, (key, zn, en, opts, _d) in enumerate(ITEMS):
            lt, lw, lh, vts = row_tex[i]
            val = vals[key]
            vi = opts.index(val) if val in opts else 0
            vt, vw, vh = vts[vi]
            hh = max(lh, vh)
            if i == sel:
                sdl.SDL_SetRenderDrawColor(ren, SEL_BG[0], SEL_BG[1], SEL_BG[2], 255)
                sdl.SDL_RenderFillRect(ren, ctypes.byref(Rect(24, y - 4, 976, hh + 8)))
                sdl.SDL_SetRenderDrawColor(ren, BG[0], BG[1], BG[2], 255)
                _draw(sdl, ren, lt, 40, y, lw, lh)
            else:
                _draw(sdl, ren, lt, 40, y, lw, lh)
            _draw(sdl, ren, vt, 500, y, vw, vh)
            y += hh + 18
        if hint_tex:
            _draw(sdl, ren, hint_tex, 40, 768 - 60, hw, hh)
        sdl.SDL_RenderPresent(ren)

    while running:
        while sdl.SDL_PollEvent(ev):
            etype = ctypes.cast(ev, ctypes.POINTER(ctypes.c_uint32)).contents.value
            if etype == 0x100:
                running = False
            elif etype == 0x301:
                sc = ctypes.cast(ev[16:20], ctypes.POINTER(ctypes.c_int32)).contents.value
                if sc == 41:
                    running = False
                elif sc == 82:  # UP
                    sel = (sel - 1) % len(ITEMS); dirty = True
                elif sc == 81:  # DOWN
                    sel = (sel + 1) % len(ITEMS); dirty = True
                elif sc == 40:  # RETURN = 修改当前项
                    k, _zn, _en, opts, _d = ITEMS[sel]
                    vals[k] = opts[(opts.index(vals[k]) + 1) % len(opts)]
                    dirty = True
        if joy:
            for b in range(18):
                cur = sdl.SDL_JoystickGetButton(joy, b)
                if cur and not prev[b]:
                    if b == 1 and False:  # 物理 B(0?) 不用，占位
                        pass
                    if b == 13:  # up
                        sel = (sel - 1) % len(ITEMS); dirty = True
                    elif b == 14:  # down
                        sel = (sel + 1) % len(ITEMS); dirty = True
                    elif b == 1:  # 物理 A（码 1）：修改当前项
                        k, _zn, _en, opts, _d = ITEMS[sel]
                        vals[k] = opts[(opts.index(vals[k]) + 1) % len(opts)]
                        dirty = True
                    elif b == 0:  # 物理 B（码 0）：返回
                        running = False
                prev[b] = cur
        if dirty:
            draw()
            dirty = False
        sdl.SDL_Delay(20)

    save_settings(vals)
    apply_settings(vals)
    # 清理
    for t in (title_tex, hint_tex):
        if t: sdl.SDL_DestroyTexture(t)
    for lt, _lw, _lh, vts in row_tex:
        if lt: sdl.SDL_DestroyTexture(lt)
        for vt, _vw, _vh in vts:
            if vt: sdl.SDL_DestroyTexture(vt)
    if fb is not None:
        fb.close()
    else:
        if font: ttf.TTF_CloseFont(font)
        if font_small: ttf.TTF_CloseFont(font_small)
    if ren: sdl.SDL_DestroyRenderer(ren)
    if win: sdl.SDL_DestroyWindow(win)
    sdl.SDL_Quit()
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--show", action="store_true")
    args = ap.parse_args()
    if args.show:
        return show()
    return run_menu()


if __name__ == "__main__":
    sys.exit(main())
