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



# --- Dual-screen EasyRPG app UI v0.9.0 (PocketRM v0.3.1 design language) ---
# Upper: 4x2 cover grid, adaptive filter chips, corner brackets, page dots, L/R.
# Lower: structured Game Info + health rows + key-cap bar; Settings & Language pages.
# Gameplay / core / launch-game.sh / game bridge are untouched.

import hashlib

FILTERS = ("all", "sd1", "sd2")
COLS, ROWS = 4, 2
PER_PAGE = COLS * ROWS
CELL_W, CELL_H, GAP, MARGIN = 140, 188, 16, 16
ROW_GAP, GRID_Y = 20, 48
COVER_H, FIT_H = 132, 64

APP_DIR = "/data/store/apps/easyrpg"
GEN_DIR = APP_DIR + "/assets/generated"
BLUR_DIR = APP_DIR + "/assets/gameicons_blur"
AUTO_COVER = APP_DIR + "/bin/auto-cover-app.py"
AUTO_COVER_LOCK = "/tmp/easyrpg-app-autocover.lock"


def spawn_autocover(force=False):
    """Launch background cover generation for games outside the offline DB."""
    import subprocess as _sp
    try:
        if not os.path.isfile(AUTO_COVER) or os.path.isdir(AUTO_COVER_LOCK):
            return False
        cmd = ("mkdir %s 2>/dev/null && timeout 90 python3 %s%s >/dev/null 2>&1; "
               "rmdir %s 2>/dev/null") % (
            AUTO_COVER_LOCK, AUTO_COVER, " --force" if force else "", AUTO_COVER_LOCK)
        _sp.Popen(["setsid", "sh", "-c", cmd], stdin=_sp.DEVNULL,
                  stdout=_sp.DEVNULL, stderr=_sp.DEVNULL, close_fds=True)
        return True
    except Exception:
        return False


def C(r, g, b):
    """Intuitive RGB -> the BGR tuple expected by the app bridge framebuffer."""
    return (b, g, r)


# PocketRM v0.3.1 palette (fixed amber/gold under any BananaOS user theme).
BG = C(13, 16, 19)
BG2 = C(15, 18, 21)
PANEL = C(18, 22, 26)
LINE = C(42, 48, 54)
TXT = C(232, 234, 234)
DIM = C(139, 148, 155)
FAINT = C(96, 104, 112)
ACC = C(245, 197, 66)
ACC_HI = C(255, 226, 130)
ACC_BG = C(38, 32, 16)
GRN = C(108, 192, 112)
ORG = C(224, 165, 74)
GRN_BG = C(20, 30, 22)
ORG_BG = C(72, 26, 22)
KBD_BG = C(232, 234, 234)
KBD_INK = C(18, 22, 26)
KBD_EDGE = C(11, 10, 13)
COVER_BG = C(26, 30, 34)
DOT_OFF = C(60, 66, 72)


def save_lang(v):
    if v not in ("zh", "en"):
        return
    try:
        with open(LANG_FILE, "w", encoding="utf-8") as fh:
            fh.write("lang=" + v + "\n")
    except OSError:
        pass


def _filter_label(key, lang):
    if lang == "en":
        return {"all": "ALL", "sd1": "Card 1", "sd2": "Card 2"}[key]
    return {"all": "全部", "sd1": "卡1", "sd2": "卡2"}[key]


def _card_text(path, lang):
    s = card_label(path)
    if s == "SD1":
        return "Card 1" if lang == "en" else "卡1"
    if s == "SD2":
        return "Card 2" if lang == "en" else "卡2"
    return "Card" if lang == "en" else "卡"


def _human(n):
    if n >= 1024 * 1024:
        return "%.1f MB" % (n / (1024.0 * 1024.0))
    if n >= 1024:
        return "%.0f KB" % (n / 1024.0)
    return "%d B" % n


SAVE_ROOTS = (
    ("/data/roms/easyrpg/.easyrpg-sqcache", "sq"),
    ("/data/roms/easyrpg/.easyrpg-zipcache", "zip"),
    ("/run/sd2/roms/easyrpg/.easyrpg-sqcache", "sq"),
    ("/run/sd2/roms/easyrpg/.easyrpg-zipcache", "zip"),
)
_SAVE_INDEX = None


def _build_save_index():
    """Index real Save*.lsd slots in the unpack caches written by launch-game.sh."""
    idx = {}
    for root, kind in SAVE_ROOTS:
        try:
            keys = os.listdir(root)
        except OSError:
            continue
        for key in keys:
            d = os.path.join(root, key)
            try:
                files = os.listdir(d)
            except OSError:
                continue
            slots = {}
            for f in files:
                fl = f.lower()
                if not (fl.startswith("save") and fl.endswith(".lsd")):
                    continue
                try:
                    slots[fl] = os.path.getmtime(os.path.join(d, f))
                except OSError:
                    pass
            if slots:
                bucket = idx.setdefault((kind, key), {})
                for s, mt in slots.items():
                    bucket[s] = max(bucket.get(s, 0), mt)
    return idx


