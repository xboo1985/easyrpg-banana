#!/usr/bin/env python3
"""EasyRPG 游戏选择器 (BananaOS 商店应用)。

纯 Python 标准库 + ctypes 调系统 SDL2/TTF，无需编译。
渲染策略（实测修正）：单窗口全屏 + PRESENTVSYNC、文本纹理预渲染缓存、
只有选择变化时才重绘 —— 避免逐帧重绘导致的闪烁/卡顿。
手柄（方向键选、A 启动、B 退出）/键盘同样可用。
启动游戏：交接给系统 /usr/libexec/banana/run-retroarch easyrpg <游戏>，
核心从 /data/retroarch/cores/easyrpg_libretro.so 加载（应用自带，install.sh 负责安装）。

用法：
  easyrpg-picker.py [--list] [--check] [游戏路径]
    --list   只打印扫描到的游戏列表（无头测试用）
    --check  只打印环境自检结果（无头测试用）
    游戏路径 直接启动该游戏（命令行传 ldb/zip/lzh/easyrpg 均可）
"""
import argparse
import ctypes
import os
import sys
import time

APP_DIR = os.path.dirname(os.path.abspath(__file__))
CORE_DIR = "/data/retroarch/cores"
CORE_NAME = "easyrpg_libretro.so"
FONT_PATH = "/usr/share/banana/rnds/fonts/fusion-pixel-12px-proportional-zh_hans.ttf"
ROMS_DIRS = [
    "/data/roms/EASYRPG",
    "/run/sd2/Roms/EASYRPG",
    "/data/roms/easyrpg",
    "/run/sd2/roms/easyrpg",
]
RUN_RETROARCH = "/usr/libexec/banana/run-retroarch"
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
    return None


def tr(zh, en):
    return zh if (saved_lang() or "zh") == "zh" else en


def scan_games():
    """扫描两个卡的 EASYRPG 目录：压缩包型 + 顶层文件夹型游戏。

    - 压缩包型：递归扫描 .zip / .lzh / .easyrpg / .squashfs / .sqsh。
    - 文件夹型：只认 ROMS 顶层目录里含 RPG_RT.ldb 的游戏文件夹，
      显示为 RPG_RT.ini 里的 GameTitle 或文件夹名，不显示 .ldb 后缀。
    - 所有以 '.' 开头的隐藏/缓存目录（.easyrpg-sqcache、.easyrpg-zipcache、
      .mnt 等）一律跳过：里面的 RPG_RT.ldb 是解压缓存，不是独立游戏。

    exFAT 大小写不敏感：/data/roms/EASYRPG 与 /data/roms/easyrpg 是同一目录，
    故按 (dev, ino) 去重，避免同一游戏出现两次。
    """
    games = []
    seen = set()
    archive_exts = (".zip", ".lzh", ".easyrpg", ".squashfs", ".sqsh")

    def add(name, path):
        try:
            st = os.stat(path)
            key = (st.st_dev, st.st_ino)
        except OSError:
            key = path
        if key in seen:
            return
        seen.add(key)
        games.append((name, path))

    for base in ROMS_DIRS:
        if not os.path.isdir(base):
            continue
        # 1) 压缩包型游戏（跳过隐藏/缓存目录）。
        for root, dirs, files in os.walk(base):
            dirs[:] = sorted(d for d in dirs if not d.startswith("."))
            for f in sorted(files):
                if not f.lower().endswith(archive_exts):
                    continue
                p = os.path.join(root, f)
                add(os.path.splitext(f)[0], p)
        # 2) 顶层文件夹型游戏：目录内存在 RPG_RT.ldb 才收录。
        try:
            top = sorted(os.listdir(base))
        except OSError:
            continue
        for d in top:
            if d.startswith("."):
                continue
            folder = os.path.join(base, d)
            if not os.path.isdir(folder):
                continue
            try:
                ldb = next((os.path.join(folder, f) for f in sorted(os.listdir(folder))
                            if f.lower() == "rpg_rt.ldb" and os.path.isfile(os.path.join(folder, f))), None)
            except OSError:
                continue
            if ldb:
                add(display_name(folder, os.path.basename(ldb)), ldb)
    return games


_GBK_TABLE = None


def _gbk_table():
    """加载随应用分发的 GBK->Unicode 映射表（设备 Python 无 CJK 编解码器）。"""
    global _GBK_TABLE
    if _GBK_TABLE is not None:
        return _GBK_TABLE
    _GBK_TABLE = {}
    try:
        import struct
        import zlib
        # The Store package ships the table under assets/; older installs may
        # have it next to the picker. Accept either location.
        blob = None
        for rel in ("gbk_table.bin", "assets/gbk_table.bin"):
            path = os.path.join(APP_DIR, rel)
            if os.path.isfile(path):
                blob = zlib.decompress(open(path, "rb").read())
                break
        if blob is not None:
            for off in range(0, len(blob), 6):
                k, v = struct.unpack_from("<IH", blob, off)
                _GBK_TABLE[k] = v
    except Exception:
        pass
    return _GBK_TABLE


