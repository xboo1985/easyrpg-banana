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
    """把一行文字渲染成纹理并缓存，返回 (tex, w, h)。"""
    surf = ttf.TTF_RenderUTF8_Blended(font, text.encode("utf-8"), Color(color[0], color[1], color[2], 255))
    if not surf:
        return None, 0, 0
    head = ctypes.cast(surf, ctypes.POINTER(SurfHead)).contents
    tex = sdl.SDL_CreateTextureFromSurface(renderer, surf)
    sdl.SDL_FreeSurface(surf)
    return tex, head.w, head.h


def draw_tex(sdl, tex, x, y, w, h):
    if tex:
        dst = Rect(x, y, w, h)
        sdl.SDL_RenderCopy(sdl._ren, tex, None, ctypes.byref(dst))


def fill_rect(sdl, x, y, w, h, color):
    ren = sdl._ren
    sdl.SDL_SetRenderDrawColor(ren, color[0], color[1], color[2], 255)
    rect = Rect(x, y, w, h)
    sdl.SDL_RenderFillRect(ren, ctypes.byref(rect))


def draw_border(sdl, x, y, w, h, color, thick=2):
    for i in range(thick):
        fill_rect(sdl, x + i, y + i, w - 2 * i, 1, color)
        fill_rect(sdl, x + i, y + h - 1 - i, w - 2 * i, 1, color)
        fill_rect(sdl, x + i, y + i, 1, h - 2 * i, color)
        fill_rect(sdl, x + w - 1 - i, y + i, 1, h - 2 * i, color)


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


