#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Generate PocketRM-style cover art for newly added EasyRPG games (pure app).

Reference: PocketRM bin/auto-cover.py (build_cover / box_blur / dim / write_png).
Runs on the handheld with stdlib + ctypes SDL2_image/SDL2_ttf only (no PIL, no
pip, no writes to the system partition or /usr/bin/banana-ui).

For every game extracts the in-game Title/ picture from the existing unpack
cache, .zip, .squashfs mount or game folder, then writes:

  assets/generated/<md5(path)[:12]>.png        crisp title art (<=640 wide)
  assets/gameicons_blur/<md5(path)[:12]>.png   140x132 blurred dimmed backdrop
    -> picker grid: blurred backdrop + centered crisp art (PocketRM style)

  <game-dir>/media/box/<stem>.png              320x448 BananaOS shelf boxart
    -> system shelf: same blurred backdrop + centered crisp art + title line
    Only generated when missing; --shelf-force overwrites existing boxart.

Usage:
  python3 bin/auto-cover-app.py [--force] [--shelf-force] [--limit N] [--dry-run]
"""
import ctypes
import hashlib
import importlib.util
import os
import re
import struct
import subprocess
import sys
import zipfile
import zlib

APP = "/data/store/apps/easyrpg"
GEN_DIR = os.path.join(APP, "assets", "generated")
BLUR_DIR = os.path.join(APP, "assets", "gameicons_blur")
LOCK = "/tmp/easyrpg-app-autocover.lock"
CW, CH = 140, 132
DARK = (18, 17, 23)
DIM = 0.45
SF = 0.25            # blur on a quarter-size buffer (linear-op equivalent)
BLUR_R = 2           # ~ radius 8 at full card resolution
BLUR_PASSES = 3
MAX_CRISP = 640
# BananaOS shelf box geometry (matches build_shelf_boxes.py / old auto-cover.py)
BW, BH, BIMG_H = 320, 448, 260
BLINE_Y, BLINE_H = 263, 8
BDIV = (74, 128, 194)
BLOW = (18, 20, 28)
BSF = 0.25
BBLUR_R, BBLUR_PASSES, BDIM = 2, 3, 0.55
FONTS = (
    "/usr/share/banana/rnds/fonts/fusion-pixel-12px-proportional-zh_hans.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
)
IMG_EXTS = (".png", ".jpg", ".jpeg", ".bmp", ".webp")
CACHE_ROOTS = (
    "/data/roms/easyrpg/.easyrpg-sqcache",
    "/data/roms/easyrpg/.easyrpg-zipcache",
    "/run/sd2/roms/easyrpg/.easyrpg-sqcache",
    "/run/sd2/roms/easyrpg/.easyrpg-zipcache",
)

VP = ctypes.c_void_p


class Surface(ctypes.Structure):
    _fields_ = [("flags", ctypes.c_uint32), ("format", VP),
                ("w", ctypes.c_int), ("h", ctypes.c_int),
                ("pitch", ctypes.c_int), ("pixels", VP)]


class Color(ctypes.Structure):
    _fields_ = [("r", ctypes.c_ubyte), ("g", ctypes.c_ubyte),
                ("b", ctypes.c_ubyte), ("a", ctypes.c_ubyte)]


_sdl = _img = _ttf = None


def init_sdl():
    global _sdl, _img, _ttf
    if _sdl is not None:
        return True
    try:
        _sdl = ctypes.CDLL("libSDL2-2.0.so.0")
        _img = ctypes.CDLL("libSDL2_image-2.0.so.0")
        try:
            _ttf = ctypes.CDLL("libSDL2_ttf-2.0.so.0")
        except OSError:
            _ttf = None
    except OSError:
        _sdl = None
        return False
    _sdl.SDL_Init.argtypes = [ctypes.c_uint32]
    _sdl.SDL_Init(0)
    _sdl.SDL_ConvertSurfaceFormat.restype = VP
    _sdl.SDL_ConvertSurfaceFormat.argtypes = [VP, ctypes.c_uint32, ctypes.c_uint32]
    _sdl.SDL_FreeSurface.argtypes = [VP]
    _sdl.SDL_RWFromConstMem.restype = VP
    _sdl.SDL_RWFromConstMem.argtypes = [VP, ctypes.c_int]
    _sdl.SDL_CreateRGBSurfaceWithFormat.restype = VP
    _sdl.SDL_CreateRGBSurfaceWithFormat.argtypes = [
        ctypes.c_uint32, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_uint32]
    _sdl.SDL_UpperBlitScaled.restype = ctypes.c_int
    _sdl.SDL_UpperBlitScaled.argtypes = [VP, VP, VP, VP]
    _img.IMG_Load_RW.restype = VP
    _img.IMG_Load_RW.argtypes = [VP, ctypes.c_int]
    if _ttf is not None:
        try:
            _ttf.TTF_Init()
            _ttf.TTF_OpenFont.restype = VP
            _ttf.TTF_OpenFont.argtypes = [ctypes.c_char_p, ctypes.c_int]
            _ttf.TTF_CloseFont.argtypes = [VP]
            _ttf.TTF_SizeUTF8.restype = ctypes.c_int
            _ttf.TTF_SizeUTF8.argtypes = [VP, ctypes.c_char_p,
                                          ctypes.POINTER(ctypes.c_int),
                                          ctypes.POINTER(ctypes.c_int)]
            _ttf.TTF_RenderUTF8_Blended.restype = VP
            _ttf.TTF_RenderUTF8_Blended.argtypes = [VP, ctypes.c_char_p, Color]
        except Exception:
            _ttf = None
    return True


def scale_surface(surf, tw, th):
    tw, th = max(1, int(tw)), max(1, int(th))
    dst = _sdl.SDL_CreateRGBSurfaceWithFormat(0, tw, th, 32, 0x16462004)
    if dst:
        _sdl.SDL_UpperBlitScaled(surf, None, dst, None)
    return dst


def load_surface(data):
    """Decode image bytes into a normalized RGBA8888 surface.

    Converting first avoids SDL_UpperBlitScaled blit-map failures on indexed
    or RGB565 PNGs when downscaling on the handheld's SDL2.
    """
    if not data:
        return None
    buf = ctypes.create_string_buffer(bytes(data), len(data))
    rw = _sdl.SDL_RWFromConstMem(ctypes.cast(buf, VP), len(data))
    if not rw:
        return None
    raw = _img.IMG_Load_RW(rw, 1)
    if not raw:
        return None
    conv = _sdl.SDL_ConvertSurfaceFormat(raw, 0x16462004, 0)
    if conv:
        _sdl.SDL_FreeSurface(raw)
        return conv
    return raw


def surface_rgba(surf):
    """Return (w, h, RGBA bytearray) from an SDL surface."""
    if not surf:
        return None
    conv = _sdl.SDL_ConvertSurfaceFormat(surf, 0x16462004, 0)
    target = conv or surf
    S = ctypes.cast(target, ctypes.POINTER(Surface)).contents
    w, h, pitch = S.w, S.h, S.pitch
    raw = bytes((ctypes.c_ubyte * (pitch * h)).from_address(S.pixels))
    row = w * 4
    if pitch != row:
        raw = b"".join(raw[y * pitch:y * pitch + row] for y in range(h))
    # RGBA8888 little-endian memory order is BGRA -> RGBA
    rgba = bytearray(w * h * 4)
    rgba[0::4] = raw[3::4]
    rgba[1::4] = raw[2::4]
    rgba[2::4] = raw[1::4]
    rgba[3::4] = raw[0::4]
    if conv:
        _sdl.SDL_FreeSurface(conv)
    return w, h, rgba


def surface_rgb(surf):
    """Return (w, h, RGB bytearray) from an SDL surface."""
    got = surface_rgba(surf)
    if not got:
        return None
    w, h, rgba = got
    rgb = bytearray(w * h * 3)
    rgb[0::3] = rgba[0::4]
    rgb[1::3] = rgba[1::4]
    rgb[2::3] = rgba[2::4]
    return w, h, rgb


def write_png(path, w, h, rgb):
    raw = bytearray()
    stride = w * 3
    for y in range(h):
        raw.append(0)
        raw.extend(rgb[y * stride:(y + 1) * stride])

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data +
                struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n" +
           chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) +
           chunk(b"IDAT", zlib.compress(bytes(raw), 6)) + chunk(b"IEND", b""))
    tmp = "%s.tmp.%d" % (path, os.getpid())
    with open(tmp, "wb") as f:
        f.write(png)
    os.replace(tmp, path)


def box_blur_rgb(src, w, h, r=BLUR_R, passes=BLUR_PASSES):
    """Separable box blur with edge clamping (PocketRM auto-cover.py)."""
    buf = bytearray(src)
    for _ in range(passes):
        for horizontal in (True, False):
            dst = bytearray(len(buf))
            n = w if horizontal else h
            lines = h if horizontal else w
            stride = 3 if horizontal else w * 3
            line_step = w * 3 if horizontal else 3
            span = 2 * r + 1
            for ln in range(lines):
                base = ln * line_step
                acc = [0, 0, 0]
                for k in range(-r, r + 1):
                    p = base + min(max(k, 0), n - 1) * stride
                    acc[0] += src[p]
                    acc[1] += src[p + 1]
                    acc[2] += src[p + 2]
                for i in range(n):
                    p = base + i * stride
                    dst[p] = acc[0] // span
                    dst[p + 1] = acc[1] // span
                    dst[p + 2] = acc[2] // span
                    po = base + min(max(i - r, 0), n - 1) * stride
                    pi = base + min(max(i + r + 1, 0), n - 1) * stride
                    acc[0] += src[pi] - src[po]
                    acc[1] += src[pi + 1] - src[po + 1]
                    acc[2] += src[pi + 2] - src[po + 2]
            buf = dst
    return buf


def nearest_rgb(src, sw, sh, dw, dh):
    out = bytearray(dw * dh * 3)
    xmap = [min(sw - 1, (x * sw) // dw) for x in range(dw)]
    for y in range(dh):
        sy = min(sh - 1, (y * sh) // dh)
        sbase = sy * sw * 3
        dbase = y * dw * 3
        for dx, sx in enumerate(xmap):
            si, di = sbase + sx * 3, dbase + dx * 3
            out[di] = src[si]
            out[di + 1] = src[si + 1]
            out[di + 2] = src[si + 2]
    return out


def dim_rgb(src, dim=DIM):
    out = bytearray(len(src))
    for c, base in enumerate(DARK):
        lut = bytes((int(i * (1 - dim) + base * dim) for i in range(256)))
        out[c::3] = src[c::3].translate(lut)
    return out


def build_pair(data, crisp_path, blur_path):
    """Write crisp title art and PocketRM-style blurred 140x132 backdrop."""
    surf = load_surface(data)
    if not surf:
        return False
    try:
        S = ctypes.cast(surf, ctypes.POINTER(Surface)).contents
        w, h = max(1, S.w), max(1, S.h)
        sc = min(1.0, MAX_CRISP / float(max(w, h)))
        cw, ch = max(1, int(round(w * sc))), max(1, int(round(h * sc)))
        small = scale_surface(surf, cw, ch)
        if not small:
            return False
        got = surface_rgb(small)
        _sdl.SDL_FreeSurface(small)
        if not got:
            return False
        _, _, crisp = got
        write_png(crisp_path, cw, ch, crisp)

        sw, sh = max(8, int(round(CW * SF))), max(8, int(round(CH * SF)))
        cover = max(sw / float(w), sh / float(h))
        pw, ph = max(sw, int(round(w * cover))), max(sh, int(round(h * cover)))
        pre = scale_surface(surf, pw, ph)
        if not pre:
            return False
        got = surface_rgb(pre)
        _sdl.SDL_FreeSurface(pre)
        if not got:
            return False
        pw, ph, prgb = got
        ox, oy = (pw - sw) // 2, (ph - sh) // 2
        tiny = bytearray(sw * sh * 3)
        for y in range(sh):
            si = ((oy + y) * pw + ox) * 3
            tiny[y * sw * 3:(y + 1) * sw * 3] = prgb[si:si + sw * 3]
        blurred = box_blur_rgb(tiny, sw, sh)
        bg = dim_rgb(nearest_rgb(blurred, sw, sh, CW, CH))
        write_png(blur_path, CW, CH, bg)
        return True
    finally:
        _sdl.SDL_FreeSurface(surf)


def cover_scaled_rgb(surf, w, h, dw, dh):
    """Cover-crop an SDL surface to dw x dh and return RGB bytes."""
    cov = max(dw / float(w), dh / float(h))
    pw, ph = max(dw, int(round(w * cov))), max(dh, int(round(h * cov)))
    pre = scale_surface(surf, pw, ph)
    if not pre:
        return None
    got = surface_rgb(pre)
    _sdl.SDL_FreeSurface(pre)
    if not got:
        return None
    pw, ph, prgb = got
    ox, oy = (pw - dw) // 2, (ph - dh) // 2
    out = bytearray(dw * dh * 3)
    for y in range(dh):
        si = ((oy + y) * pw + ox) * 3
        out[y * dw * 3:(y + 1) * dw * 3] = prgb[si:si + dw * 3]
    return out


def render_title_lines(text, max_w=BW - 32):
    """Render CJK shelf title via SDL2_ttf, wrapping into at most two lines."""
    if _ttf is None or not text:
        return []
    fp = next((p for p in FONTS if os.path.isfile(p)), None)
    if not fp:
        return []
    text = text.strip()
    for size in range(32, 15, -2):
        font = _ttf.TTF_OpenFont(fp.encode("utf-8"), size)
        if not font:
            continue

        def measure(s):
            tw, th = ctypes.c_int(), ctypes.c_int()
            _ttf.TTF_SizeUTF8(font, s.encode("utf-8"), ctypes.byref(tw), ctypes.byref(th))
            return tw.value

        if measure(text) <= max_w:
            lines = [text]
        else:
            # Word-aware wrap: keep Latin/number runs intact, break CJK by char.
            tokens = []
            for tok in re.findall(r"[A-Za-z0-9_.\-]+|\s+|.", text):
                if not tok.isspace() and measure(tok) > max_w:
                    tokens.extend(list(tok))
                else:
                    tokens.append(tok)
            lines, cur = [], ""
            for tok in tokens:
                if tok.isspace():
                    if cur.strip():
                        cur += " "
                    continue
                if measure((cur + tok).rstrip()) <= max_w or not cur.strip():
                    cur += tok
                else:
                    lines.append(cur.rstrip())
                    cur = tok
            if cur.strip():
                lines.append(cur.rstrip())
        if len(lines) <= 2:
            out = []
            for ln in lines:
                surf = _ttf.TTF_RenderUTF8_Blended(
                    font, ln.encode("utf-8"), Color(255, 255, 255, 255))
                got = surface_rgba(surf)
                if surf:
                    _sdl.SDL_FreeSurface(surf)
                if got:
                    out.append(got)
            _ttf.TTF_CloseFont(font)
            return out
        _ttf.TTF_CloseFont(font)
    return []


def build_box(data, stem, path):
    """Compose 320x448 BananaOS shelf boxart in PocketRM style.

    Wide title art -> blurred dimmed cover-crop backdrop + centered crisp art.
    Portrait/square art -> cover-crop fill. Bottom: blue rule + white title.
    """
    surf = load_surface(data)
    if not surf:
        return False
    try:
        S = ctypes.cast(surf, ctypes.POINTER(Surface)).contents
        w, h = max(1, S.w), max(1, S.h)
        ratio = w / float(h)
        if ratio <= 1.5 and w >= 120 and h >= 120:
            top = cover_scaled_rgb(surf, w, h, BW, BIMG_H)
            if top is None:
                return False
        else:
            sw, sh = max(8, int(round(BW * BSF))), max(8, int(round(BIMG_H * BSF)))
            tiny = cover_scaled_rgb(surf, w, h, sw, sh)
            if tiny is None:
                return False
            blurred = box_blur_rgb(tiny, sw, sh, BBLUR_R, BBLUR_PASSES)
            top = dim_rgb(nearest_rgb(blurred, sw, sh, BW, BIMG_H), BDIM)

        # Centered crisp title art over the blurred backdrop.
        fit = min(BW / float(w), (BIMG_H - 16) / float(h))
        cw, ch = max(1, int(round(w * fit))), max(1, int(round(h * fit)))
        crisp_s = scale_surface(surf, cw, ch)
        if not crisp_s:
            return False
        got = surface_rgba(crisp_s)
        _sdl.SDL_FreeSurface(crisp_s)
        if not got:
            return False
        cw, ch, crgba = got
        ox, oy = (BW - cw) // 2, (BIMG_H - ch) // 2
        for y in range(ch):
            for x in range(cw):
                si = (y * cw + x) * 4
                a = crgba[si + 3]
                if not a:
                    continue
                di = ((oy + y) * BW + (ox + x)) * 3
                if a == 255:
                    top[di] = crgba[si]
                    top[di + 1] = crgba[si + 1]
                    top[di + 2] = crgba[si + 2]
                else:
                    for c in range(3):
                        top[di + c] = (top[di + c] * (255 - a) + crgba[si + c] * a) // 255

        canvas = bytearray(BW * BH * 3)
        canvas[:BIMG_H * BW * 3] = top
        rule = bytes(BDIV) * BW
        for y in range(BLINE_Y, BLINE_Y + BLINE_H):
            canvas[y * BW * 3:(y + 1) * BW * 3] = rule
        low = bytes(BLOW) * BW
        for y in range(BLINE_Y + BLINE_H, BH):
            canvas[y * BW * 3:(y + 1) * BW * 3] = low

        lines = render_title_lines(stem)
        if lines:
            gap = 6
            total_h = sum(th for _, th, _ in lines) + gap * (len(lines) - 1)
            y = BLINE_Y + BLINE_H + max(0, (BH - BLINE_Y - BLINE_H - total_h) // 2)
            for tw, th, trgba in lines:
                x0 = max(0, (BW - tw) // 2)
                for ly in range(th):
                    dy = y + ly
                    if dy >= BH:
                        break
                    for x in range(tw):
                        dx = x0 + x
                        if dx >= BW:
                            continue
                        si = (ly * tw + x) * 4
                        a = trgba[si + 3]
                        if a <= 8:
                            continue
                        di = (dy * BW + dx) * 3
                        for c in range(3):
                            v = trgba[si + c]
                            canvas[di + c] = ((canvas[di + c] * (255 - a) + v * a) // 255
                                             if a < 255 else v)
                y += th + gap
        write_png(path, BW, BH, canvas)
        return True
    finally:
        _sdl.SDL_FreeSurface(surf)


def title_score(fn, depth=0):
    base = os.path.splitext(os.path.basename(fn))[0].lower()
    score = 100 - depth * 10
    if re.search(r"\d+$", base):
        score -= 30
        m = re.search(r"(\d+)$", base)
        score -= min(20, int(m.group(1)) * 2)
    if any(k in base for k in ("title", "タイトル", "標題", "僞僀僩儖", "題")):
        score += 25
    return score


def best_title(candidates):
    """candidates: list of (score, bytes). Return highest scoring image bytes."""
    if not candidates:
        return None
    candidates.sort(key=lambda x: x[0], reverse=True)
    return candidates[0][1]


def title_in_dir(root):
    cands = []
    for base, dirs, files in os.walk(root):
        depth = os.path.relpath(base, root).count(os.sep)
        name = os.path.basename(base).lower()
        if name == "title" or name.startswith("titles"):
            for fn in files:
                if fn.lower().endswith(IMG_EXTS) and not fn.startswith("."):
                    p = os.path.join(base, fn)
                    try:
                        blob = open(p, "rb").read(8 * 1024 * 1024)
                    except OSError:
                        continue
                    if blob[:4] == b"\x89PNG" or blob[:2] == b"\xff\xd8" or blob[:2] == b"BM":
                        cands.append((title_score(fn, depth) + (15 if name == "title" else 0), blob))
    return best_title(cands)


def title_in_zip(path):
    cands = []
    try:
        with zipfile.ZipFile(path) as z:
            for info in z.infolist():
                if info.is_dir() or not info.filename.lower().endswith(IMG_EXTS):
                    continue
                parts = info.filename.replace("\\", "/").split("/")
                tdir = [p for p in parts[:-1] if p.lower() == "title" or p.lower().startswith("titles")]
                if not tdir:
                    continue
                try:
                    blob = z.read(info)
                except Exception:
                    continue
                if blob[:4] == b"\x89PNG" or blob[:2] == b"\xff\xd8" or blob[:2] == b"BM":
                    cands.append((title_score(info.filename, len(parts) - len(tdir)), blob))
    except Exception:
        return None
    return best_title(cands)


def path_variants(path):
    out = {path, path.lower()}
    out.add(path.replace("/data/roms/EASYRPG", "/data/roms/easyrpg"))
    out.add(path.replace("/run/sd2/Roms/EASYRPG", "/run/sd2/roms/easyrpg"))
    return out


def cache_key(path):
    return hashlib.md5(path.encode("utf-8")).hexdigest()[:12]


def box_path_for(path):
    """BananaOS box rule: <roms>/media/box/<game-stem>.png (png before jpg)."""
    stem = os.path.splitext(os.path.basename(path))[0]
    return os.path.join(os.path.dirname(path), "media", "box", stem + ".png")


def title_for_game(path):
    low = path.lower()
    # 1) Existing unpack cache (fastest, no mount)
    for var in path_variants(path):
        key = cache_key(var)
        for root in CACHE_ROOTS:
            d = os.path.join(root, key)
            if os.path.isfile(os.path.join(d, "RPG_RT.ldb")):
                got = title_in_dir(d)
                if got:
                    return got
    # 2) Zip archive
    if low.endswith(".zip") and os.path.isfile(path):
        got = title_in_zip(path)
        if got:
            return got
    # 3) Read-only squashfs mount
    if low.endswith((".squashfs", ".sqsh")) and os.path.isfile(path):
        key = cache_key(path)
        mnt = "/tmp/easyrpg-app-cover-%s" % key
        try:
            os.makedirs(mnt, exist_ok=True)
            r = subprocess.run(["mount", "-t", "squashfs", "-o", "loop,ro", path, mnt],
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            if r.returncode == 0:
                try:
                    got = title_in_dir(mnt)
                finally:
                    subprocess.run(["umount", mnt], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                if got:
                    return got
        except Exception:
            pass
        finally:
            subprocess.run(["umount", mnt], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            try:
                os.rmdir(mnt)
            except OSError:
                pass
    # 4) Plain game directory
    if os.path.isdir(path):
        return title_in_dir(path)
    return None


def load_picker():
    if APP not in sys.path:
        sys.path.insert(0, APP)
    spec = importlib.util.spec_from_file_location("easyrpg_picker_ds", os.path.join(APP, "easyrpg-picker.py"))
    mod = importlib.util.module_from_spec(spec)
    sys.modules["easyrpg_picker_ds"] = mod
    spec.loader.exec_module(mod)
    return mod


def run(force=False, shelf_force=False, limit=0, dry=False):
    picker = load_picker()
    import gameinfo
    db = gameinfo.load()
    games = picker.scan_games()
    os.makedirs(GEN_DIR, exist_ok=True)
    os.makedirs(BLUR_DIR, exist_ok=True)

    app_jobs, shelf_jobs = [], []
    for name, path in games:
        box = box_path_for(path)
        scraped = os.path.isfile(box)
        if not (db.get(name) and gameinfo.icon_path(db[name])):
            key = cache_key(path)
            cp = os.path.join(GEN_DIR, key + ".png")
            bp = os.path.join(BLUR_DIR, key + ".png")
            if force or not (os.path.isfile(cp) and os.path.isfile(bp)):
                # A device-scraped box means no scraping on our side: reuse
                # that art for the picker pair instead of extracting titles.
                app_jobs.append((name, path, cp, bp, box if scraped else None))
        # Never rebuild a scraped box (even with --shelf-force): the handheld
        # is the source of truth for shelf covers.
        if not scraped:
            shelf_jobs.append((name, path, box))
    if limit:
        app_jobs, shelf_jobs = app_jobs[:limit], shelf_jobs[:limit]
    if dry:
        for name, path, _, _, sc in app_jobs:
            print("would picker:", name, path, "(reuse scraped)" if sc else "")
        for name, path, box in shelf_jobs:
            print("would shelf:", name, box)
        return len(app_jobs) + len(shelf_jobs)

    if (app_jobs or shelf_jobs) and not init_sdl():
        print("SDL2_image unavailable", file=sys.stderr)
        return 0
    by_path = {}
    for name, path, cp, bp, scraped in app_jobs:
        j = by_path.setdefault(path, {"name": name, "app": [], "shelf": [], "scraped": None})
        j["app"].append((cp, bp))
        if scraped:
            j["scraped"] = scraped
    for name, path, box in shelf_jobs:
        j = by_path.setdefault(path, {"name": name, "app": [], "shelf": [], "scraped": None})
        j["shelf"].append(box)

    made = shelf_made = 0
    for path, job in by_path.items():
        name = job["name"]
        if job["scraped"]:
            # Reuse the device-scraped cover art (no game extraction at all).
            try:
                with open(job["scraped"], "rb") as fh:
                    data = fh.read()
            except Exception as e:
                print("scraped read fail:", name, repr(e), file=sys.stderr)
                data = None
        else:
            try:
                data = title_for_game(path)
            except Exception as e:
                print("extract fail:", name, repr(e), file=sys.stderr)
                data = None
        if not data:
            print("no title:", name, path)
            continue
        for cp, bp in job["app"]:
            try:
                if build_pair(data, cp, bp):
                    made += 1
                    print("picker cover%s:" % (" (scraped)" if job["scraped"] else ""),
                          name, cache_key(path))
            except Exception as e:
                print("pair fail:", name, repr(e), file=sys.stderr)
        for box in job["shelf"]:
            try:
                os.makedirs(os.path.dirname(box), exist_ok=True)
                if build_box(data, name, box):
                    shelf_made += 1
                    print("shelf box:", name, box)
            except Exception as e:
                print("box fail:", name, repr(e), file=sys.stderr)
    print("auto-cover: %d/%d picker, %d/%d shelf, %d games total"
          % (made, len(app_jobs), shelf_made, len(shelf_jobs), len(games)))
    return made + shelf_made


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    force = "--force" in argv
    shelf_force = "--shelf-force" in argv
    dry = "--dry-run" in argv
    limit = 0
    if "--limit" in argv:
        i = argv.index("--limit")
        if i + 1 < len(argv):
            limit = max(0, int(argv[i + 1]))
    if "--path" in argv:
        i = argv.index("--path")
        if i + 1 >= len(argv):
            return 2
        path = argv[i + 1]
        os.makedirs(GEN_DIR, exist_ok=True)
        os.makedirs(BLUR_DIR, exist_ok=True)
        if not init_sdl():
            print("SDL2_image unavailable", file=sys.stderr)
            return 1
        data = title_for_game(path)
        if not data:
            print("no title:", path)
            return 1
        key = cache_key(path)
        ok = build_pair(data, os.path.join(GEN_DIR, key + ".png"),
                        os.path.join(BLUR_DIR, key + ".png"))
        print("path cover:", key, ok, path)
        return 0 if ok else 1
    if os.path.isdir(LOCK) and not force and not shelf_force and not dry:
        return 0
    try:
        os.mkdir(LOCK)
    except FileExistsError:
        return 0
    try:
        run(force=force, shelf_force=shelf_force, limit=limit, dry=dry)
    finally:
        try:
            os.rmdir(LOCK)
        except OSError:
            pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