def _decode_gbk(data):
    """纯 Python GBK 解码：ASCII 直通，双字节查内嵌表。任一字节对不在表中返回 None。"""
    table = _gbk_table()
    out = []
    i = 0
    while i < len(data):
        b = data[i]
        if b < 0x80:
            out.append(chr(b))
            i += 1
        elif i + 1 < len(data):
            cp = table.get((b << 8) | data[i + 1])
            if cp is None:
                return None
            out.append(chr(cp))
            i += 2
        else:
            return None
    return "".join(out)


def _decode_sjis(data):
    """尽力 Shift-JIS 解码：半角片假名(0xA1-0xDF)直通映射，全角双字节查不到视为失败。

    注：全角映射表未随应用分发（日文原版标题通常为 ASCII 或片假名），
    失败时上层回退到目录名。
    """
    out = []
    i = 0
    while i < len(data):
        b = data[i]
        if b < 0x80:
            out.append(chr(b))
            i += 1
        elif 0xA1 <= b <= 0xDF:
            out.append(chr(0xFF61 + (b - 0xA1)))
            i += 1
        elif i + 1 < len(data) and (0x81 <= b <= 0x9F or 0xE0 <= b <= 0xFC):
            return None  # 全角双字节无表，走回退
        else:
            return None
    return "".join(out)


def _looks_sane(s):
    """标题健全性检查：无替换符、无控制字符、无半角片假名大面积出现。"""
    if not s:
        return False
    bad = 0
    half_kana = 0
    for ch in s:
        o = ord(ch)
        if o == 0xFFFD or o < 0x20:
            bad += 1
        elif 0xFF61 <= o <= 0xFF9F:
            half_kana += 1
    if bad:
        return False
    # 半角片假名占比过高多半是用错编码解出的乱码
    if half_kana and half_kana * 2 >= len(s.strip()):
        return False
    return True


def _decode_title(raw):
    """按 UTF-8 -> GBK -> Shift-JIS 顺序尝试，返回第一个健全的解码结果。"""
    if raw is None:
        return None
    for dec in (lambda b: b.decode("utf-8"),
                _decode_gbk,
                _decode_sjis):
        try:
            s = dec(raw)
        except Exception:
            continue
        if s is not None and _looks_sane(s):
            return s.strip()
    return None


def display_name(game_dir, ldb_file):
    ini = os.path.join(game_dir, "RPG_RT.ini")
    try:
        with open(ini, "rb") as fh:
            for line in fh:
                if line.lower().startswith(b"gametitle="):
                    raw = line.split(b"=", 1)[1].strip().strip(b"\r\n\x00")
                    t = _decode_title(raw)
                    if t:
                        return t
                    break
    except OSError:
        pass
    return os.path.basename(game_dir) or ldb_file


def check_env():
    lines = []
    core = os.path.join(CORE_DIR, CORE_NAME)
    lines.append("core %s : %s" % (core, "ok" if os.path.isfile(core) else "MISSING (run install.sh)"))
    lines.append("launcher %s : %s" % (RUN_RETROARCH, "ok" if os.path.isfile(RUN_RETROARCH) else "MISSING"))
    lines.append("font %s : %s" % (FONT_PATH, "ok" if os.path.isfile(FONT_PATH) else "MISSING"))
    for d in ROMS_DIRS:
        if os.path.isdir(d):
            lines.append("romdir %s : ok" % d)
    return lines


def launch(game_path):
    """启动游戏（普通进程/子进程方式，不 exec 替换自身）。

    游戏以子进程方式运行（不 exec 替换选择器进程）：选择器在游戏返回后
    重新打开列表；游戏内长按 Select 约 1 秒则由守护写重启标记并终止游戏，
    launch-game.sh 立即用同一路径重新拉起（重启游戏，不回列表/前端）。
    子进程路径（launch-game.sh）内部已用 setsid 独立启动 RetroArch，
    守护只向游戏 PID 发信号，不伤会话。
    """
    import subprocess
    helper = os.path.join(APP_DIR, "launch-game.sh")
    if os.path.isfile(helper):
        # 子进程起游戏；等待它退出后回选择器重开列表（EasyRPG 主页）
        subprocess.run(["/bin/sh", helper, game_path])
        return
    core = os.path.join(CORE_DIR, CORE_NAME)
    cfg = "/data/retroarch/retroarch.cfg"
    if os.path.isfile(core) and os.path.isfile(cfg):
        env = dict(os.environ)
        env["HOME"] = "/data/retroarch"
        env["XDG_CONFIG_HOME"] = "/data/retroarch"
        drv_cfg = "/tmp/easyrpg-picker-drivers.cfg"
        try:
            with open(drv_cfg, "w") as fh:
                # quit_on_close_content: closing content in game quits RetroArch
                # straight back to the picker list (same as launch-game.sh)
                fh.write('video_driver = "gl"\naudio_driver = "alsa"\ninput_driver = "udev"\nquit_on_close_content = "true"\n')
        except OSError:
            drv_cfg = None
        argv = ["/usr/bin/retroarch", "--config", cfg]
        if drv_cfg:
            argv += ["--appendconfig", drv_cfg]
        argv += ["-L", core, game_path]
        subprocess.run(argv, env=env)
        return
    subprocess.run([RUN_RETROARCH, "easyrpg", game_path])


# ---------------- SDL 界面（ctypes） ----------------

