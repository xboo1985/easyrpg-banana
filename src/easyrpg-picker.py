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
    """扫描两个卡的 EASYRPG 目录：文件夹型以 RPG_RT.ldb 为条目，压缩包型直接以文件为条目。

    exFAT 大小写不敏感：/data/roms/EASYRPG 与 /data/roms/easyrpg 是同一目录，
    故按 (dev, ino) 去重，避免同一游戏出现两次。
    """
    games = []
    seen = set()
    for base in ROMS_DIRS:
        if not os.path.isdir(base):
            continue
        for root, dirs, files in os.walk(base):
            dirs.sort()
            for f in sorted(files):
                low = f.lower()
                if not (low.endswith(".ldb") or low.endswith((".zip", ".lzh", ".easyrpg", ".squashfs", ".sqsh"))):
                    continue
                p = os.path.join(root, f)
                try:
                    st = os.stat(p)
                    key = (st.st_dev, st.st_ino)
                except OSError:
                    key = p
                if key in seen:
                    continue
                seen.add(key)
                if low.endswith(".ldb"):
                    games.append((display_name(os.path.dirname(p), f), p))
                else:
                    games.append((os.path.splitext(f)[0], p))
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
        blob = zlib.decompress(open(os.path.join(APP_DIR, "gbk_table.bin"), "rb").read())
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
    ttf.TTF_Quit.argtypes = []
    sdl.SDL_Quit.argtypes = []
    sdl.SDL_Init(0x00000020 | 0x00002000 | 0x00000200)  # VIDEO | JOYSTICK | GAMECONTROLLER
    ttf.TTF_Init()
    return sdl, ttf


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


def run_ui(games):
    sdl, ttf = load_sdl()
    # RPDS Plus 双屏：只开一个普通窗口（上屏 DSI-2），vsync 呈现。
    # 注意：KMSDRM 下 FULLSCREEN 窗口会黑屏（真机实测），必须用普通窗口。
    # 双窗口逐帧重绘会闪烁，故固定单窗口 + 纹理缓存 + 只在变化时重绘。
    SDL_WINDOW_SHOWN = 0x00000004
    win = sdl.SDL_CreateWindow(b"EasyRPG", 0, 0, 1024, 768, SDL_WINDOW_SHOWN)
    if not win:
        print("create window failed", file=sys.stderr)
        return None
    SDL_RENDERER_PRESENTVSYNC = 0x00000004
    SDL_RENDERER_ACCELERATED = 0x00000002
    SDL_RENDERER_SOFTWARE = 0x00000001
    ren = sdl.SDL_CreateRenderer(win, -1, SDL_RENDERER_ACCELERATED | SDL_RENDERER_PRESENTVSYNC)
    if not ren:
        ren = sdl.SDL_CreateRenderer(win, -1, SDL_RENDERER_SOFTWARE)
    sdl._ren = ren
    font = ttf.TTF_OpenFont(FONT_PATH.encode("utf-8"), 28)
    font_small = ttf.TTF_OpenFont(FONT_PATH.encode("utf-8"), 20)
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

    # 预渲染所有静态文本纹理（只渲染一次，变化时直接 blit）
    title_tex, tw, th = make_texture(sdl, ttf, ren, font, tr("EasyRPG 游戏列表", "EasyRPG Games"))
    # 底栏一行：选择器按键提示 + 游戏内长按 Select 重启说明
    # （选择器退出认双按 B 和长按 Home，底栏只提示双按 B 防误读；
    #  游戏内长按 Select 约 1 秒重启，松手取消）
    foot_tex, _fw, fh = make_texture(sdl, ttf, ren, font_small, tr("按键提示：A 启动 · Y 设置 · 双按 B 退出 · 游戏中长按 Select 重启（松手取消）", "Controls: A launch · Y settings · double-tap B exit · in game hold Select to restart (release cancels)"), (180, 180, 180))
    item_tex = []  # (tex_norm, tex_hi, w, h)
    for name, _p in games:
        tn, w, h = make_texture(sdl, ttf, ren, font, "　" + name, (220, 220, 220))
        thi, _, _ = make_texture(sdl, ttf, ren, font, "▶ " + name, (255, 220, 100))
        item_tex.append((tn, thi, w, h))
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

    def draw_frame():
        sdl.SDL_SetRenderDrawColor(ren, 18, 18, 26, 255)
        sdl.SDL_RenderClear(ren)
        y = 30
        if title_tex:
            draw_tex(sdl, title_tex, 40, y, tw, th)
            y += th + 16
        if not games:
            for t, w, h in empty_tex:
                draw_tex(sdl, t, 40, y, w, h)
                y += h + 8
        else:
            # 每页行数按真实字体高计算，确保列表止于单行底栏上方（旧逻辑写死 16 行，
            # 字体高变化时最后一行会画到底栏上，两者重叠）
            row_h = (item_tex[0][3] if item_tex else 28) + 10
            foot_top = 768 - 60 - 12
            # +10 是减去最后一行尾部多余的间距（行底边 = y + (n-1)*row_h + item_h）
            per_page = max(1, (foot_top + 10 - y) // row_h)
            start = max(0, min(idx - per_page // 2, len(games) - per_page)) if len(games) > per_page else 0
            for i in range(start, min(len(games), start + per_page)):
                tn, thi, w, h = item_tex[i]
                if i == idx:
                    # 高亮底条
                    sdl.SDL_SetRenderDrawColor(ren, 55, 48, 28, 255)
                    bar = Rect(24, y - 4, 976, h + 8)
                    sdl.SDL_RenderFillRect(ren, ctypes.byref(bar))
                    sdl.SDL_SetRenderDrawColor(ren, 18, 18, 26, 255)
                    draw_tex(sdl, thi, 40, y, w, h)
                else:
                    draw_tex(sdl, tn, 40, y, w, h)
                y += h + 10
        # 底栏一行：操作提示 + 游戏内 Select 重启说明；固定画在最底部，不参与列表分页
        if foot_tex:
            draw_tex(sdl, foot_tex, 40, 768 - 60, _fw, fh)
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
    for t in (title_tex, foot_tex):
        if t:
            sdl.SDL_DestroyTexture(t)
    for tn, thi, _w, _h in item_tex:
        if tn: sdl.SDL_DestroyTexture(tn)
        if thi: sdl.SDL_DestroyTexture(thi)
    for t, _w, _h in empty_tex:
        if t: sdl.SDL_DestroyTexture(t)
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
