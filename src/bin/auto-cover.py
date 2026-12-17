#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""自动封面生成器 — 为 EasyRPG 游戏目录里缺封面的游戏生成货架图标。

用法（在掌机上）：
    python3 /data/store/apps/easyrpg/auto-cover.py            # 扫描并生成缺的封面
    python3 /data/store/apps/easyrpg/auto-cover.py --force     # 连已有封面一起重生成
    python3 /data/store/apps/easyrpg/auto-cover.py --dry-run   # 只列出要处理的游戏

规则：
  * 封面路径 = <roms>/easyrpg/media/box/<游戏文件名去扩展名>.png
    （banana-ui 的 box 规则：先 png 后 jpg，按文件名 stem 匹配）
  * 游戏包（.squashfs/.sqsh）里若有 Title/ 目录下的 PNG，取最浅的一张作上半图；
    没有则上半用深蓝渐变。
  * 下半统一：深蓝灰底 (18,20,28)，白色游戏名居中，中间一道蓝色分隔线。
  * 幂等：默认跳过已存在的封面；--force 才覆盖。
  * 只处理游戏（*.squashfs / *.sqsh / 含 RPG_RT.ldb 的游戏文件夹 / *.zip），
    不碰 media、.easyrpg-sqcache 等目录。

实现说明：
  掌机无 PIL/ImageMagick，故用 ctypes 调系统自带的 libSDL2_image（解码标题图）
  与 libSDL2_ttf（渲染中文，字体用系统 fusion-pixel CJK），像素合成后用
  标准库 zlib 手写 PNG。无任何 pip 依赖。