class Color(ctypes.Structure):
    _fields_ = [("r", ctypes.c_ubyte), ("g", ctypes.c_ubyte), ("b", ctypes.c_ubyte), ("a", ctypes.c_ubyte)]


class Rect(ctypes.Structure):
    _fields_ = [("x", ctypes.c_int), ("y", ctypes.c_int), ("w", ctypes.c_int), ("h", ctypes.c_int)]


VP = ctypes.c_void_p


class SurfHead(ctypes.Structure):
    # SDL_Surface: flags(u32) format*(8) w(i32) h(i32) —— 宽高在偏移 12/16
    _fields_ = [("flags", ctypes.c_uint32), ("format", VP), ("w", ctypes.c_int), ("h", ctypes.c_int)]


def load_sdl():
    sdl = ctypes.CDLL("libSDL2-2.0.so.0")
    ttf = ctypes.CDLL("libSDL2_ttf-2.0.so.0")
    # 关键：所有返回指针的函数必须声明 restype，否则 64 位指针被截断 -> 段错误
    for fn in ("SDL_CreateWindow", "SDL_CreateRenderer", "SDL_CreateTextureFromSurface", "SDL_JoystickOpen"):
        getattr(sdl, fn).restype = VP
    for fn in ("TTF_OpenFont", "TTF_RenderUTF8_Blended"):
        getattr(ttf, fn).restype = VP
    ttf.TTF_OpenFont.argtypes = [ctypes.c_char_p, ctypes.c_int]
    ttf.TTF_RenderUTF8_Blended.argtypes = [VP, ctypes.c_char_p, Color]
    ttf.TTF_SizeUTF8.restype = ctypes.c_int
    ttf.TTF_SizeUTF8.argtypes = [VP, ctypes.c_char_p, ctypes.POINTER(ctypes.c_int), ctypes.POINTER(ctypes.c_int)]
    sdl.SDL_CreateWindow.argtypes = [ctypes.c_char_p, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_uint32]
    sdl.SDL_CreateRenderer.argtypes = [VP, ctypes.c_int, ctypes.c_uint32]
    sdl.SDL_CreateTextureFromSurface.argtypes = [VP, VP]
    sdl.SDL_RenderCopy.argtypes = [VP, VP, VP, ctypes.POINTER(Rect)]
    sdl.SDL_JoystickOpen.argtypes = [ctypes.c_int]
    sdl.SDL_PollEvent.argtypes = [VP]
    sdl.SDL_PollEvent.restype = ctypes.c_int
    sdl.SDL_WaitEventTimeout.argtypes = [VP, ctypes.c_int]
    sdl.SDL_WaitEventTimeout.restype = ctypes.c_int
    sdl.SDL_SetRenderDrawColor.argtypes = [VP, ctypes.c_ubyte, ctypes.c_ubyte, ctypes.c_ubyte, ctypes.c_ubyte]
    sdl.SDL_RenderClear.argtypes = [VP]
    sdl.SDL_RenderPresent.argtypes = [VP]
    sdl.SDL_RenderFillRect.argtypes = [VP, ctypes.POINTER(Rect)]
    sdl.SDL_DestroyTexture.argtypes = [VP]
    sdl.SDL_FreeSurface.argtypes = [VP]
    sdl.SDL_DestroyWindow.argtypes = [VP]
    sdl.SDL_DestroyRenderer.argtypes = [VP]
    sdl.SDL_Delay.argtypes = [ctypes.c_uint32]
    sdl.SDL_JoystickClose.argtypes = [VP]
    ttf.TTF_CloseFont.argtypes = [VP]
    # SDL_ttf >= 2.0.18: composite font fallback (Latin = Pixelify, CJK =
    # Fusion).  Older builds simply won't expose this symbol; banana_ui handles
    # that case, so this is safe on every image.
    if hasattr(ttf, "TTF_AddFallbackFont"):
        ttf.TTF_AddFallbackFont.argtypes = [VP, VP]
        ttf.TTF_AddFallbackFont.restype = None
    ttf.TTF_Quit.argtypes = []
    sdl.SDL_Quit.argtypes = []
    sdl.SDL_Init(0x00000020 | 0x00002000 | 0x00000200)  # VIDEO | JOYSTICK | GAMECONTROLLER
    ttf.TTF_Init()
    return sdl, ttf


class DisplayMode(ctypes.Structure):
    # SDL_DisplayMode: format(u32) w(i32) h(i32) refresh_rate(i32) driverdata*
    _fields_ = [("format", ctypes.c_uint32), ("w", ctypes.c_int),
                ("h", ctypes.c_int), ("refresh_rate", ctypes.c_int),
                ("driverdata", VP)]


def display_size(sdl):
    """Query the active panel resolution (RG DS 640x480, RG DS Plus 1024x768)."""
    try:
        sdl.SDL_GetCurrentDisplayMode.argtypes = [ctypes.c_int, ctypes.POINTER(DisplayMode)]
        sdl.SDL_GetCurrentDisplayMode.restype = ctypes.c_int
        mode = DisplayMode()
        if sdl.SDL_GetCurrentDisplayMode(0, ctypes.byref(mode)) == 0 and mode.w >= 320 and mode.h >= 240:
            return mode.w, mode.h
    except Exception as e:
        print("display mode query failed, using 1024x768:", e, file=sys.stderr)
    return 1024, 768