def _save_stats(path):
    """Count unique Save*.lsd slots for a game, matching launch-game.sh cache keys.

    launch-game.sh unpacks archives to <base>/.easyrpg-{sq,zip}cache/<md5(path)[:12]>
    and the core writes SaveNN.lsd there. The launch path's directory case can
    differ from scan_games() (exFAT aliases), so check case variants and union
    slot names across caches to avoid double-counting a slot.
    """
    global _SAVE_INDEX
    if _SAVE_INDEX is None:
        _SAVE_INDEX = _build_save_index()
    low = path.lower()
    kind = ("sq" if low.endswith((".squashfs", ".sqsh")) else
            "zip" if low.endswith(".zip") else "")
    variants = {path, low}
    for a, b in (("/data/roms/easyrpg", "/data/roms/EASYRPG"),
                 ("/run/sd2/roms/easyrpg", "/run/sd2/Roms/EASYRPG")):
        variants |= {p.replace(a, b) for p in variants}
        variants |= {p.replace(b, a) for p in variants}
    found = {}
    if kind:
        for p in variants:
            key = hashlib.md5(p.encode("utf-8")).hexdigest()[:12]
            for s, mt in _SAVE_INDEX.get((kind, key), {}).items():
                found[s] = max(found.get(s, 0), mt)
    if not found:
        # Bare .ldb / .lzh / folder games: core writes next to the game directory.
        if low.endswith(".ldb"):
            gdir = os.path.dirname(path)
            stem = os.path.basename(gdir)
            dirs = [gdir, os.path.join(gdir, ".save"),
                    os.path.join(os.path.dirname(gdir), stem + ".save")]
        else:
            gdir = os.path.dirname(path)
            stem = os.path.splitext(os.path.basename(path))[0]
            dirs = [gdir, os.path.join(gdir, ".save"),
                    os.path.join(gdir, stem + ".save"), os.path.join(gdir, "." + stem + ".save")]
        for d in dirs:
            try:
                for f in os.listdir(d):
                    fl = f.lower()
                    if not (fl.startswith("save") and fl.endswith(".lsd")):
                        continue
                    try:
                        found[fl] = max(found.get(fl, 0), os.path.getmtime(os.path.join(d, f)))
                    except OSError:
                        pass
            except OSError:
                pass
    return len(found), (max(found.values()) if found else 0)


CORE_PATH = "/data/retroarch/cores/easyrpg_libretro.so"
_CORE_VER = None


def _core_ready():
    return os.path.isfile(CORE_PATH) and os.path.getsize(CORE_PATH) > 0


def _core_version():
    """Read the real library_version string from the installed libretro core.

    retro_get_system_info() stores "EasyRPG Player\\0" followed by its
    library_version ("0.8.2\\0") in rodata, so upgrades are reflected
    automatically without hardcoding a version in the picker.
    """
    global _CORE_VER
    if _CORE_VER is not None:
        return _CORE_VER
    try:
        with open(CORE_PATH, "rb") as fh:
            blob = fh.read()
    except OSError:
        _CORE_VER = ""
        return ""
    needle = b"EasyRPG Player\x00"
    pos = blob.find(needle)
    while pos >= 0:
        tail = blob[pos + len(needle): pos + len(needle) + 24].lstrip(b"\x00")
        end = tail.find(b"\x00")
        if end > 0:
            cand = tail[:end].decode("ascii", "replace")
            if "." in cand and all(c.isdigit() or c == "." for c in cand):
                _CORE_VER = cand
                return cand
        pos = blob.find(needle, pos + 1)
    _CORE_VER = ""
    return ""


def _cap_rects(items):
    """Layout the bottom key-cap bar; returns [(x0, x1, y0, y1, action), ...]."""
    n = len(items)
    slot = (W - 24) // n
    return [(12 + i * slot, 12 + i * slot + slot - 4, 430, 464, items[i][2])
            for i in range(n)]