"""

import os
import sys
import ctypes
import struct
import zlib
import glob

# ---------------- 路径与常量 ----------------
DATA = os.environ.get("DATA", "/data")
ROMS = os.environ.get("ROMS_DIR") or os.path.join(DATA, "roms", "easyrpg")
BOX = os.path.join(ROMS, "media", "box")
FONT = "/usr/share/banana/rnds/fonts/fusion-pixel-12px-proportional-zh_hans.ttf"
FONT_FALLBACKS = [
    FONT,
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/truetype/freefont/FreeSans.ttf",
]

W, H = 320, 448
IMG_H = 260           # 上半图片区高度
LINE_Y = 263          # 分隔线起始 y
LINE_H = 8
BG_TOP = (9, 9, 18)   # 渐变起点（y=0）
BG_BOT = (25, 25, 50) # 渐变终点（y=IMG_H）
BG_LOW = (18, 20, 28) # 下半底色
LINE_C = (74, 128, 194)
TEXT_C = (255, 255, 255)

GAME_EXT = (".squashfs", ".sqsh")

# ---------------- SDL ctypes ----------------
VP = ctypes.c_void_p

class Color(ctypes.Structure):
    _fields_ = [("r", ctypes.c_ubyte), ("g", ctypes.c_ubyte),
                ("b", ctypes.c_ubyte), ("a", ctypes.c_ubyte)]

class PixelFormat(ctypes.Structure):
    _fields_ = [("format", ctypes.c_uint32), ("palette", VP),
                ("bits_per_pixel", ctypes.c_ubyte), ("bytes_per_pixel", ctypes.c_ubyte),
                ("Rmask", ctypes.c_uint32), ("Gmask", ctypes.c_uint32),
                ("Bmask", ctypes.c_uint32), ("Amask", ctypes.c_uint32)]

class Surface(ctypes.Structure):
    _fields_ = [("flags", ctypes.c_uint32), ("format", ctypes.POINTER(PixelFormat)),
                ("w", ctypes.c_int), ("h", ctypes.c_int),
                ("pitch", ctypes.c_int), ("pixels", VP)]

_sdl = _img = _ttf = None
_font = None

def init_sdl():
    global _sdl, _img, _ttf, _font
    if _sdl is not None:
        return True
    try:
        _sdl = ctypes.CDLL("libSDL2-2.0.so.0")
        _img = ctypes.CDLL("libSDL2_image-2.0.so.0")
        _ttf = ctypes.CDLL("libSDL2_ttf-2.0.so.0")
    except OSError:
        _sdl = None
        return False
    _sdl.SDL_Init.argtypes = [ctypes.c_uint32]
    _sdl.SDL_Init(0x00000020)  # VIDEO
    _img.IMG_Load.restype = VP
    _img.IMG_Load.argtypes = [ctypes.c_char_p]
    _sdl.SDL_ConvertSurfaceFormat.restype = VP
    _sdl.SDL_ConvertSurfaceFormat.argtypes = [VP, ctypes.c_uint32, ctypes.c_uint32]
    _sdl.SDL_FreeSurface.argtypes = [VP]
    _ttf.TTF_Init()
    _ttf.TTF_OpenFont.restype = VP
    _ttf.TTF_OpenFont.argtypes = [ctypes.c_char_p, ctypes.c_int]
    _ttf.TTF_RenderUTF8_Blended.restype = VP
    _ttf.TTF_RenderUTF8_Blended.argtypes = [VP, ctypes.c_char_p, Color]
    _ttf.TTF_SizeUTF8.restype = ctypes.c_int
    _ttf.TTF_SizeUTF8.argtypes = [VP, ctypes.c_char_p,
                                  ctypes.POINTER(ctypes.c_int), ctypes.POINTER(ctypes.c_int)]
    _ttf.TTF_CloseFont.argtypes = [VP]
    for fp in FONT_FALLBACKS:
        if os.path.isfile(fp):
            _font = _ttf.TTF_OpenFont(fp.encode("utf-8"), 28)
            if _font:
                break
    return True

def surface_rgba(surf):
    """把一个 SDL_Surface 统一转成 RGBA，返回 (w, h, bytearray)。"""
    if not surf:
        return None
    # SDL_PIXELFORMAT_RGBA8888 = 0x1000000 | order...；用 ABGR8888(0x16462004) 更通用
    conv = _sdl.SDL_ConvertSurfaceFormat(surf, 0x16462004, 0)  # SDL_PIXELFORMAT_ABGR8888
    target = conv or surf
    S = ctypes.cast(target, ctypes.POINTER(Surface)).contents
    w, h, pitch = S.w, S.h, S.pitch
    raw = (ctypes.c_ubyte * (pitch * h)).from_address(S.pixels)
    out = bytearray(w * h * 4)
    # 实测：转换到 SDL_PIXELFORMAT_RGBA8888(0x16462004) 后，
    # Rmask=0xff000000/Amask=0x000000ff，即内存字节序为 [A,B,G,R]。
    for y in range(h):
        row = y * pitch
        dst = y * w * 4
        for x in range(w):
            src = row + x * 4
            out[dst + x * 4 + 0] = raw[src + 3]  # R
            out[dst + x * 4 + 1] = raw[src + 2]  # G
            out[dst + x * 4 + 2] = raw[src + 1]  # B
            out[dst + x * 4 + 3] = raw[src + 0]  # A
    if conv:
        _sdl.SDL_FreeSurface(conv)
    return w, h, out

def render_text(text, max_w=W - 32):
    """渲染文字到 RGBA surface，过长则缩字号。返回 (w,h,bytearray) 或 None。"""
    if not _font:
        return None
    data = text.encode("utf-8")
    fp = next((p for p in FONT_FALLBACKS if os.path.isfile(p)), None)
    if not fp:
        return None
    size = 28
    while size >= 14:
        # 不同字号重开字体（老版本 SDL_ttf 无 TTF_SetFontSize，统一用 OpenFont）
        f = _ttf.TTF_OpenFont(fp.encode("utf-8"), size)
        if not f:
            size -= 2
            continue
        tw = ctypes.c_int()
        th = ctypes.c_int()
        _ttf.TTF_SizeUTF8(f, data, ctypes.byref(tw), ctypes.byref(th))
        if tw.value <= max_w:
            surf = _ttf.TTF_RenderUTF8_Blended(f, data, Color(TEXT_C[0], TEXT_C[1], TEXT_C[2], 255))
            result = surface_rgba(surf)
            if surf:
                _sdl.SDL_FreeSurface(surf)
            _ttf.TTF_CloseFont(f)
            return result
        _ttf.TTF_CloseFont(f)
        size -= 2
    return None

def load_title_png(path):
    """用 SDL_image 解码 PNG，返回 (w,h,bytearray RGBA) 或 None。"""
    surf = _img.IMG_Load(path.encode("utf-8"))
    if not surf:
        return None
    result = surface_rgba(surf)
    _sdl.SDL_FreeSurface(surf)
    return result

# ---------------- 图片合成 ----------------
def lerp(a, b, t):
    return int(a + (b - a) * t)

def new_canvas():
    buf = bytearray(W * H * 3)
    # 上半渐变
    for y in range(IMG_H):
        t = y / max(1, IMG_H - 1)
        r, g, b = (lerp(BG_TOP[i], BG_BOT[i], t) for i in range(3))
        row = y * W * 3
        for x in range(W):
            buf[row + x * 3] = r
            buf[row + x * 3 + 1] = g
            buf[row + x * 3 + 2] = b
    # 分隔线
    for y in range(LINE_Y, LINE_Y + LINE_H):
        row = y * W * 3
        for x in range(W):
            buf[row + x * 3] = LINE_C[0]
            buf[row + x * 3 + 1] = LINE_C[1]
            buf[row + x * 3 + 2] = LINE_C[2]
    # 下半底色
    for y in range(LINE_Y + LINE_H, H):
        row = y * W * 3
        for x in range(W):
            buf[row + x * 3] = BG_LOW[0]
            buf[row + x * 3 + 1] = BG_LOW[1]
            buf[row + x * 3 + 2] = BG_LOW[2]
    return buf

def paste_title(buf, title):
    """把标题图缩放/裁切铺到上半区（居中裁切，保留宽高比）。"""
    tw, th, data = title
    if tw <= 0 or th <= 0:
        return
    # 按宽度缩放到 W，再垂直居中裁切到 IMG_H；若缩放后高度不足则居中放
    scale = W / tw
    nh = int(th * scale)
    for y in range(min(IMG_H, nh)):
        sy = int((th - IMG_H / scale) / 2) + y if nh >= IMG_H else y
        if sy < 0 or sy >= th:
            continue
        dy = y + (IMG_H - nh) // 2 if nh < IMG_H else y
        if dy < 0 or dy >= IMG_H:
            continue
        for x in range(W):
            sx = x
            if sx >= tw:
                continue
            si = (sy * tw + sx) * 4
            di = (dy * W + x) * 3
            a = data[si + 3] / 255.0
            if a <= 0:
                continue
            for c in range(3):
                v = data[si + c]
                if a < 1:
                    v = int(buf[di + c] * (1 - a) + v * a)
                buf[di + c] = max(0, min(255, v))

def paste_text(buf, text_img):
    tw, th, data = text_img
    x0 = max(0, (W - tw) // 2)
    y0 = 276  # 与现有封面文字基线一致
    for y in range(th):
        dy = y0 + y
        if dy >= H:
            break
        for x in range(tw):
            dx = x0 + x
            if dx >= W:
                continue
            si = (y * tw + x) * 4
            a = data[si + 3]
            if a <= 8:
                continue
            di = (dy * W + dx) * 3
            for c in range(3):
                v = data[si + c]
                if a < 255:
                    v = int(buf[di + c] * (255 - a) / 255 + v * a / 255)
                buf[di + c] = max(0, min(255, v))

def write_png(path, buf):
    """纯标准库写 RGB PNG（filter=0，zlib 压缩）。"""
    raw = bytearray()
    for y in range(H):
        raw.append(0)
        raw.extend(buf[y * W * 3:(y + 1) * W * 3])
    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data +
                struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))
    ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
    png = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) +
           chunk(b"IDAT", zlib.compress(bytes(raw), 9)) + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)

# ---------------- 游戏发现与标题图查找 ----------------
def find_games():
    games = []
    try:
        names = os.listdir(ROMS)
    except OSError:
        return games
    for name in names:
        p = os.path.join(ROMS, name)
        stem = os.path.splitext(name)[0]
        if name.lower().endswith(GAME_EXT):
            games.append((stem, p))
        elif name.lower().endswith(".zip"):
            games.append((stem, p))
        elif os.path.isdir(p) and not name.startswith(".") and name != "media":
            # 游戏文件夹：含 RPG_RT.ldb 才算
            if any(f.lower().startswith("rpg_rt.ldb") for f in os.listdir(p)):
                games.append((stem, p))
    return games

def find_title_png_mounted(game_path):
    """挂载 squashfs，找最浅的 Title/*.png，复制到临时文件后返回路径。"""
    import subprocess
    key = abs(hash(game_path)) & 0xFFFFFFFF
    mnt = "/tmp/easyrpg-cover-mnt-%x" % key
    try:
        os.makedirs(mnt, exist_ok=True)
        subprocess.run(["umount", mnt], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        r = subprocess.run(["mount", "-t", "squashfs", "-o", "loop,ro", game_path, mnt],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if r.returncode != 0:
            return None
        found = []
        for root, dirs, files in os.walk(mnt):
            if os.path.basename(root).lower() == "title":
                for fn in files:
                    if fn.lower().endswith(".png"):
                        found.append(os.path.join(root, fn))
            if found:
                break
        if not found:
            subprocess.run(["umount", mnt], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return None
        # 复制第一张到临时文件（卸载后仍可读）
        tmp = "/tmp/easyrpg-cover-title-%x.png" % key
        with open(found[0], "rb") as src, open(tmp, "wb") as dst:
            dst.write(src.read())
        subprocess.run(["umount", mnt], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            os.rmdir(mnt)
        except OSError:
            pass
        return tmp
    except Exception:
        subprocess.run(["umount", mnt], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return None

def find_title_png_folder(game_path):
    for root, dirs, files in os.walk(game_path):
        if os.path.basename(root).lower() == "title":
            for fn in files:
                if fn.lower().endswith(".png"):
                    return os.path.join(root, fn)
    return None

def find_title_png_zip(game_path):
    """从 zip 里找最浅的 Title/*.png，解压到临时文件返回路径（标准库 zipfile）。"""
    import zipfile
    try:
        z = zipfile.ZipFile(game_path)
    except Exception:
        return None
    try:
        cands = [n for n in z.namelist()
                 if n.lower().endswith(".png") and
                 os.path.basename(os.path.dirname(n)).lower() == "title"]
        if not cands:
            return None
        # 取路径最浅的一张
        cands.sort(key=lambda n: n.count("/"))
        data = z.read(cands[0])
    except Exception:
        return None
    finally:
        z.close()
    tmp = "/tmp/easyrpg-cover-title-%x.png" % (abs(hash(game_path)) & 0xFFFFFFFF)
    try:
        with open(tmp, "wb") as f:
            f.write(data)
        return tmp
    except OSError:
        return None

def title_for_game(game_path):
    low = game_path.lower()
    if low.endswith(GAME_EXT):
        return find_title_png_mounted(game_path)
    if low.endswith(".zip"):
        return find_title_png_zip(game_path)
    if os.path.isdir(game_path):
        return find_title_png_folder(game_path)
    return None

# ---------------- 主流程 ----------------
def display_title(stem):
    """去掉排序前缀 'A ' 这类，作为封面显示名。保留原样最稳妥。"""
    return stem

def process(stem, game_path, force, dry):
    dst = os.path.join(BOX, stem + ".png")
    if not force and os.path.isfile(dst):
        return "skip"
    if dry:
        return "would"
    buf = new_canvas()
    tp = title_for_game(game_path)
    if tp:
        title = load_title_png(tp)
        if title:
            paste_title(buf, title)
        try:
            if tp.startswith("/tmp/easyrpg-cover-title-"):
                os.unlink(tp)
        except OSError:
            pass
    txt = render_text(display_title(stem))
    if txt:
        paste_text(buf, txt)
    os.makedirs(BOX, exist_ok=True)
    write_png(dst, buf)
    return "made"

def main():
    args = sys.argv[1:]
    force = "--force" in args
    dry = "--dry-run" in args
    games = find_games()
    if not games:
        print("no games found in", ROMS)
        return 0
    if not dry and not init_sdl():
        print("SDL2/SDL_ttf/SDL_image unavailable", file=sys.stderr)
        return 1
    made = skipped = would = failed = 0
    for stem, path in sorted(games):
        try:
            r = process(stem, path, force, dry)
        except Exception as e:
            print("FAIL", stem, e, file=sys.stderr)
            failed += 1
            continue
        if r == "made":
            made += 1
            print("made:", stem + ".png")
        elif r == "skip":
            skipped += 1
        else:
            would += 1
            print("would:", stem + ".png")
    print("done: made=%d skipped=%d would=%d failed=%d" % (made, skipped, would, failed))
    return 0

if __name__ == "__main__":
    sys.exit(main())