def set_logical_size(sdl, ren, w=1024, h=768):
    """Keep UI code in 1024x768 logical coordinates; SDL scales to the panel."""
    try:
        sdl.SDL_RenderSetLogicalSize.argtypes = [VP, ctypes.c_int, ctypes.c_int]
        sdl.SDL_RenderSetLogicalSize.restype = ctypes.c_int
        return sdl.SDL_RenderSetLogicalSize(ren, w, h)
    except Exception as e:
        print("SDL_RenderSetLogicalSize unavailable:", e, file=sys.stderr)
        return -1


def text_pixel_width(ttf, font, text):
    """Measure UTF-8 text with SDL_ttf; fall back to a conservative estimate."""
    try:
        w = ctypes.c_int(0)
        h = ctypes.c_int(0)
        if ttf.TTF_SizeUTF8(font, text.encode("utf-8"), ctypes.byref(w), ctypes.byref(h)) == 0:
            return max(0, w.value)
    except Exception:
        pass
    return len(text) * 20


def fit_text(ttf, font, text, max_width):
    """Return text shortened with ASCII ellipsis so it fits max_width pixels."""
    if text_pixel_width(ttf, font, text) <= max_width:
        return text
    lo, hi = 0, len(text)
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if text_pixel_width(ttf, font, text[:mid] + "...") <= max_width:
            lo = mid
        else:
            hi = mid - 1
    return text[:lo].rstrip() + "..."


def make_texture(sdl, ttf, renderer, font, text, color=(235, 235, 235)):
    """Cached text as RGBA8888 bytes (rendered once by SDL_ttf)."""
    return renderer.text_tex(font, text, color)


def draw_tex(sdl, tex, x, y, w, h):
    if isinstance(tex, tuple):
        sdl._ren.blit_tex(tex, x, y, w, h)
    else:
        sdl._ren.blit_tex((tex, w, h), x, y, w, h)


def fill_rect(sdl, x, y, w, h, color):
    sdl._ren.fill(x, y, w, h, color)


def draw_border(sdl, x, y, w, h, color, thick=2):
    sdl._ren.border(x, y, w, h, color, thick)


def game_kind(path):
    low = path.lower()
    if low.endswith(".ldb"):
        return "folder"
    if low.endswith(".squashfs") or low.endswith(".sqsh"):
        return "squashfs"
    if low.endswith(".lzh"):
        return "LZH"
    if low.endswith(".zip"):
        return "ZIP"
    if low.endswith(".easyrpg"):
        return "EasyRPG"
    return os.path.splitext(low)[1].lstrip(".").upper() or "game"


def card_label(path):
    if path.startswith("/run/sd2/"):
        return "SD2"
    if path.startswith("/data/"):
        return "SD1"
    return "ROM"



# --- Dual-screen EasyRPG app UI (PocketMZ library + BananaOS profile) ------
# Upper screen: cover grid, filter chips, selection accent (PocketMZ layout).
# Lower screen: selected game detail + physical key-cap action bar.
# Gameplay / core / launch-game.sh are untouched.

FILTERS = ("all", "sd1", "sd2")


def _filter_label(key, lang):
    if lang == "en":
        return {"all": "ALL", "sd1": "SD1", "sd2": "SD2"}[key]
    return {"all": "全部", "sd1": "卡1", "sd2": "卡2"}[key]


def _has_art(cov):
    """True when a cover has a real title image (not auto-cover's flat gradient)."""
    data, w, h = cov
    if not data or w < 32 or h < 32:
        return False
    s = [tuple(data[(y * w + x) * 4: (y * w + x) * 4 + 3])
         for y in range(0, min(h, 260), 6) for x in range(0, w, 6)]
    n = len(s)
    mu = [sum(v[i] for v in s) / n for i in range(3)]
    var = [sum((v[i] - mu[i]) ** 2 for v in s) / n for i in range(3)]
    return max(var) > 400


def _cover_path(name, path):
    """Match the auto-cover PNG generated by bin/auto-cover.py."""
    if path.lower().endswith(".ldb"):
        stem = os.path.basename(os.path.dirname(path))
    else:
        stem = os.path.splitext(os.path.basename(path))[0]
    return os.path.join(APP_DIR, "covers", stem + ".png")