def run_ui(games):
    import banana_appds
    import banana_ui
    import gameinfo
    db = gameinfo.load()
    spawn_autocover()

    disp = banana_appds.AppDisplay()
    sdl, ttf, ren = disp.sdl, disp.ttf, disp.ren
    W, H = banana_appds.W, banana_appds.H
    sdl.fill_rect = lambda _s, x, y, w, h, c: fill_rect(sdl, x, y, w, h, c)
    sdl.draw_border = lambda _s, x, y, w, h, c, t=2: draw_border(sdl, x, y, w, h, c, t)

    try:
        fb = banana_ui.FontBook(ttf)
        font = fb.open(14, medium=True) or ttf.TTF_OpenFont(FONT_PATH.encode("utf-8"), 14)
        font_big = fb.open(24, medium=True) or font
        font_small = fb.open(12) or ttf.TTF_OpenFont(FONT_PATH.encode("utf-8"), 12)
        font_key = fb.open(12, medium=True) or font_small
        font_desc = fb.open(13) or font_small
        font_title = fb.open(32, medium=True) or font_big
    except Exception as e:
        print("banana_ui fonts unavailable, using Fusion:", e, file=sys.stderr)
        fb = None
        font = ttf.TTF_OpenFont(FONT_PATH.encode("utf-8"), 14)
        font_big = font
        font_small = ttf.TTF_OpenFont(FONT_PATH.encode("utf-8"), 12)
        font_key = font_small
        font_desc = ttf.TTF_OpenFont(FONT_PATH.encode("utf-8"), 13)
        font_title = font_big

    try:
        pal = banana_ui.Palette()
    except Exception as e:
        print("banana_ui palette unavailable, using PocketRM palette:", e, file=sys.stderr)
        pal = None
    OVERLAY = (bytes((0, 0, 0, 110)), 1, 1)

    lang = saved_lang() or "zh"

    def tr2(zh, en):
        return zh if lang == "zh" else en

    def txt(f, s, color):
        return disp.text_tex(f, s, color)

    def draw(f, s, x, y, color):
        t = txt(f, s, color)
        draw_tex(sdl, t[0], x, y, t[1], t[2])
        return t[1]

    def draw_right(f, s, rx, y, color):
        t = txt(f, s, color)
        draw_tex(sdl, t[0], rx - t[1], y, t[1], t[2])

    def draw_center(f, s, cx, y, color):
        t = txt(f, s, color)
        draw_tex(sdl, t[0], cx - t[1] // 2, y, t[1], t[2])

    def bg():
        disp.fill_bg(BG, BG2)

    def key_bar(items):
        fill_rect(sdl, 0, 422, W, 44, PANEL)
        fill_rect(sdl, 0, 422, W, 1, LINE)
        n = len(items)
        slot = (W - 24) // n
        for i, (k, label, _act) in enumerate(items):
            x = 12 + i * slot
            kw = max(18, txt(font_key, k, KBD_INK)[1] + 8)
            fill_rect(sdl, x, 430, kw, 18, KBD_BG)
            draw_border(sdl, x, 430, kw, 18, KBD_EDGE, 1)
            draw_center(font_key, k, x + kw // 2, 432, KBD_INK)
            draw(font_small, label, x + kw + 6, 433, TXT)

    def draw_brackets(x, y, w, h):
        for cx, cy, dx, dy in ((x - 1, y - 1, 1, 1), (x + w + 1, y - 1, -1, 1),
                               (x - 1, y + h + 1, 1, -1), (x + w + 1, y + h + 1, -1, -1)):
            fill_rect(sdl, min(cx, cx + 9 * dx), cy, 10, 3, ACC_HI)
            fill_rect(sdl, cx, min(cy, cy + 9 * dy), 3, 10, ACC_HI)

    joy = sdl.SDL_JoystickOpen(0)
    if not joy:
        for _i in range(sdl.SDL_NumJoysticks()):
            joy = sdl.SDL_JoystickOpen(_i)
            if joy:
                break

    try:
        _ver = open(os.path.join(APP_DIR, "VERSION"), encoding="utf-8").read().strip()
    except OSError:
        _ver = "0.9.0"
    def _source_name(key):
        return {"25game": "25game", "moegirl": tr2("萌娘百科", "Moegirl"),
                "bangumi": "Bangumi", "baidu": tr2("百度百科", "Baidu"),
                "local": tr2("本地资料", "Local")}.get(key, tr2("本地资料", "Local"))

    tex_brand = txt(font, "EASYRPG", ACC)
    tex_ver = txt(font_small, "v" + _ver, DIM)
    card_cache = {}

    def ensure(gi):
        c = card_cache.get(gi)
        if c is not None:
            return c
        name, path = games[gi]
        ctext = _card_text(path, lang)
        kind = game_kind(path)
        try:
            size = os.path.getsize(path)
        except OSError:
            size = 0
        meta = "%s · %s" % (ctext, _human(size)) if kind != "folder" else ctext
        fitted = fit_text(ttf, font, name, CELL_W - 14)
        label_n = txt(font, fitted, TXT)
        label_s = txt(font, fitted, ACC)
        meta_n = txt(font_small, fit_text(ttf, font_small, meta, CELL_W - 14), DIM)
        sv_cnt, sv_last = _save_stats(path)
        sv_txt = (tr2("%d档", "%d sv") % sv_cnt) if sv_cnt else ""
        sv_tex = txt(font_small, sv_txt, FAINT) if sv_txt else None
        entry = db.get(name) or {}
        ip = gameinfo.icon_path(entry)
        icon_auto = False
        if not ip:
            key = hashlib.md5(path.encode("utf-8")).hexdigest()[:12]
            gen = os.path.join(GEN_DIR, key + ".png")
            if os.path.isfile(gen):
                ip = gen
                icon_auto = True
            else:
                # Device-scraped shelf boxart next to the game: reuse it
                # instead of generating our own cover.
                stem = os.path.splitext(os.path.basename(path))[0]
                box = os.path.join(os.path.dirname(path), "media", "box", stem + ".png")
                if os.path.isfile(box):
                    ip = box
                    icon_auto = True
        icov = disp.load_image(ip) if ip else (b"", 0, 0)
        cov = disp.scale_image(icov, CELL_W, FIT_H, cover=False) if icov[0] else (b"", 0, 0)
        # PocketRM-style blurred backdrop baked offline, or generated on-device.
        if ip and os.sep + "generated" + os.sep in ip:
            bp = ip.replace(os.sep + "generated" + os.sep, os.sep + "gameicons_blur" + os.sep)
        else:
            bp = ip.replace(os.sep + "gameicons" + os.sep, os.sep + "gameicons_blur" + os.sep) if ip else ""
        ibg = disp.load_image(bp) if bp else (b"", 0, 0)
        cov_bg = (disp.scale_image(ibg, CELL_W, COVER_H, cover=True) if ibg[0]
                  else disp.scale_image(icov, CELL_W, COVER_H, cover=True) if icov[0]
                  else (b"", 0, 0))
        desc = entry.get("desc", "")
        lines = [txt(font_desc, ln, TXT)
                 for ln in gameinfo.wrap_lines(disp, font_desc, desc, W - 44, max_lines=5)]
        src = _source_name(entry.get("source", "local"))
        author = entry.get("author") or ""
        meta_line = " · ".join(x for x in (author, src) if x) if desc else tr2("暂无中文简介", "No description yet")
        c = {
            "item": ((label_n, label_s), (meta_n, meta_n), sv_tex),
            "icon": cov, "icon_bg": cov_bg, "icon_auto": icon_auto,
            "lines": lines, "source": src,
            "meta_line": fit_text(ttf, font_small, meta_line, W - 44),
            "path": fit_text(ttf, font_small, path, W - 24),
            "kind": kind, "card": ctext,
            "saves": (sv_cnt, time.strftime("%m-%d %H:%M", time.localtime(sv_last)) if sv_last else "—"),
        }
        card_cache[gi] = c
        return c

    def caps_main():
        return [("A", tr2("启动", "Launch"), "launch"),
                ("Y", tr2("游戏设置", "In-game"), "ingame"),
                ("X", tr2("筛选", "Filter"), "filter"),
                ("B", tr2("返回", "Back"), "back"),
                ("START", tr2("应用设置", "Settings"), "appsettings")]

    def caps_set():
        return [("A", tr2("确认", "Confirm"), "confirm"),
                ("B", tr2("返回", "Back"), "back"),
                ("START", tr2("保存退出", "Save & Exit"), "saveexit")]

    def caps_lang():
        return [("A", tr2("确认 / Select", "Confirm"), "confirm")]

    filter_idx = 0
    page = 0
    idx = 0
    mode = "lang" if saved_lang() is None else "main"
    lang_sel = 0 if (saved_lang() or "zh") == "zh" else 1
    set_sel = 0
    set_msg = ""
    notice = ""
    chosen = None
    open_settings = False
    running = True
    dirty = True
    ev = ctypes.create_string_buffer(128)
    prev_btn = [0] * 18
    axis_latched = 0
    home_since = None
    b_first_at = None
    cache_shots = 0

    def shown():
        f = FILTERS[filter_idx]
        if f == "all":
            return list(range(len(games)))
        return [i for i, (_n, p) in enumerate(games) if card_label(p).lower() == f]

    def settings_rows():
        n_lib = len(db)
        return [
            (tr2("语言", "Language"), "中文" if lang == "zh" else "English",
             tr2("A / ← → 切换", "A / ← →")),
            (tr2("扫描目录", "Scan Library"), tr2("卡1 + 卡2 · easyrpg", "Card 1 + 2 · easyrpg"),
             tr2("A 重扫", "A: Rescan")),
            (tr2("游戏内设置", "In-game Settings"), tr2("缩放 / 着色器 / 音量", "Scale / Shader / Volume"),
             tr2("A 打开", "A: Open")),
            (tr2("离线资料库", "Offline Library"),
             tr2("%d 款图标与中文简介" % n_lib, "%d icons & synopses" % n_lib),
             tr2("25game / 萌娘", "25game / Wiki") if lang == "zh" else "25game / Wiki"),
            (tr2("清理图标缓存", "Clear Icon Cache"),
             tr2("内存中 %d 张卡片" % len(card_cache), "%d cards cached" % len(card_cache)),
             tr2("A 执行", "A: Run")),
            (tr2("生成诊断包", "Diagnostics Zip"),
             tr2("配置 + 游戏清单 + 版本", "Config + list + version"),
             tr2("A 执行", "A: Run")),
            (tr2("生成缺失封面", "Generate Covers"),
             tr2("新游戏标题图 · 自动", "New games · auto"),
             tr2("A 执行", "A: Run")),
        ]

    def set_notice(msg):
        nonlocal set_msg, dirty
        set_msg = msg
        dirty = True

    def do_settings(act):
        nonlocal lang, set_sel, dirty, open_settings, running, games, idx, page, cache_shots, mode
        rows = settings_rows()
        if act == "up":
            set_sel = (set_sel - 1) % len(rows)
            set_msg = ""
            dirty = True
        elif act == "down":
            set_sel = (set_sel + 1) % len(rows)
            set_msg = ""
            dirty = True
        elif act == "back" or act == "saveexit":
            mode = "main"
            notice = ""
            dirty = True
        elif act == "confirm":
            row = set_sel
            if row == 0:
                lang = "en" if lang == "zh" else "zh"
                save_lang(lang)
                card_cache.clear()
                set_notice(tr2("界面语言已切换为 %s" % ("中文" if lang == "zh" else "English"),
                               "Language set to %s" % ("Chinese" if lang == "zh" else "English")))
            elif row == 1:
                games = scan_games()
                card_cache.clear()
                idx = 0
                page = 0
                set_notice(tr2("已重新扫描：%d 款游戏" % len(games), "Rescanned: %d games" % len(games)))
            elif row == 2:
                open_settings = True
                running = False
            elif row == 3:
                set_notice(tr2("资料库内置 %d 款游戏图标与简介，来源见 README。" % len(db),
                               "%d built-in icons & synopses; sources in README." % len(db)))
            elif row == 4:
                cache_shots = len(card_cache)
                card_cache.clear()
                set_notice(tr2("已释放 %d 张卡片缓存" % cache_shots, "Cleared %d cached cards" % cache_shots))
            elif row == 5:
                try:
                    base = "/run/sd2" if (os.path.isdir("/run/sd2") and os.access("/run/sd2", os.W_OK)) else "/data"
                    dst = os.path.join(base, "easyrpg-diag-%s.txt" % time.strftime("%Y%m%d-%H%M%S"))
                    with open(dst, "w", encoding="utf-8") as fh:
                        fh.write("EasyRPG %s | %d games | core=%s\n" % (_ver, len(games), _core_ready()))
                        fh.write("lang=%s filter=%s\n" % (lang, FILTERS[filter_idx]))
                        for n, p in games:
                            fh.write("%s\t%s\n" % (n, p))
                    set_notice(tr2("诊断文件：%s" % os.path.basename(dst), "Wrote: %s" % os.path.basename(dst)))
                except OSError as e:
                    set_notice(tr2("写入失败：%s" % e, "Write failed: %s" % e))
            elif row == 6:
                ok = spawn_autocover(force=True)
                card_cache.clear()
                set_notice(tr2("后台生成新游戏封面…" if ok else "正在生成或暂无新游戏",
                               "Generating covers…" if ok else "Already running or none needed"))

    def do_action(act):
        nonlocal chosen, running, dirty, filter_idx, page, idx, b_first_at, mode, open_settings, notice
        if act == "launch" and games and idx < len(games):
            chosen = games[idx][1]
            running = False
        elif act == "ingame":
            open_settings = True
            running = False
        elif act == "appsettings":
            mode = "settings"
            set_msg = ""
            dirty = True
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
        elif act in ("pageprev", "pagenext"):
            v = shown()
            pages = max(1, (len(v) + PER_PAGE - 1) // PER_PAGE)
            page = (page + (-1 if act == "pageprev" else 1)) % pages
            pos = page * PER_PAGE
            if pos < len(v):
                idx = v[pos]
            dirty = True

    def move(delta):
        nonlocal idx, page, dirty
        vis = shown()
        if not vis:
            return
        pos = vis.index(idx) if idx in vis else 0
        pos = (pos + delta) % len(vis)
        idx = vis[pos]
        page = pos // PER_PAGE
        dirty = True

    def draw_top():
        bg()
        fill_rect(sdl, 0, 0, W, 40, BG2)
        fill_rect(sdl, 0, 39, W, 1, LINE)
        fill_rect(sdl, 10, 8, 132, 24, PANEL)
        draw_border(sdl, 10, 8, 132, 24, ACC, 2)
        draw_tex(sdl, tex_brand[0], 18, 13, tex_brand[1], tex_brand[2])
        draw_tex(sdl, tex_ver[0], 96, 14, tex_ver[1], tex_ver[2])

        fx = 156
        for i, f in enumerate(FILTERS):
            label = _filter_label(f, lang)
            t = txt(font_small, label, ACC if i == filter_idx else DIM)
            cw = t[1] + 20
            on = (i == filter_idx)
            fill_rect(sdl, fx, 9, cw, 22, ACC_BG if on else PANEL)
            draw_border(sdl, fx, 9, cw, 22, ACC if on else LINE, 1)
            draw_tex(sdl, t[0], fx + (cw - t[1]) // 2, 14, t[1], t[2])
            fx += cw + 6
        draw_right(font_small, tr2("%d 个游戏", "%d games") % len(games), W - 12, 14, DIM)

        if mode == "lang":
            draw_center(font_big, tr2("请选择语言 / Select Language", "Select Language"), W // 2, 64, TXT)
            draw_center(font_small, tr2("欢迎使用 EasyRPG · Welcome to EasyRPG", "Welcome to EasyRPG"),
                        W // 2, 100, DIM)
            for i, (name, sub, _code) in enumerate((("中文", "Simplified Chinese", "zh"),
                                                    ("English", tr2("英文 / English", "English"), "en"))):
                x0, y0, cw, ch = 34 + i * 294, 138, 278, 222
                on = (i == lang_sel)
                fill_rect(sdl, x0, y0, cw, ch, ACC_BG if on else PANEL)
                draw_border(sdl, x0, y0, cw, ch, ACC if on else LINE, 3 if on else 1)
                draw_center(font_title, name, x0 + cw // 2, y0 + 48,
                            ACC if on else TXT)
                draw_center(font_small, sub, x0 + cw // 2, y0 + 102, DIM)
                draw_center(font_small,
                            tr2("● 已选中 / Selected", "● Selected") if on else tr2("○ 待选择 / Select", "○ Select"),
                            x0 + cw // 2, y0 + 156, ACC if on else FAINT)
            draw_center(font_small, tr2("↑↓ / ←→  切换 Switch     A  确认 Confirm",
                                        "↑↓ / ←→  Switch     A  Confirm"), W // 2, 400, DIM)
            return

        if mode == "settings":
            draw(font, tr2("设置", "Settings"), 18, 13, ACC)
            draw_right(font_small, tr2("第 %d / %d 项", "Item %d / %d") % (set_sel + 1, len(settings_rows())),
                       W - 12, 14, DIM)
            return

        visible = shown()
        if not visible:
            draw_center(font_small, tr2("这个分类还没有游戏，按 X 切换分类。",
                                        "No games in this filter. Press X to switch."), W // 2, 220, DIM)
            return

        # PocketRM four-column cover grid, 2 rows per page.
        start = page * PER_PAGE
        for slot, gi in enumerate(visible[start:start + PER_PAGE]):
            col, row = slot % COLS, slot // COLS
            x = MARGIN + col * (CELL_W + GAP)
            y = GRID_Y + row * (CELL_H + ROW_GAP)
            sel = (gi == idx)
            card = ensure(gi)
            fill_rect(sdl, x, y, CELL_W, CELL_H, PANEL)
            cbg = card["icon_bg"]
            cov = card["icon"]
            if cbg[0]:
                disp.blit_fast(cbg, x, y)
                disp.blit_tex(OVERLAY, x, y, CELL_W, COVER_H)
                disp.blit_fast(cov, x, y + (COVER_H - FIT_H) // 2)
            else:
                fill_rect(sdl, x, y, CELL_W, COVER_H, COVER_BG)
                draw_center(font_small, tr2("缺图标", "No Icon"), x + CELL_W // 2, y + COVER_H // 2, FAINT)
            fill_rect(sdl, x, y, CELL_W, 2, ACC if sel else LINE)
            (label_n, label_s), (meta_n, _meta_s), sv_tex = card["item"]
            label, meta = (label_s, meta_n) if sel else (label_n, meta_n)
            draw_tex(sdl, label[0], x + 7, y + COVER_H + 10, label[1], label[2])
            draw_tex(sdl, meta[0], x + 7, y + COVER_H + 32, meta[1], meta[2])
            if sv_tex:
                draw_tex(sdl, sv_tex[0], x + CELL_W - 6 - sv_tex[1], y + COVER_H + 32,
                         sv_tex[1], sv_tex[2])
            if sel:
                draw_border(sdl, x - 1, y - 1, CELL_W + 2, CELL_H + 2, ACC, 2)
                draw_brackets(x, y, CELL_W, CELL_H)

        pages = max(1, (len(visible) + PER_PAGE - 1) // PER_PAGE)
        dw = 16
        shown_pages = min(pages, 12)
        first_p = 0 if pages <= 12 else max(0, min(pages - shown_pages, page - shown_pages // 2))
        px = 240 - (shown_pages * (dw + 6) - 6) // 2
        for i in range(shown_pages):
            fill_rect(sdl, px + i * (dw + 6), 458, dw, 6, ACC if first_p + i == page else DOT_OFF)
        draw_right(font_small, tr2("L/R 翻页  %d/%d", "L/R Page  %d/%d") % (page + 1, pages), W - 12, 452, DIM)

    def draw_bottom():
        bg()
        fill_rect(sdl, 0, 0, W, 36, BG2)
        fill_rect(sdl, 0, 35, W, 1, LINE)

        if mode == "lang":
            draw(font, tr2("首次启动 · First Launch", "First Launch"), 12, 11, ACC)
            draw_right(font_small, "EASYRPG", W - 12, 11, DIM)
            y = 54
            for i, (nm, sub) in enumerate((("中文", tr2("简体中文界面", "Simplified Chinese")),
                                           ("English", tr2("English 界面", "English UI")))):
                on = (i == lang_sel)
                fill_rect(sdl, 14, y, W - 28, 54, ACC_BG if on else PANEL)
                draw_border(sdl, 14, y, W - 28, 54, ACC if on else LINE, 2 if on else 1)
                draw(font, ("● " if on else "○ ") + nm, 32, y + 20, ACC if on else TXT)
                draw_right(font_small, sub, W - 34, y + 20, DIM)
                y += 68
            fill_rect(sdl, 14, 198, W - 28, 190, PANEL)
            draw_border(sdl, 14, 198, W - 28, 190, LINE, 1)
            for j, s in enumerate((
                    tr2("使用方向键选择语言，按 A 确认。", "Use arrow keys to choose and press A to confirm."),
                    "",
                    tr2("之后可在「设置」第 1 行随时切换。", "You can change it anytime in Settings."))):
                if s:
                    draw(font_small, s, 28, 216 + j * 30, TXT)
            key_bar(caps_lang())
            return

        if mode == "settings":
            draw(font, tr2("设置", "Settings"), 12, 11, ACC)
            draw_right(font_small, tr2("第 %d / %d 项", "Item %d / %d") % (set_sel + 1, len(settings_rows())),
                       W - 12, 11, DIM)
            y = 48
            for i, (k, v, hint) in enumerate(settings_rows()):
                on = (i == set_sel)
                fill_rect(sdl, 10, y, W - 20, 38, ACC_BG if on else PANEL)
                draw_border(sdl, 10, y, W - 20, 38, ACC if on else LINE, 1)
                draw(font, k, 22, y + 11, ACC if on else TXT)
                hint_w = txt(font_small, hint, DIM)[1]
                max_vw = max(40, W - 44 - 236 - hint_w - 8)
                draw(font_small, fit_text(ttf, font_small, v, max_vw), 236, y + 12, TXT if on else DIM)
                draw_right(font_small, hint, W - 22, y + 12, DIM)
                y += 44
            if set_msg:
                t = txt(font_small, set_msg, GRN)
                maxw = min(W - 44, max(240, t[1] + 24))
                fill_rect(sdl, 12, 324, maxw, 46, GRN_BG)
                draw_border(sdl, 12, 324, maxw, 46, GRN, 1)
                draw_tex(sdl, t[0], 22, 338, t[1], t[2])
            key_bar(caps_set())
            return

        draw(font, tr2("游戏信息", "Game Info"), 12, 11, ACC)
        visible = shown()
        pos = (visible.index(idx) + 1) if idx in visible else 0
        draw_right(font_small, tr2("第 %d 个 / 共 %d 个", "#%d / %d") % (pos, len(visible)), W - 12, 11, DIM)

        if not visible or idx >= len(games):
            draw_center(font_small, tr2("暂无游戏", "No games"), W // 2, 220, DIM)
            key_bar(caps_main())
            return

        name, path = games[idx]
        card = ensure(idx)
        draw(font_big, fit_text(ttf, font_big, name, W - 24), 12, 44, TXT)
        draw(font_small, "%s · %s · %s" % (
            tr2("RPG Maker 2000/2003", "RPG Maker 2000/2003"), card["card"],
            _human(os.path.getsize(path)) if card["kind"] != "folder" else tr2("文件夹", "Folder")),
            12, 76, DIM)
        draw(font_small, card["path"], 12, 92, FAINT)

        fill_rect(sdl, 12, 114, W - 24, 132, PANEL)
        draw_border(sdl, 12, 114, W - 24, 132, LINE, 1)
        y = 124
        for t in card["lines"]:
            draw_tex(sdl, t[0], 22, y, t[1], t[2])
            y += 21
        draw_right(font_small, card["source"], W - 22, 114 + 132 - 20, FAINT)

        sv_cnt, sv_last = card["saves"]
        sv_val = (tr2("%d 个 · 最近 %s", "%d · last %s") % (sv_cnt, sv_last)) if sv_cnt else tr2("无存档", "No saves")
        rows = [(tr2("存档", "Saves"), sv_val), ("Format", card["kind"].upper())]
        y = 256
        for i, (k, v) in enumerate(rows):
            x = 12 + i * 312
            draw(font_small, k, x, y, FAINT)
            draw(font_small, fit_text(ttf, font_small, v, 230), x + 62, y, TXT)

        core_ok = _core_ready()
        core_ver = _core_version() if core_ok else ""
        core_txt = ((("EasyRPG Player " + core_ver) if core_ver else "EasyRPG Player")
                    + " · " + tr2("就绪", "Ready")) if core_ok else tr2("未找到核心，首次启动安装", "Core missing; installed on launch")
        health = [
            (GRN if card["icon"][0] else ORG, tr2("图标", "Icon"),
             tr2("自动生成标题图", "Auto from Title") if card.get("icon_auto")
             else tr2("离线资料库已载入", "Offline icon loaded") if card["icon"][0]
             else tr2("缺图标，显示文字标题", "Missing; showing title")),
            (GRN if card["lines"] else ORG, tr2("简介", "Synopsis"),
             "%s · %s" % (card["source"], tr2("中文简介", "Synopsis")) if card["lines"] else tr2("暂无简介", "No description")),
            (GRN, tr2("文件", "File"), "%s · %s" % (card["kind"].upper(), card["card"])),
            (GRN if core_ok else ORG, tr2("核心", "Core"), core_txt),
        ]
        y = 288
        for color, k, v in health:
            fill_rect(sdl, 12, y + 4, 6, 6, color)
            kw = draw(font_small, k, 24, y, TXT)
            vx = max(68, 24 + kw + 12)
            draw(font_small, fit_text(ttf, font_small, v, W - vx - 16), vx, y, DIM)
            y += 24
        if notice:
            fill_rect(sdl, 12, 396, W - 24, 24, ORG_BG)
            draw_border(sdl, 12, 396, W - 24, 24, ORG, 1)
            draw(font_small, fit_text(ttf, font_small, notice, W - 44), 22, 400, ORG)
        key_bar(caps_main())

    gen_count, gen_check_at = -1, 0.0
    while running:
        now_chk = time.monotonic()
        if now_chk - gen_check_at >= 2.0:
            gen_check_at = now_chk
            try:
                n_gen = len([f for f in os.listdir(GEN_DIR) if f.endswith(".png")])
            except OSError:
                n_gen = 0
            if n_gen != gen_count:
                gen_count = n_gen
                if card_cache:
                    card_cache.clear()
                    dirty = True
        if os.environ.get("EASYRPG_APPDS_ONESHOT") == "1":
            _preview = os.environ.get("EASYRPG_APPDS_SCREEN")
            if _preview == "settings": mode = "settings"
            elif _preview == "lang": mode = "lang"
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
                if sc == 40 and games and mode == "main":
                    chosen = games[idx][1]; running = False
                elif sc == 41:
                    running = False
        if not running:
            break

        t = disp.touch()
        if t and t[2] == 1:
            tx, ty, _tt = t
            caps = caps_lang() if mode == "lang" else (caps_set() if mode == "settings" else caps_main())
            hit = False
            for x0, x1, y0, y1, act in _cap_rects(caps):
                if x0 <= tx < x1 and y0 <= ty < y1 + 10:
                    if mode == "lang":
                        lang = "zh" if lang_sel == 0 else "en"
                        save_lang(lang)
                        card_cache.clear()
                        mode = "main"
                        dirty = True
                    elif mode == "settings":
                        do_settings(act)
                    else:
                        do_action(act)
                    hit = True
                    break
            if not hit and mode == "lang" and 138 <= ty < 360:
                lang_sel = 0 if tx < W // 2 else 1
                lang = "zh" if lang_sel == 0 else "en"
                save_lang(lang)
                card_cache.clear()
                mode = "main"
                dirty = True
            elif not hit and mode == "settings" and 48 <= ty < 312:
                row = (ty - 48) // 44
                if 0 <= row < len(settings_rows()):
                    set_sel = row
                    do_settings("confirm")
            elif not hit and mode == "main" and 20 <= tx < 620 and 58 <= ty < 402 and games:
                do_action("launch")
        if not running:
            break

        if joy:
            cur_btn = [sdl.SDL_JoystickGetButton(joy, b) for b in range(len(prev_btn))]
            if cur_btn[0] and not prev_btn[0] and mode == "main":
                now = time.monotonic()
                if b_first_at is not None and now - b_first_at <= 0.5:
                    running = False
                elif mode == "main":
                    b_first_at = now
            elif b_first_at is not None and time.monotonic() - b_first_at > 0.5:
                b_first_at = None
            if cur_btn[10]:
                if home_since is None:
                    home_since = time.monotonic()
                elif time.monotonic() - home_since >= 0.8:
                    running = False
            else:
                home_since = None
            for b in range(len(prev_btn)):
                cur = cur_btn[b]
                if cur and not prev_btn[b] and running:
                    if mode == "lang":
                        if b in (13, 15):
                            lang_sel = 0; dirty = True
                        elif b in (14, 16):
                            lang_sel = 1; dirty = True
                        elif b == 1:
                            lang = "zh" if lang_sel == 0 else "en"
                            save_lang(lang)
                            card_cache.clear()
                            mode = "main"
                            dirty = True
                        elif b == 0:
                            lang = "zh"
                            save_lang("zh")
                            card_cache.clear()
                            mode = "main"
                            dirty = True
                    elif mode == "settings":
                        if b == 13: do_settings("up")
                        elif b == 14: do_settings("down")
                        elif b == 15: do_settings("up")
                        elif b == 16: do_settings("down")
                        elif b == 1: do_settings("confirm")
                        elif b == 0: do_settings("back")
                        elif b == 9: do_settings("saveexit")
                    else:
                        if b == 1:
                            if games:
                                chosen = games[idx][1]; running = False
                        elif b == 3:
                            open_settings = True; running = False
                        elif b == 2:
                            do_action("filter")
                        elif b == 9:
                            do_action("appsettings")
                        elif b == 4:
                            do_action("pageprev")
                        elif b == 5:
                            do_action("pagenext")
                        elif b == 13:
                            move(-COLS)
                        elif b == 14:
                            move(COLS)
                        elif b == 15:
                            move(-1)
                        elif b == 16:
                            move(1)
                prev_btn[b] = cur
            v1 = sdl.SDL_JoystickGetAxis(joy, 1)
            if games and mode == "main":
                if v1 < -12000 and axis_latched >= 0:
                    move(-COLS); axis_latched = -1
                elif v1 > 12000 and axis_latched <= 0:
                    move(COLS); axis_latched = 1
                elif -6000 < v1 < 6000:
                    axis_latched = 0
            if not running:
                break

        if dirty:
            disp.present(draw_top, draw_bottom)
            dirty = False
        sdl.SDL_Delay(20)

    # Release cached textures; DRM master is released by caller via stop_bridge().
    for c in card_cache.values():
        (labels, metas, sv) = c["item"]
        for t in (labels[0], labels[1], metas[0], metas[1]):
            if t and t[0]:
                sdl.SDL_DestroyTexture(t[0])
        if sv and sv[0]:
            sdl.SDL_DestroyTexture(sv[0])
        for t in c["lines"]:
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