def run_ui(games):
    sdl, ttf = load_sdl()
    # RG DS / RG DS Plus 双屏：只开一个普通窗口（上屏 DSI-2），vsync 呈现。
    # 注意：KMSDRM 下 FULLSCREEN 窗口会黑屏（真机实测），必须用普通窗口。
    # 双窗口逐帧重绘会闪烁，故固定单窗口 + 纹理缓存 + 只在变化时重绘。
    # 窗口按真实面板尺寸创建，渲染逻辑尺寸固定 1024x768，两份机型共用一套 UI 坐标。
    SDL_WINDOW_SHOWN = 0x00000004
    panel_w, panel_h = display_size(sdl)
    win = sdl.SDL_CreateWindow(b"EasyRPG", 0, 0, panel_w, panel_h, SDL_WINDOW_SHOWN)
    if not win:
        print("create window failed", file=sys.stderr)
        return None
    SDL_RENDERER_PRESENTVSYNC = 0x00000004
    SDL_RENDERER_ACCELERATED = 0x00000002
    SDL_RENDERER_SOFTWARE = 0x00000001
    ren = sdl.SDL_CreateRenderer(win, -1, SDL_RENDERER_ACCELERATED | SDL_RENDERER_PRESENTVSYNC)
    if not ren:
        ren = sdl.SDL_CreateRenderer(win, -1, SDL_RENDERER_SOFTWARE)
    set_logical_size(sdl, ren)
    sdl._ren = ren
    # Fonts: Pixelify Sans for Latin/digits, Fusion Pixel for CJK (profile U3).
    # FontBook degrades to the old single-face behaviour on older SDL_ttf or
    # images without Pixelify, so this cannot regress the shipped look.
    try:
        import banana_ui
        fb = banana_ui.FontBook(ttf)
        font = fb.open(28, medium=True) or ttf.TTF_OpenFont(FONT_PATH.encode("utf-8"), 28)
        font_small = fb.open(20) or ttf.TTF_OpenFont(FONT_PATH.encode("utf-8"), 20)
    except Exception as e:
        print("banana_ui fonts unavailable, using Fusion:", e, file=sys.stderr)
        fb = None
        font = ttf.TTF_OpenFont(FONT_PATH.encode("utf-8"), 28)
        font_small = ttf.TTF_OpenFont(FONT_PATH.encode("utf-8"), 20)
    # Colours from the graphical profile (theme + accent from settings.conf).
    try:
        pal = banana_ui.Palette()
        C = pal.as_legacy()
    except Exception as e:
        print("banana_ui palette unavailable, using legacy colors:", e, file=sys.stderr)
        pal = None
        C = {"BG": (35, 39, 45), "PANEL": (46, 52, 61), "CARD": (53, 59, 67),
             "CARD_SEL": (64, 58, 86), "EDGE": (74, 81, 91),
             "ACCENT": (160, 122, 212), "INK": (238, 241, 244), "MUTED": (170, 179, 189)}
    joy = sdl.SDL_JoystickOpen(0)
    # 轮询摇杆状态（按钮边沿 + 轴死区）：retrogame_joypad 的轴会持续报噪声事件，
    # 只靠 SDL 事件队列会被噪声淹没（真机实测），故主循环改读状态。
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

    # 首次启动：先选语言（中文/English），记住后不再问；在设置页可随时切换。
    if saved_lang() is None:
        try:
            if APP_DIR not in sys.path:
                sys.path.insert(0, APP_DIR)
            import langpick
            langpick.pick_language(sdl, ttf, ren, win, font, font_small, joy)
        except Exception as e:
            print("langpick failed, default zh:", e, file=sys.stderr)

    # BananaOS-inspired presentation on the verified single-window
    # architecture: Plaza-like neutral panels, EasyRPG purple accent,
    # card rows, a details pane, and one-line control chips.
    BG = C["BG"]
    PANEL = C["PANEL"]
    CARD = C["CARD"]
    CARD_SEL = C["CARD_SEL"]
    EDGE = C["EDGE"]
    ACCENT = C["ACCENT"]
    INK = C["INK"]
    MUTED = C["MUTED"]
    LIST_X, LIST_W = 28, 600
    DETAIL_X, DETAIL_W = 652, 344
    LIST_TOP, FOOT_Y, ROW_GAP = 104, 708, 7

    # 预渲染所有静态文本纹理（只渲染一次，变化时直接 blit）
    title_tex, tw, th = make_texture(sdl, ttf, ren, font, tr("EasyRPG 游戏列表", "EasyRPG Games"), INK)
    count_tex, count_w, count_h = make_texture(
        sdl, ttf, ren, font_small,
        tr("%d 个游戏" % len(games), "%d games" % len(games)), MUTED)
    marker_tex, marker_w, marker_h = make_texture(sdl, ttf, ren, font, "›", ACCENT)
    detail_action_tex, detail_action_w, detail_action_h = make_texture(
        sdl, ttf, ren, font_small,
        tr("按 A 启动 · Y 设置", "A launch · Y settings"), INK)
    # 底栏一行：选择器按键提示 + 游戏内长按 Select 重启说明
    # （选择器退出认双按 B 和长按 Home，底栏只提示双按 B 防误读；
    #  游戏内长按 Select 约 1 秒重启，松手取消）
    foot_chips = []
    for label in (tr("A 启动", "A launch"), tr("Y 设置", "Y settings"),
                  tr("双按 B 退出", "double-tap B exit"),
                  tr("游戏中长按 Select 重启（松手取消）",
                     "in game hold Select to restart (release cancels)")):
        foot_chips.append(make_texture(sdl, ttf, ren, font_small, label, INK))
    item_tex = []  # (tex_norm, tex_hi, badge_tex, badge_w, w, h)
    detail_tex = []  # (title, meta, path) textures for the selected game
    for name, path in games:
        badge_text = "%s · %s" % (game_kind(path), card_label(path))
        badge_tex = make_texture(sdl, ttf, ren, font_small, badge_text, MUTED)
        badge_w = badge_tex[1]
        fitted = fit_text(ttf, font, name, max(120, LIST_W - 190 - badge_w))
        tn, w, h = make_texture(sdl, ttf, ren, font, fitted, MUTED)
        thi, _, _ = make_texture(sdl, ttf, ren, font, fitted, INK)
        item_tex.append((tn, thi, badge_tex, badge_w, w, h))

        if path.lower().endswith(".ldb"):
            path_text = os.path.basename(os.path.dirname(path)) + "/RPG_RT.ldb"
        else:
            path_text = os.path.basename(path)
        d_title = make_texture(sdl, ttf, ren, font,
                               fit_text(ttf, font, name, DETAIL_W - 48), INK)
        d_meta = make_texture(sdl, ttf, ren, font_small,
                              fit_text(ttf, font_small, badge_text, DETAIL_W - 48), ACCENT)
        d_path = make_texture(sdl, ttf, ren, font_small,
                              fit_text(ttf, font_small, path_text, DETAIL_W - 48), MUTED)
        detail_tex.append((d_title, d_meta, d_path))
    empty_tex = []
    if not games:
        for line in (tr("未找到游戏。把 RM2000/2003 游戏文件夹", "No games found. Put RM2000/2003 folders"),
                     tr("放到卡2 Roms/EASYRPG/ 或 /data/roms/EASYRPG/", "in SD2 Roms/EASYRPG/ or /data/roms/EASYRPG/")):
            t, w, h = make_texture(sdl, ttf, ren, font_small, line, (200, 200, 200))
            empty_tex.append((t, w, h))

    # 设备手柄映射（retrogame_joypad，实测 a:b0/b:b1）：物理 A 键报 0、B 键报 1（与常见命名相反），
    # 故启动键取物理 A=0。方向 up=13 down=14 left=15 right=16；退出用双按 B 键
    # （0.5 秒内按两次）防误触，长按 HOME（0.8 秒）仍可退出但底栏不再提示。
    BTN_A, BTN_B = 1, 0
    BTN_SELECT, BTN_START = 8, 9
    BTN_UP, BTN_DOWN, BTN_LEFT, BTN_RIGHT = 13, 14, 15, 16
    BTN_HOME = 10
    BTN_Y = 3
    idx = 0
    chosen = None
    open_settings = False
    running = True
    dirty = True
    ev = ctypes.create_string_buffer(128)

    def profile_box(x, y, w, h, fill, border, band, low, edge=2, shadow=False):
        """Graphical-profile physical box: hard shadow + low edge + top band
        + border, drawn with the existing primitives. Coordinates unchanged."""
        if shadow:
            fill_rect(sdl, x + 4, y + 4, w, h, (0, 0, 0) if pal is None or pal.base == "dark" else (58, 46, 20))
        fill_rect(sdl, x, y, w, h, fill)
        if low:
            fill_rect(sdl, x, y + h - low, w, low, low_col)
        if band:
            fill_rect(sdl, x, y, w, band, band_col)
        draw_border(sdl, x, y, w, h, border, edge)

    # Profile-style band / low-edge colours (accent five-shade when available).
    band_col = pal.accent_band if pal else EDGE
    low_col = pal.accent_low if pal else EDGE

    def draw_frame():
        sdl.SDL_SetRenderDrawColor(ren, BG[0], BG[1], BG[2], 255)
        sdl.SDL_RenderClear(ren)
        # Header: title and count, set in the list column.
        if title_tex:
            draw_tex(sdl, title_tex, LIST_X, 28, tw, th)
        if count_tex:
            draw_tex(sdl, count_tex, LIST_X + tw + 18, 38, count_w, count_h)
        fill_rect(sdl, LIST_X, 76, LIST_W, 2, EDGE)

        if not games:
            y = 220
            for t, w, h in empty_tex:
                draw_tex(sdl, t, LIST_X + 20, y, w, h)
                y += h + 8
            profile_box(DETAIL_X, LIST_TOP, DETAIL_W, 560, PANEL,
                        pal.edge if pal else EDGE, 8, 6, edge=2, shadow=True)
        else:
            text_h = item_tex[0][5] if item_tex else 28
            row_h = text_h + 14
            list_bottom = FOOT_Y - 12
            # Rows advance by row_h + ROW_GAP, but the final row needs no
            # trailing gap. Counting the gap here keeps the last card
            # above the footer instead of drawing it underneath.
            per_page = max(1, (list_bottom - LIST_TOP + ROW_GAP) // (row_h + ROW_GAP))
            start = max(0, min(idx - per_page // 2, len(games) - per_page)) if len(games) > per_page else 0
            y = LIST_TOP
            for i in range(start, min(len(games), start + per_page)):
                tn, thi, badge_tex, badge_w, w, h = item_tex[i]
                selected = (i == idx)
                if selected:
                    # Selected card uses the accent plate recipe (band + low
                    # edge + hard shadow), per profile U5.
                    profile_box(LIST_X, y, LIST_W, h + 8, CARD_SEL,
                                pal.accent_light if pal else ACCENT,
                                4, 4, edge=2, shadow=True)
                else:
                    fill_rect(sdl, LIST_X, y, LIST_W, h + 8, CARD)
                    draw_border(sdl, LIST_X, y, LIST_W, h + 8, EDGE, 1)
                draw_tex(sdl, thi if selected else tn, LIST_X + 42, y + 4, w, h)
                if badge_tex[0]:
                    draw_tex(sdl, badge_tex[0],
                             LIST_X + LIST_W - badge_w - 18, y + 9,
                             badge_tex[1], badge_tex[2])
                if selected and marker_tex:
                    draw_tex(sdl, marker_tex, LIST_X + 14,
                             y + (h - marker_h) // 2 + 4, marker_w, marker_h)
                y += row_h + ROW_GAP
            if len(games) > per_page:
                track_h = min(560, per_page * (row_h + ROW_GAP))
                thumb_h = max(28, track_h * per_page // len(games))
                thumb_y = LIST_TOP + (track_h - thumb_h) * start // max(1, len(games) - per_page)
                fill_rect(sdl, LIST_X + LIST_W + 8, LIST_TOP, 6, track_h, PANEL)
                fill_rect(sdl, LIST_X + LIST_W + 8, thumb_y, 6, thumb_h, ACCENT)

            # Details pane for the current selection (profile panel recipe).
            profile_box(DETAIL_X, LIST_TOP, DETAIL_W, 560, PANEL,
                        pal.edge if pal else EDGE, 8, 6, edge=2, shadow=True)
            fill_rect(sdl, DETAIL_X, LIST_TOP, DETAIL_W, 4, ACCENT)
            d_title, d_meta, d_path = detail_tex[idx]
            dy = LIST_TOP + 34
            if d_title[0]:
                draw_tex(sdl, d_title[0], DETAIL_X + 24, dy, d_title[1], d_title[2])
                dy += d_title[2] + 18
            if d_meta[0]:
                draw_tex(sdl, d_meta[0], DETAIL_X + 24, dy, d_meta[1], d_meta[2])
                dy += d_meta[2] + 14
            if d_path[0]:
                draw_tex(sdl, d_path[0], DETAIL_X + 24, dy, d_path[1], d_path[2])
            if detail_action_tex:
                draw_tex(sdl, detail_action_tex, DETAIL_X + 24,
                         LIST_TOP + 492, detail_action_w, detail_action_h)

        # One-line controls footer: chip backgrounds under cached text.
        fill_rect(sdl, 0, FOOT_Y - 12, 1024, 64, PANEL)
        fill_rect(sdl, 0, FOOT_Y - 12, 1024, 2, EDGE)
        x = LIST_X
        for tex, w, h in foot_chips:
            chip_w = w + 28
            fill_rect(sdl, x, FOOT_Y + 4, chip_w, 38, CARD)
            draw_border(sdl, x, FOOT_Y + 4, chip_w, 38, EDGE, 1)
            if tex:
                draw_tex(sdl, tex, x + 14, FOOT_Y + 13, w, h)
            x += chip_w + 10
            if x > 1000:
                break
        sdl.SDL_RenderPresent(ren)

    # 主循环：轮询摇杆状态（边沿检测）+ 键盘事件（非键盘输入时迅速超时）。
    # retrogame_joypad 的轴持续报噪声，纯事件队列会被淹没（真机实测），故不用
    # JOYAXISMOTION 做导航；按钮用状态轮询的上升沿，轴只作带死区的一次性提示。
    prev_btn = [0] * 18
    axis_latched = 0  # -1/0/1，松开回死区后复位
    home_since = None  # 长按 HOME（返回键）退出：按住超过 0.8s 触发
    b_first_at = None  # 双按 B 退出的第一下按下时刻（0.5s 内第二下有效）
    while running:
        # 1) 先把积压事件（键盘/QUIT）读完
        while sdl.SDL_PollEvent(ev):
            etype = ctypes.cast(ev, ctypes.POINTER(ctypes.c_uint32)).contents.value
            if etype == 0x100:  # SDL_QUIT
                running = False
            elif etype == 0x301:  # SDL_KEYDOWN: scancode@16
                sc = ctypes.cast(ev[16:20], ctypes.POINTER(ctypes.c_int32)).contents.value
                if sc == 40 and games:      # RETURN
                    chosen = games[idx][1]
                    running = False
                elif sc == 41:              # ESCAPE
                    running = False
                elif sc == 82 and games:    # UP
                    idx = (idx - 1) % len(games); dirty = True
                elif sc == 81 and games:    # DOWN
                    idx = (idx + 1) % len(games); dirty = True
            # 摇杆 BUTTON/AXIS 事件在这里只 drain，不处理（状态轮询负责）
        if not running:
            break
        # 2) 轮询摇杆按钮：退出认双按 B（0.5 秒内两次边沿）或长按 HOME（返回键，防误触）。
        if joy:
            cur_btn = [sdl.SDL_JoystickGetButton(joy, b) for b in range(len(prev_btn))]
            # 双按 B：第二次按下边沿在 0.5 秒窗口内则退出；窗口过期则重新计时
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
                        # 打开中文设置面板：先退出本界面（释放屏幕），再拉起面板子进程；
                        # 面板关闭后由 launch.sh 的 while 循环重新拉起选择器。
                        open_settings = True
                        running = False
                    elif b == BTN_A and games:
                        chosen = games[idx][1]
                        running = False
                    elif b == BTN_UP and games:
                        idx = (idx - 1) % len(games); dirty = True
                    elif b == BTN_DOWN and games:
                        idx = (idx + 1) % len(games); dirty = True
                    elif b == BTN_LEFT and games:
                        nidx = max(0, idx - 5)
                        if nidx != idx: idx, dirty = nidx, True
                    elif b == BTN_RIGHT and games:
                        nidx = min(len(games) - 1, idx + 5)
                        if nidx != idx: idx, dirty = nidx, True
                prev_btn[b] = cur
            # 轴作为辅助（死区 |v|<6000 视为中立；越过阈值触发一次，回死区复位）
            v1 = sdl.SDL_JoystickGetAxis(joy, 1)
            if games:
                if v1 < -12000 and axis_latched >= 0:
                    idx = (idx - 1) % len(games); dirty = True; axis_latched = -1
                elif v1 > 12000 and axis_latched <= 0:
                    idx = (idx + 1) % len(games); dirty = True; axis_latched = 1
                elif -6000 < v1 < 6000:
                    axis_latched = 0
            if not running:
                break
        # 3) 变化才重绘；无变化时短睡避免空转
        if dirty:
            draw_frame()
            dirty = False
        sdl.SDL_Delay(20)

    # 清理纹理
    for tex in (title_tex, count_tex,
                marker_tex, detail_action_tex):
        if tex:
            sdl.SDL_DestroyTexture(tex)
    for tex, _w, _h in foot_chips:
        if tex:
            sdl.SDL_DestroyTexture(tex)
    for tn, thi, badge_tex, _badge_w, _w, _h in item_tex:
        if tn: sdl.SDL_DestroyTexture(tn)
        if thi: sdl.SDL_DestroyTexture(thi)
        if badge_tex[0]: sdl.SDL_DestroyTexture(badge_tex[0])
    for d_title, d_meta, d_path in detail_tex:
        for tex in (d_title, d_meta, d_path):
            if tex[0]: sdl.SDL_DestroyTexture(tex[0])
    for t, _w, _h in empty_tex:
        if t: sdl.SDL_DestroyTexture(t)
    if fb is not None:
        # FontBook owns all opened faces (primary + fallback) and closes them.
        fb.close()
    else:
        if font: ttf.TTF_CloseFont(font)
        if font_small: ttf.TTF_CloseFont(font_small)
    if ren: sdl.SDL_DestroyRenderer(ren)
    if win: sdl.SDL_DestroyWindow(win)
    sdl.SDL_Quit()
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

    game_path = run_ui(scan_games())
    if game_path == "__SETTINGS__":
        # 退出码 42 告诉 launch.sh 的循环：先开设置面板，调完再回来重开选择器
        print("open settings")
        return 42
    if game_path:
        print("launch:", game_path)
        # 游戏以子进程运行；返回后重开选择器回到 EasyRPG 主页（与设计一致：
        # 长按 Select 在游戏内重启，正常退出才回 EasyRPG 列表）
        try:
            launch(game_path)
        except KeyboardInterrupt:
            pass
        return main()
    return 0


if __name__ == "__main__":
    sys.exit(main())