def run_ui(games):
    import banana_appds
    import banana_ui
    import gameinfo
    db = gameinfo.load()

    # First launch: language picker on both panels, before taking SHM/DRM again.
    if saved_lang() is None:
        try:
            banana_appds.pick_language_dual()
        except Exception as e:
            print("dual language pick failed, default zh:", e, file=sys.stderr)
            try:
                import langpick
                langpick.save_lang("zh")
            except Exception:
                pass

    disp = banana_appds.AppDisplay()
    sdl, ttf, ren = disp.sdl, disp.ttf, disp.ren
    W, H = banana_appds.W, banana_appds.H
    # banana_ui.panel() expects these helpers bound to the sdl object.
    sdl.fill_rect = lambda _s, x, y, w, h, c: fill_rect(sdl, x, y, w, h, c)
    sdl.draw_border = lambda _s, x, y, w, h, c, t=2: draw_border(sdl, x, y, w, h, c, t)

    try:
        fb = banana_ui.FontBook(ttf)
        font = fb.open(18, medium=True) or ttf.TTF_OpenFont(FONT_PATH.encode("utf-8"), 18)
        font_big = fb.open(22, medium=True) or font
        font_small = fb.open(13) or ttf.TTF_OpenFont(FONT_PATH.encode("utf-8"), 13)
        font_key = fb.open(14, medium=True) or font_small
        font_desc = fb.open(15) or font_small
    except Exception as e:
        print("banana_ui fonts unavailable, using Fusion:", e, file=sys.stderr)
        fb = None
        font = ttf.TTF_OpenFont(FONT_PATH.encode("utf-8"), 18)
        font_big = font
        font_small = ttf.TTF_OpenFont(FONT_PATH.encode("utf-8"), 13)
        font_key = font_small
        font_desc = ttf.TTF_OpenFont(FONT_PATH.encode("utf-8"), 15)

    try:
        pal = banana_ui.Palette()
    except Exception as e:
        print("banana_ui palette unavailable, using fallback:", e, file=sys.stderr)
        pal = None

    BG = pal.bg if pal else (23, 22, 28)
    PANEL = pal.panel if pal else (23, 22, 28)
    BAND = pal.band if pal else (58, 53, 64)
    EDGE = pal.edge if pal else (232, 226, 211)
    LINE = pal.line if pal else (138, 131, 116)
    INK = pal.ink if pal else (241, 237, 226)
    MUTED = pal.muted if pal else (163, 157, 142)
    ACCENT = pal.accent if pal else (240, 180, 41)
    ON_ACCENT = pal.on_accent if pal else (23, 22, 28)
    LIGHT_ACC = pal.accent_light if pal else (255, 230, 138)
    SHADOW = (0, 0, 0) if (pal is None or pal.base == "dark") else (58, 46, 20)
    KBD_BG = (241, 237, 226) if (pal is None or pal.base == "dark") else (58, 52, 44)
    KBD_INK = (23, 22, 28) if (pal is None or pal.base == "dark") else (242, 246, 250)
    NAME_PLATE = (38, 34, 25) if (pal is None or pal.base == "dark") else (232, 226, 211)
    NAME_INK = INK if (pal is None or pal.base == "dark") else (42, 38, 32)
    DARK_BG = (30, 28, 36) if (pal is None or pal.base == "dark") else (226, 220, 208)

    lang = saved_lang()
    joy = sdl.SDL_JoystickOpen(0)
    sdl.SDL_JoystickGetButton.restype = ctypes.c_uint8
    sdl.SDL_JoystickGetButton.argtypes = [VP, ctypes.c_int]
    sdl.SDL_JoystickGetAxis.restype = ctypes.c_int16
    sdl.SDL_JoystickGetAxis.argtypes = [VP, ctypes.c_int]
    sdl.SDL_NumJoysticks.restype = ctypes.c_int
    sdl.SDL_NumJoysticks.argtypes = []
    if not joy:
        for _i in range(sdl.SDL_NumJoysticks()):
            joy = sdl.SDL_JoystickOpen(_i)
            if joy:
                break

    try:
        _ver = open(os.path.join(APP_DIR, "VERSION"), encoding="utf-8").read().strip()
    except OSError:
        _ver = "0.8.0"
    tex_brand = make_texture(sdl, ttf, ren, font, "EASYRPG", NAME_INK)
    tex_ver = make_texture(sdl, ttf, ren, font_small, "v" + _ver, MUTED)
    tex_info = make_texture(sdl, ttf, ren, font,
                            tr("游戏信息", "GAME INFO"), NAME_INK)
    tex_filters = [_filter_label(f, lang) for f in FILTERS]
    # Pre-render both normal and selected chip text (no allocation in draw loop).
    tex_filter = [(make_texture(sdl, ttf, ren, font_small, s, INK),
                   make_texture(sdl, ttf, ren, font_small, s, ON_ACCENT))
                  for s in tex_filters]
    tex_count = make_texture(sdl, ttf, ren, font_small,
                             tr("%d 个游戏" % len(games), "%d games" % len(games)), MUTED)
    tex_hint_a = make_texture(sdl, ttf, ren, font_small, tr("启动", "LAUNCH"), INK)
    tex_hint_y = make_texture(sdl, ttf, ren, font_small, tr("设置", "SETTINGS"), INK)
    tex_hint_x = make_texture(sdl, ttf, ren, font_small, tr("筛选", "FILTER"), INK)
    tex_hint_b = make_texture(sdl, ttf, ren, font_small, tr("双按 B 退出", "2x B exit"), INK)
    tex_empty = make_texture(sdl, ttf, ren, font_small,
                             tr("这个分类还没有游戏，按 X 切换分类。",
                                "No games in this filter. Press X to switch."), MUTED)
    key_tex = {k: make_texture(sdl, ttf, ren, font_key, k, KBD_INK)
               for k in ("A", "Y", "X", "B")}

    # Lazy per-game assets: only the games on the current page are decoded,
    # scaled and text-rendered (cached afterwards). Keeps startup constant-time
    # even with a full 100+ game SD2 library.
    card_cache = {}

    def ensure(gi):
        c = card_cache.get(gi)
        if c is not None:
            return c
        name, path = games[gi]
        badge = "%s · %s" % (game_kind(path), card_label(path))
        fitted = fit_text(ttf, font, name, 170)
        label_n = make_texture(sdl, ttf, ren, font_small, fitted, INK)
        label_s = make_texture(sdl, ttf, ren, font_small, fitted, ON_ACCENT)
        bdg_n = make_texture(sdl, ttf, ren, font_small,
                             fit_text(ttf, font_small, badge, 172), MUTED)
        bdg_s = make_texture(sdl, ttf, ren, font_small,
                             fit_text(ttf, font_small, badge, 172), ON_ACCENT)
        entry = db.get(name) or {}
        ip = gameinfo.icon_path(entry)
        icov = disp.load_image(ip) if ip else (b"", 0, 0)
        cov = disp.scale_image(icov, 182, 96, cover=True) if icov[0] else (b"", 0, 0)
        lines = gameinfo.wrap_lines(disp, font_desc, entry.get("desc", ""), 568, max_lines=9)
        info = [disp.text_tex(font_desc, ln, INK) for ln in lines]
        src = {"25game": "25game", "moegirl": "萌娘百科", "bangumi": "Bangumi",
               "baidu": "百度百科", "local": "本地资料"}.get(entry.get("source", "local"), "本地资料")
        meta = " · ".join(x for x in (entry.get("author"), entry.get("orig"), src) if x)
        c = {"item": ((label_n, label_s), (bdg_n, bdg_s)),
             "icon": cov, "lines": info,
             "meta": fit_text(ttf, font_small, meta, 588)}
        card_cache[gi] = c
        return c

    CAPS = [
        ("A", tex_hint_a, 24, 430, "launch"),
        ("Y", tex_hint_y, 164, 430, "settings"),
        ("X", tex_hint_x, 316, 430, "filter"),
        ("B", tex_hint_b, 456, 430, "back"),
    ]

    def draw_background():
        disp.fill_bg(BG, BAND)

    def draw_key_bar():
        fill_rect(sdl, 0, 422, W, 44, PANEL)
        fill_rect(sdl, 0, 422, W, 2, LINE)
        for letter, label, x, y, _act in CAPS:
            fill_rect(sdl, x + 2, y + 2, 28, 28, SHADOW)
            fill_rect(sdl, x, y, 28, 28, KBD_BG)
            draw_border(sdl, x, y, 28, 28, (11, 10, 13), 2)
            kt, kw, kh = key_tex[letter]
            draw_tex(sdl, kt, x + (28 - kw) // 2, y + (28 - kh) // 2 - 1, kw, kh)
            draw_tex(sdl, label[0], x + 36, y + 7, label[1], label[2])

    def plate(x, y, w, h, selected=False, edge=3, band=8, low=4, shadow=3):
        if pal:
            banana_ui.panel(sdl, x, y, w, h, pal, selected=selected,
                            edge=edge, band=band, low=low,
                            shadow=shadow if selected else (0 if edge <= 1 else shadow))
        else:
            if shadow:
                fill_rect(sdl, x + shadow, y + shadow, w, h, SHADOW)
            fill_rect(sdl, x, y, w, h, ACCENT if selected else PANEL)
            fill_rect(sdl, x, y, w, band, LIGHT_ACC if selected else BAND)
            fill_rect(sdl, x, y + h - low, w, low, (11, 10, 13))
            draw_border(sdl, x, y, w, h, LIGHT_ACC if selected else EDGE, edge)

    def draw_top():
        draw_background()
        # Name plate, PocketMZ-style filter chips, count.
        plate(16, 14, 168, 32, edge=2, band=5, low=3, shadow=2)
        fill_rect(sdl, 18, 16, 164, 26, NAME_PLATE)
        draw_tex(sdl, tex_brand[0], 28, 20, tex_brand[1], tex_brand[2])
        draw_tex(sdl, tex_ver[0], 28 + tex_brand[1] + 10, 23,
                 tex_ver[1], tex_ver[2])

        fx = 192
        for i, pair in enumerate(tex_filter):
            cw = 68 if lang == "zh" else 60
            on = (i == filter_idx)
            plate(fx, 14, cw, 32, selected=on, edge=2, band=5, low=3,
                  shadow=2 if on else 0)
            t = pair[1] if on else pair[0]
            draw_tex(sdl, t[0], fx + (cw - t[1]) // 2, 23, t[1], t[2])
            fx += cw + 8

        if tex_count[0]:
            draw_tex(sdl, tex_count[0], W - 16 - tex_count[1], 24,
                     tex_count[1], tex_count[2])
        fill_rect(sdl, 16, 54, W - 32, 2, LINE)

        visible = shown()
        if not visible:
            draw_tex(sdl, tex_empty[0], (W - tex_empty[1]) // 2,
                     220, tex_empty[1], tex_empty[2])
            return

        # PocketMZ three-column cover grid, 2 rows per page.
        gx, gy, cw, ch, gap_x, gap_y = 20, 62, 192, 168, 12, 10
        start = page * 6
        for slot, gi in enumerate(visible[start:start + 6]):
            col, row = slot % 3, slot // 3
            x, y = gx + col * (cw + gap_x), gy + row * (ch + gap_y)
            sel = (gi == idx)
            plate(x, y, cw, ch, selected=sel, edge=3 if sel else 1,
                  band=6 if sel else 4, low=4 if sel else 3,
                  shadow=3 if sel else 0)
            cx, cy, cvw, cvh = x + 5, y + 8, cw - 10, 96
            card = ensure(gi)
            cov = card["icon"]
            if cov[0]:
                disp.blit_fast(cov, cx, cy)
            else:
                fill_rect(sdl, cx, cy, cvw, cvh, DARK_BG)
                nm = fit_text(ttf, font, games[gi][0], cvw - 16)
                t = make_texture(sdl, ttf, ren, font, nm, INK)
                draw_tex(sdl, t[0], cx + 8, cy + (cvh - t[2]) // 2, t[1], t[2])
                sdl.SDL_DestroyTexture(t[0])
            (label_n, label_s), (bdg_n, bdg_s) = card["item"]
            label, bdg = (label_s, bdg_s) if sel else (label_n, bdg_n)
            draw_tex(sdl, label[0], x + 8, y + 110, label[1], label[2])
            draw_tex(sdl, bdg[0], x + 8, y + 138, bdg[1], bdg[2])
        pages = max(1, (len(visible) + 5) // 6)
        if pages > 1:
            for p in range(pages):
                fill_rect(sdl, W // 2 - pages * 7 + p * 14, 440, 10, 4,
                          ACCENT if p == page else LINE)

    def draw_bottom():
        draw_background()
        plate(16, 14, 156, 30, edge=2, band=5, low=3, shadow=2)
        fill_rect(sdl, 18, 16, 152, 24, NAME_PLATE)
        draw_tex(sdl, tex_info[0], 26, 19, tex_info[1], tex_info[2])
        visible = shown()
        pos = (visible.index(idx) + 1) if idx in visible else 0
        pos_tex = make_texture(sdl, ttf, ren, font_small,
                               "%d / %d" % (pos, len(visible)), MUTED)
        draw_tex(sdl, pos_tex[0], W - 16 - pos_tex[1], 22, pos_tex[1], pos_tex[2])
        sdl.SDL_DestroyTexture(pos_tex[0])
        fill_rect(sdl, 16, 50, W - 32, 2, LINE)

        if not visible or idx >= len(games):
            draw_tex(sdl, tex_empty[0], (W - tex_empty[1]) // 2,
                     220, tex_empty[1], tex_empty[2])
            draw_key_bar()
            return
        name, path = games[idx]
        d_title = make_texture(sdl, ttf, ren, font_big,
                               fit_text(ttf, font_big, name, 592), INK)
        draw_tex(sdl, d_title[0], 24, 58, d_title[1], d_title[2])
        sdl.SDL_DestroyTexture(d_title[0])
        card = ensure(idx)
        if card["meta"]:
            d_meta = make_texture(sdl, ttf, ren, font_small, card["meta"], ACCENT)
            draw_tex(sdl, d_meta[0], 24, 88, d_meta[1], d_meta[2])
            sdl.SDL_DestroyTexture(d_meta[0])
        # Synopsis panel (BananaOS profile: 3px border, top band, hard shadow).
        plate(20, 112, 600, 286, edge=3, band=6, low=4, shadow=3)
        y = 126
        for tex in card["lines"]:
            draw_tex(sdl, tex[0], 34, y, tex[1], tex[2])
            y += 24
        badge = "%s · %s" % (game_kind(path), card_label(path))
        d_badge = make_texture(sdl, ttf, ren, font_small,
                               fit_text(ttf, font_small, badge, 592), MUTED)
        draw_tex(sdl, d_badge[0], 24, 402, d_badge[1], d_badge[2])
        sdl.SDL_DestroyTexture(d_badge[0])
        draw_key_bar()

    def shown():
        f = FILTERS[filter_idx]
        if f == "all":
            return list(range(len(games)))
        return [i for i, (_n, p) in enumerate(games) if card_label(p).lower() == f]

    BTN_A, BTN_B = 1, 0
    BTN_SELECT, BTN_START = 8, 9
    BTN_UP, BTN_DOWN, BTN_LEFT, BTN_RIGHT = 13, 14, 15, 16
    BTN_HOME = 10
    BTN_X, BTN_Y = 2, 3
    filter_idx = 0
    page = 0
    idx = 0
    chosen = None
    open_settings = False
    running = True
    dirty = True
    ev = ctypes.create_string_buffer(128)
    prev_btn = [0] * 18
    axis_latched = 0
    home_since = None
    b_first_at = None

    def do_action(act):
        nonlocal chosen, open_settings, running, dirty, filter_idx, page, idx, b_first_at
        if act == "launch" and games and idx < len(games):
            chosen = games[idx][1]
            running = False
        elif act == "settings":
            open_settings = True
            running = False
        elif act == "filter":
            filter_idx = (filter_idx + 1) % len(FILTERS)
            v = shown()
            page, idx = 0, (v[0] if v else 0)
            dirty = True
        elif act == "back":
            now = time.monotonic()
            if b_first_at is not None and now - b_first_at <= 0.5:
                running = False
            else:
                b_first_at = now

    def move(delta):
        nonlocal idx, page, dirty
        vis = shown()
        if not vis:
            return
        pos = vis.index(idx) if idx in vis else 0
        pos = (pos + delta) % len(vis)
        idx = vis[pos]
        page = pos // 6
        dirty = True

    while running:
        # Headless one-shot render check (EASYRPG_APPDS_ONESHOT=1): draw both
        # panels once and exit, without touching input or the game path.
        if os.environ.get("EASYRPG_APPDS_ONESHOT") == "1":
            disp.present(draw_top, draw_bottom)
            chosen = None
            running = False
            break
        while sdl.SDL_PollEvent(ev):
            etype = ctypes.cast(ev, ctypes.POINTER(ctypes.c_uint32)).contents.value
            if etype == 0x100:
                running = False
            elif etype == 0x301:
                sc = ctypes.cast(ev[16:20], ctypes.POINTER(ctypes.c_int32)).contents.value
                if sc == 40 and games:
                    chosen = games[idx][1]; running = False
                elif sc == 41:
                    running = False
                elif sc == 82:
                    move(-3)
                elif sc == 81:
                    move(3)
        if not running:
            break

        # Bottom-panel touch: key caps + large cover (tap to launch).
        t = disp.touch()
        if t and t[2] == 1:
            tx, ty, _tt = t
            handled = False
            for letter, _lbl, x, y, act in CAPS:
                if x <= tx < x + 116 and y <= ty < y + 34:
                    do_action(act)
                    handled = True
                    break
            if not handled and 20 <= tx < 620 and 58 <= ty < 342:
                do_action("launch")
        if not running:
            break

        if joy:
            cur_btn = [sdl.SDL_JoystickGetButton(joy, b) for b in range(len(prev_btn))]
            if cur_btn[BTN_B] and not prev_btn[BTN_B]:
                now = time.monotonic()
                if b_first_at is not None and now - b_first_at <= 0.5:
                    running = False
                else:
                    b_first_at = now
            elif b_first_at is not None and time.monotonic() - b_first_at > 0.5:
                b_first_at = None
            if cur_btn[BTN_HOME]:
                if home_since is None:
                    home_since = time.monotonic()
                elif time.monotonic() - home_since >= 0.8:
                    running = False
            else:
                home_since = None
            for b in range(len(prev_btn)):
                cur = cur_btn[b]
                if cur and not prev_btn[b] and running:
                    if b == BTN_Y:
                        open_settings = True
                        running = False
                    elif b == BTN_X:
                        do_action("filter")
                    elif b == BTN_A and games:
                        chosen = games[idx][1]
                        running = False
                    elif b == BTN_UP:
                        move(-3)
                    elif b == BTN_DOWN:
                        move(3)
                    elif b == BTN_LEFT:
                        move(-1)
                    elif b == BTN_RIGHT:
                        move(1)
                prev_btn[b] = cur
            v1 = sdl.SDL_JoystickGetAxis(joy, 1)
            if games:
                if v1 < -12000 and axis_latched >= 0:
                    move(-3); axis_latched = -1
                elif v1 > 12000 and axis_latched <= 0:
                    move(3); axis_latched = 1
                elif -6000 < v1 < 6000:
                    axis_latched = 0
            if not running:
                break

        if dirty:
            disp.present(draw_top, draw_bottom)
            dirty = False
        sdl.SDL_Delay(20)

    # Destroy cached textures and leave DRM master to be released by caller.
    all_tex = [tex_brand, tex_ver, tex_info, tex_count, tex_hint_a, tex_hint_y,
               tex_hint_x, tex_hint_b, tex_empty]
    for pair in tex_filter:
        all_tex.extend(pair)
    for k in key_tex:
        all_tex.append(key_tex[k])
    for c in card_cache.values():
        (labels, bdgs) = c["item"]
        all_tex.extend((labels[0], labels[1], bdgs[0], bdgs[1]))
        all_tex.extend(c["lines"])
    for t in all_tex:
        if t and t[0]:
            sdl.SDL_DestroyTexture(t[0])
    if fb is not None:
        fb.close()
    else:
        if font: ttf.TTF_CloseFont(font)
        if font_small: ttf.TTF_CloseFont(font_small)
    disp.close(stop=False)
    if open_settings:
        return "__SETTINGS__"
    return chosen


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("game", nargs="?")
    args = ap.parse_args()

    if args.check:
        print("\n".join(check_env()))
        return 0
    if args.list:
        for name, path in scan_games():
            print("%s\t%s" % (name, path))
        return 0
    if args.game:
        print("launch:", args.game)
        launch(args.game)
        return 0

    import banana_appds
    try:
        game_path = run_ui(scan_games())
    finally:
        # Always release DRM master on exit, error, or settings handoff;
        # otherwise the app bridge stays alive and freezes the panels.
        banana_appds.stop_bridge()
    if game_path == "__SETTINGS__":
        print("open settings")
        return 42
    if game_path:
        print("launch:", game_path)
        try:
            launch(game_path)
        except KeyboardInterrupt:
            pass
        return main()
    return 0


if __name__ == "__main__":
    sys.exit(main())
