#!/usr/bin/env python3
"""Dual-screen app UI output for EasyRPG on BananaOS (pure app, no system patch).

Creates two 640x480 RGBA8888 double-buffered SHM canvases
(/dev/shm/easyrpg-app-top, /dev/shm/easyrpg-app-bottom) and launches the
static pure-app DRM bridge `bin/easyrpg-app-bridge`, which owns both DSI
panels with dumb framebuffers and writes bottom-panel touch back into SHM.

The EasyRPG core .so is untouched; when the user launches a game the bridge
is stopped cleanly so the existing launch-game.sh / game bridge takes over.
"""
import ctypes
import mmap
import os
import struct
import subprocess
import sys
import time
import zlib

W, H = 640, 480
HEADER = 64
FRAME_BYTES = W * H * 4
SIZE = HEADER + FRAME_BYTES * 2
MAGIC = 0x45525055  # "ERPU"
READY = 1

APP_DIR = os.path.dirname(os.path.abspath(__file__))
BRIDGE = os.path.join(APP_DIR, "bin", "easyrpg-app-bridge")
PID_FILE = "/run/banana/easyrpg-app-bridge.pid"
LOG_FILE = "/tmp/easyrpg-app-bridge.log"
TOP_PATH = "/dev/shm/easyrpg-app-top"
BOTTOM_PATH = "/dev/shm/easyrpg-app-bottom"

VP = ctypes.c_void_p
FUSION = b"/usr/share/banana/rnds/fonts/fusion-pixel-12px-proportional-zh_hans.ttf"


class Rect(ctypes.Structure):
    _fields_ = [("x", ctypes.c_int), ("y", ctypes.c_int),
                ("w", ctypes.c_int), ("h", ctypes.c_int)]


class Color(ctypes.Structure):
    _fields_ = [("r", ctypes.c_ubyte), ("g", ctypes.c_ubyte),
                ("b", ctypes.c_ubyte), ("a", ctypes.c_ubyte)]


class PixelFormat(ctypes.Structure):
    _fields_ = [("format", ctypes.c_uint32), ("palette", VP),
                ("BitsPerPixel", ctypes.c_ubyte), ("BytesPerPixel", ctypes.c_ubyte),
                ("Rloss", ctypes.c_ubyte), ("Gloss", ctypes.c_ubyte),
                ("Bloss", ctypes.c_ubyte), ("Aloss", ctypes.c_ubyte),
                ("Rshift", ctypes.c_ubyte), ("Gshift", ctypes.c_ubyte),
                ("Bshift", ctypes.c_ubyte), ("Ashift", ctypes.c_ubyte),
                ("Rmask", ctypes.c_uint32), ("Gmask", ctypes.c_uint32),
                ("Bmask", ctypes.c_uint32), ("Amask", ctypes.c_uint32)]


class Surface(ctypes.Structure):
    _fields_ = [("flags", ctypes.c_uint32), ("format", ctypes.POINTER(PixelFormat)),
                ("w", ctypes.c_int), ("h", ctypes.c_int), ("pitch", ctypes.c_int),
                ("pixels", VP)]


_SDL = ctypes.CDLL("libSDL2-2.0.so.0")
_SDL.SDL_ConvertSurfaceFormat.restype = VP
_SDL.SDL_ConvertSurfaceFormat.argtypes = [VP, ctypes.c_uint32, ctypes.c_uint32]
_SDL.SDL_FreeSurface.argtypes = [VP]
_SDL.SDL_CreateRGBSurfaceFrom.restype = VP
_SDL.SDL_CreateRGBSurfaceFrom.argtypes = [
    VP, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
    ctypes.c_uint32, ctypes.c_uint32, ctypes.c_uint32, ctypes.c_uint32]
_SDL.SDL_FillRect.argtypes = [VP, ctypes.POINTER(Rect), ctypes.c_uint32]
_SDL.SDL_UpperBlit.argtypes = [VP, ctypes.POINTER(Rect), VP, ctypes.POINTER(Rect)]
_SDL.SDL_UpperBlitScaled.argtypes = [VP, ctypes.POINTER(Rect), VP, ctypes.POINTER(Rect)]
_SDL.SDL_SetSurfaceBlendMode.argtypes = [VP, ctypes.c_int]
ABGR8888 = 0x16762004  # SDL_PIXELFORMAT_ABGR8888: little-endian bytes R,G,B,A
                       # (verified via SDL_MasksToPixelFormatEnum on device SDL2)
RMASK, GMASK, BMASK, AMASK = 0x000000FF, 0x0000FF00, 0x00FF0000, 0xFF000000


def _rgba_color(c):
    """Pack RGB(A) into the ABGR8888 surface pixel value."""
    return (255 << 24) | (int(c[2]) << 16) | (int(c[1]) << 8) | int(c[0])


def _wrap_rgba(data, w, h):
    """Wrap RGBA8888 bytes as a SDL_Surface without copying pixels."""
    keep = ctypes.c_char_p(data)
    surf = _SDL.SDL_CreateRGBSurfaceFrom(keep, w, h, 32, w * 4,
                                         RMASK, GMASK, BMASK, AMASK)
    return surf, keep


def surface_to_rgba(surf_ptr):
    """Convert any SDL_Surface to (RGBA8888 bytes, w, h) in memory R,G,B,A order.

    Uses SDL's own pixel conversion for RGB24 / indexed PNGs / ARGB8888.
    ABGR8888 already matches our byte order, so the common case is a single copy.
    """
    if not surf_ptr:
        return (b"", 0, 0)
    s = ctypes.cast(surf_ptr, ctypes.POINTER(Surface)).contents
    conv = surf_ptr
    if s.format.contents.format != ABGR8888:
        conv = _SDL.SDL_ConvertSurfaceFormat(surf_ptr, ABGR8888, 0)
        if not conv:
            return (b"", 0, 0)
        s = ctypes.cast(conv, ctypes.POINTER(Surface)).contents
    w, h, pitch = s.w, s.h, s.pitch
    if w <= 0 or h <= 0:
        if conv != surf_ptr:
            _SDL.SDL_FreeSurface(conv)
        return (b"", 0, 0)
    if pitch == w * 4:
        out = ctypes.string_at(s.pixels, pitch * h)
    else:
        out = b"".join(ctypes.string_at(s.pixels + y * pitch, w * 4)
                       for y in range(h))
    if conv != surf_ptr:
        _SDL.SDL_FreeSurface(conv)
    return (out, w, h)


class Canvas:
    """Double-buffered SHM canvas; seq is published after pixels are written."""

    def __init__(self, path):
        self.path = path
        fd = os.open(path, os.O_RDWR | os.O_CREAT, 0o600)
        if os.fstat(fd).st_size != SIZE:
            os.ftruncate(fd, SIZE)
        self.mm = mmap.mmap(fd, SIZE)
        os.close(fd)
        # magic, version, seq, state, frame_index, cmd_seq_write, cmd_seq_ack
        self.set_seq(0)
        struct.pack_into("<IIIIIII", self.mm, 0, MAGIC, 1, 0, 0, 0, 0, 0)
        self.mm.flush()
        self.seq = 0

    def set_seq(self, n):
        struct.pack_into("<I", self.mm, 8, n)

    def ready(self):
        # Header.flags is at byte 33 (uint8), set by app_bridge after attaching.
        return bool(struct.unpack_from("<B", self.mm, 33)[0] & READY)

    def present(self, buf):
        idx = self.seq & 1
        off = HEADER + idx * FRAME_BYTES
        self.mm[off:off + FRAME_BYTES] = buf
        # Frame CRC for the bridge's keep-last-frame validation (header pad
        # offset 36). zlib.crc32 is C-speed (~1ms for 1.2 MB). Written before
        # frame_index/seq so the bridge never sees crc > pixels. A zero CRC
        # means "legacy producer"; the bridge accepts those frames as-is.
        struct.pack_into("<I", self.mm, 36, zlib.crc32(self.mm[off:off + FRAME_BYTES]) & 0xFFFFFFFF)
        # Publish frame_index and seq last so the bridge sees a complete frame.
        # MAP_SHARED on tmpfs is immediately visible to the bridge; msync is
        # unnecessary and would block on every frame.
        struct.pack_into("<I", self.mm, 16, idx)
        struct.pack_into("<I", self.mm, 8, self.seq + 1)
        self.seq += 1

    def touch(self):
        w = struct.unpack_from("<I", self.mm, 20)[0]
        ack = struct.unpack_from("<I", self.mm, 24)[0]
        if w == ack:
            return None
        x, y = struct.unpack_from("<hh", self.mm, 28)
        t = struct.unpack_from("<B", self.mm, 32)[0]
        struct.pack_into("<I", self.mm, 24, w)
        return x, y, t

    def close(self):
        try:
            self.mm.close()
        except Exception:
            pass


def pid_alive(pid):
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def stop_bridge():
    """Stop the app bridge cleanly so game mode / banana-ui can take DRM master."""
    try:
        pid = int(open(PID_FILE).read().strip())
    except Exception:
        pid = 0
    if pid and pid_alive(pid):
        try:
            os.kill(pid, 15)
        except OSError:
            pass
        for _ in range(30):
            if not pid_alive(pid):
                break
            time.sleep(0.05)
        if pid_alive(pid):
            try:
                os.kill(pid, 9)
            except OSError:
                pass
    try:
        os.unlink(PID_FILE)
    except OSError:
        pass
    for p in (TOP_PATH, BOTTOM_PATH):
        try:
            os.unlink(p)
        except OSError:
            pass


def start_bridge(top, bottom, timeout=3.0):
    """Start (or reuse) the pure-app bridge and wait for its READY flag."""
    try:
        pid = int(open(PID_FILE).read().strip())
        if pid and pid_alive(pid) and top.ready() and bottom.ready():
            return True
    except Exception:
        pass
    if not os.path.isfile(BRIDGE):
        print("app_bridge: missing", BRIDGE, file=sys.stderr)
        return False
    try:
        os.makedirs(os.path.dirname(PID_FILE), exist_ok=True)
    except OSError:
        pass
    log = open(LOG_FILE, "ab")
    p = subprocess.Popen([BRIDGE], stdin=subprocess.DEVNULL, stdout=log, stderr=log,
                         close_fds=True, start_new_session=True)
    log.close()
    try:
        with open(PID_FILE, "w") as f:
            f.write(str(p.pid))
    except OSError:
        pass
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if p.poll() is not None:
            print("app_bridge: exited rc=%s" % p.returncode, file=sys.stderr)
            return False
        if top.ready() and bottom.ready():
            return True
        time.sleep(0.05)
    print("app_bridge: ready timeout", file=sys.stderr)
    return False


class AppDisplay:
    """In-memory RGBA8888 painter + SHM presentation + raw SDL_ttf/SDL_image."""

    def __init__(self):
        os.environ["SDL_VIDEODRIVER"] = "dummy"
        self.sdl = ctypes.CDLL("libSDL2-2.0.so.0")
        self.ttf = ctypes.CDLL("libSDL2_ttf-2.0.so.0")
        self.img = ctypes.CDLL("libSDL2_image-2.0.so.0")
        sdl, ttf, img = self.sdl, self.ttf, self.img
        sdl.SDL_SetHint.argtypes = [ctypes.c_char_p, ctypes.c_char_p]
        sdl.SDL_SetHint.restype = ctypes.c_int
        sdl.SDL_SetHint(b"SDL_VIDEODRIVER", b"dummy")
        sdl.SDL_Init(0x00000020 | 0x00002000 | 0x00000200)
        ttf.TTF_Init()
        img.IMG_Init(1)  # IMG_INIT_PNG
        ttf.TTF_OpenFont.restype = VP
        ttf.TTF_OpenFont.argtypes = [ctypes.c_char_p, ctypes.c_int]
        ttf.TTF_RenderUTF8_Blended.restype = VP
        ttf.TTF_RenderUTF8_Blended.argtypes = [VP, ctypes.c_char_p, Color]
        ttf.TTF_SizeUTF8.restype = ctypes.c_int
        ttf.TTF_SizeUTF8.argtypes = [VP, ctypes.c_char_p,
                                     ctypes.POINTER(ctypes.c_int), ctypes.POINTER(ctypes.c_int)]
        ttf.TTF_CloseFont.argtypes = [VP]
        img.IMG_Load.argtypes = [ctypes.c_char_p]
        img.IMG_Load.restype = VP
        sdl.SDL_FreeSurface.argtypes = [VP]
        sdl.SDL_JoystickOpen.restype = VP
        sdl.SDL_JoystickOpen.argtypes = [ctypes.c_int]
        sdl.SDL_JoystickGetButton.restype = ctypes.c_uint8
        sdl.SDL_JoystickGetButton.argtypes = [VP, ctypes.c_int]
        sdl.SDL_JoystickGetAxis.restype = ctypes.c_int16
        sdl.SDL_JoystickGetAxis.argtypes = [VP, ctypes.c_int]
        sdl.SDL_NumJoysticks.restype = ctypes.c_int
        sdl.SDL_NumJoysticks.argtypes = []
        sdl.SDL_PollEvent.argtypes = [VP]
        sdl.SDL_PollEvent.restype = ctypes.c_int
        sdl.SDL_Delay.argtypes = [ctypes.c_uint32]
        sdl.SDL_Quit.argtypes = []
        ttf.TTF_Quit.argtypes = []
        # The picker calls SDL_DestroyTexture on cached text; our textures are
        # Python bytes, so make it a safe no-op.
        sdl.SDL_DestroyTexture = lambda tex: None

        self.top = Canvas(TOP_PATH)
        self.bottom = Canvas(BOTTOM_PATH)
        self.fb_top = bytearray(FRAME_BYTES)
        self.fb_bottom = bytearray(FRAME_BYTES)
        self._buf_top = (ctypes.c_ubyte * FRAME_BYTES).from_buffer(self.fb_top)
        self._buf_bottom = (ctypes.c_ubyte * FRAME_BYTES).from_buffer(self.fb_bottom)
        self._surf_top = _SDL.SDL_CreateRGBSurfaceFrom(
            self._buf_top, W, H, 32, W * 4, RMASK, GMASK, BMASK, AMASK)
        self._surf_bottom = _SDL.SDL_CreateRGBSurfaceFrom(
            self._buf_bottom, W, H, 32, W * 4, RMASK, GMASK, BMASK, AMASK)
        self.dst_surf = self._surf_top
        self.target = self.fb_top
        self.ren = self
        sdl._ren = self
        self._text_cache = {}
        self._bg_cache = None
        self.bridge_ok = start_bridge(self.top, self.bottom)

    def fill(self, x, y, w, h, color):
        if w <= 0 or h <= 0:
            return
        r = Rect(int(x), int(y), int(w), int(h))
        _SDL.SDL_FillRect(self.dst_surf, ctypes.byref(r), _rgba_color(color))

    def border(self, x, y, w, h, color, thick=2):
        for i in range(int(thick)):
            self.fill(x + i, y + i, w - 2 * i, 1, color)
            self.fill(x + i, y + h - 1 - i, w - 2 * i, 1, color)
            self.fill(x + i, y + i, 1, h - 2 * i, color)
            self.fill(x + w - 1 - i, y + i, 1, h - 2 * i, color)

    def fill_bg(self, bg, band):
        """Draw the BananaOS dithered background from a cached full-frame template."""
        key = (tuple(bg), tuple(band))
        if self._bg_cache is None or self._bg_cache[0] != key:
            saved = (self.dst_surf, self.target)
            tmp = bytearray(FRAME_BYTES)
            tbuf = (ctypes.c_ubyte * FRAME_BYTES).from_buffer(tmp)
            surf = _SDL.SDL_CreateRGBSurfaceFrom(
                tbuf, W, H, 32, W * 4, RMASK, GMASK, BMASK, AMASK)
            self.dst_surf, self.target = surf, tmp
            self.fill(0, 0, W, H, bg)
            self.fill(0, 0, W, 8, band)
            self.fill(0, 0, W, 4, (11, 10, 13))
            self.fill(0, H - 4, W, 4, (11, 10, 13))
            self.fill(0, 0, 4, H, (11, 10, 13))
            self.fill(W - 4, 0, 4, H, (11, 10, 13))
            row = bytearray(bytes((bg[0], bg[1], bg[2], 255)) * W)
            dot = bytes((band[0], band[1], band[2], 255))
            for x in range(8, W - 8, 8):
                row[x * 4:x * 4 + 4] = dot
            pattern = bytes(row)
            for y in range(12, H - 8, 4):
                tmp[y * W * 4:(y + 1) * W * 4] = pattern
            self.sdl.SDL_FreeSurface(surf)
            self.dst_surf, self.target = saved
            self._bg_cache = (key, bytes(tmp))
        self.target[:] = self._bg_cache[1]

    def text_tex(self, font, text, color=(235, 235, 235)):
        key = (id(font), text, tuple(color))
        if key in self._text_cache:
            return self._text_cache[key]
        surf = self.ttf.TTF_RenderUTF8_Blended(
            font, text.encode("utf-8"),
            Color(color[0], color[1], color[2], 255))
        tex = surface_to_rgba(surf)
        if surf:
            self.sdl.SDL_FreeSurface(surf)
        self._text_cache[key] = tex
        return tex

    def blit_tex(self, tex, x, y, w=None, h=None, cover=False, dw=None, dh=None):
        data, tw, th = tex
        if not data or tw <= 0 or th <= 0:
            return
        if w is None:
            w, h = tw, th
        w, h = int(w), int(h)
        if w <= 0 or h <= 0:
            return
        sr = None
        if cover:
            scale = max(w / tw, h / th)
            sw = max(1, int(w / scale))
            sh = max(1, int(h / scale))
            sr = Rect((tw - sw) // 2, (th - sh) // 2, sw, sh)
        src, _keep = _wrap_rgba(data, tw, th)
        if not src:
            return
        _SDL.SDL_SetSurfaceBlendMode(src, 1)  # SDL_BLENDMODE_BLEND
        dr = Rect(int(x), int(y), w, h)
        if sr is not None or (w, h) != (tw, th):
            _SDL.SDL_UpperBlitScaled(src, ctypes.byref(sr) if sr else None,
                                     self.dst_surf, ctypes.byref(dr))
        else:
            _SDL.SDL_UpperBlit(src, None, self.dst_surf, ctypes.byref(dr))
        _SDL.SDL_FreeSurface(src)

    def load_image(self, path):
        if not path or not os.path.isfile(path):
            return (b"", 0, 0)
        surf = self.img.IMG_Load(path.encode("utf-8"))
        tex = surface_to_rgba(surf)
        if surf:
            self.sdl.SDL_FreeSurface(surf)
        return tex

    def texture_size(self, tex):
        return tex[1], tex[2]

    def draw_image(self, tex, x, y, w, h, cover=False):
        self.blit_tex(tex, x, y, w, h, cover=cover)

    def destroy_texture(self, tex):
        return None

    def scale_image(self, tex, w, h, cover=True, top_only=False):
        """Pre-scale a decoded image to exact target size once at startup.

        auto-cover.py writes 320x448 cards with the artwork in y<260 and a
        title band below; top_only crops the artwork area so wide panels do
        not show the divider line or cut off the art.
        """
        if not tex or not tex[0] or w <= 0 or h <= 0:
            return (b"", 0, 0)
        if top_only and tex[1] == 320 and tex[2] == 448:
            tex = (tex[0][:320 * 260 * 4], 320, 260)
        saved = (self.dst_surf, self.target)
        tmp = bytearray(w * h * 4)
        tbuf = (ctypes.c_ubyte * len(tmp)).from_buffer(tmp)
        surf = _SDL.SDL_CreateRGBSurfaceFrom(
            tbuf, w, h, 32, w * 4, RMASK, GMASK, BMASK, AMASK)
        self.dst_surf, self.target = surf, tmp
        self.blit_tex(tex, 0, 0, w, h, cover=cover)
        self.sdl.SDL_FreeSurface(surf)
        self.dst_surf, self.target = saved
        return (bytes(tmp), w, h)

    def blit_fast(self, tex, x, y):
        """Blit an opaque pre-scaled image with SDL's C path (no per-pixel Python)."""
        data, w, h = tex
        if not data or w <= 0 or h <= 0:
            return
        src, _keep = _wrap_rgba(data, w, h)
        if not src:
            return
        _SDL.SDL_SetSurfaceBlendMode(src, 0)  # SDL_BLENDMODE_NONE
        dr = Rect(int(x), int(y), w, h)
        _SDL.SDL_UpperBlit(src, None, self.dst_surf, ctypes.byref(dr))
        _SDL.SDL_FreeSurface(src)

    def present(self, draw_top, draw_bottom):
        self.dst_surf = self._surf_top
        self.target = self.fb_top
        draw_top()
        self.dst_surf = self._surf_bottom
        self.target = self.fb_bottom
        draw_bottom()
        self.top.present(self.fb_top)
        self.bottom.present(self.fb_bottom)

    def touch(self):
        return self.bottom.touch()

    def close(self, stop=True):
        self.top.close()
        self.bottom.close()
        self._text_cache.clear()
        self._bg_cache = None
        for attr in ("_surf_top", "_surf_bottom"):
            s = getattr(self, attr, 0)
            if s:
                self.sdl.SDL_FreeSurface(s)
                setattr(self, attr, 0)
        self.sdl.SDL_Quit()
        self.ttf.TTF_Quit()
        if stop:
            stop_bridge()


# --- Dual-screen settings / language forms (BananaOS profile) --------------
class DualForm:
    """Two-screen menu: list on top, selected detail + key bar on bottom."""

    def __init__(self, title, rows, hint_top, hint_bottom, on_confirm, on_back=None):
        import banana_ui
        self.disp = AppDisplay()
        self.sdl, self.ttf = self.disp.sdl, self.disp.ttf
        self.sdl.fill_rect = lambda _s, x, y, w, h, c: self.disp.fill(x, y, w, h, c)
        self.sdl.draw_border = lambda _s, x, y, w, h, c, t=2: self.disp.border(x, y, w, h, c, t)
        try:
            self.fb = banana_ui.FontBook(self.ttf)
            self.font = self.fb.open(18, medium=True)
            self.font_big = self.fb.open(24, medium=True)
            self.font_small = self.fb.open(13)
            self.pal = banana_ui.Palette()
        except Exception:
            self.fb = None
            self.pal = None
            self.font = self.ttf.TTF_OpenFont(FUSION, 18)
            self.font_big = self.font
            self.font_small = self.ttf.TTF_OpenFont(FUSION, 13)
        p = self.pal
        self.BG = p.bg if p else (23, 22, 28)
        self.PANEL = p.panel if p else (23, 22, 28)
        self.BAND = p.band if p else (58, 53, 64)
        self.EDGE = p.edge if p else (232, 226, 211)
        self.LINE = p.line if p else (138, 131, 116)
        self.INK = p.ink if p else (241, 237, 226)
        self.MUTED = p.muted if p else (163, 157, 142)
        self.ACCENT = p.accent if p else (240, 180, 41)
        self.ON_ACCENT = p.on_accent if p else (23, 22, 28)
        self.LIGHT_ACC = p.accent_light if p else (255, 230, 138)
        self.SHADOW = (0, 0, 0) if (p is None or p.base == "dark") else (58, 46, 20)
        self.KBD_BG = (241, 237, 226) if (p is None or p.base == "dark") else (58, 52, 44)
        self.KBD_INK = (23, 22, 28) if (p is None or p.base == "dark") else (242, 246, 250)
        self.NAME_PLATE = (38, 34, 25) if (p is None or p.base == "dark") else (232, 226, 211)
        self.NAME_INK = self.INK if (p is None or p.base == "dark") else (42, 38, 32)
        self.title = title
        self.rows = rows
        self.hint_top = hint_top
        self.hint_bottom = hint_bottom
        self.on_confirm = on_confirm
        self.on_back = on_back
        self.sel = 0
        self.keep = True

    def tex(self, text, font, color):
        return self.disp.text_tex(font, text, color)

    def draw_tex(self, t, x, y):
        self.disp.blit_tex(t, x, y)

    def plate(self, x, y, w, h, selected=False, edge=3, band=6, low=4, shadow=3):
        if self.pal:
            import banana_ui
            banana_ui.panel(self.sdl, x, y, w, h, self.pal, selected=selected,
                            edge=edge, band=band, low=low, shadow=shadow if selected else 0)
        else:
            if shadow and selected:
                self.disp.fill(x + shadow, y + shadow, w, h, self.SHADOW)
            self.disp.fill(x, y, w, h, self.ACCENT if selected else self.PANEL)
            self.disp.fill(x, y, w, band, self.LIGHT_ACC if selected else self.BAND)
            self.disp.fill(x, y + h - low, w, low, (11, 10, 13))
            self.disp.border(x, y, w, h, self.LIGHT_ACC if selected else self.EDGE, edge)

    def bg(self):
        self.disp.fill_bg(self.BG, self.BAND)

    def key_bar(self):
        d = self.disp
        d.fill(0, 422, W, 54, self.PANEL)
        d.fill(0, 422, W, 2, self.LINE)
        caps = [("A", self.hint_top, 24), ("B", self.hint_bottom, 220)]
        for letter, label, x in caps:
            d.fill(x + 2, 430, 28, 28, self.SHADOW)
            d.fill(x, 428, 28, 28, self.KBD_BG)
            d.border(x, 428, 28, 28, (11, 10, 13), 2)
            kt = self.tex(letter, self.font, self.KBD_INK)
            self.draw_tex(kt, x + (28 - kt[1]) // 2, 428 + (28 - kt[2]) // 2 - 1)
            lb = self.tex(label, self.font_small, self.INK)
            self.draw_tex(lb, x + 36, 435)
        return caps

    def draw_top(self):
        self.bg()
        self.plate(16, 14, 156, 32, edge=2, band=5, low=3, shadow=2)
        self.disp.fill(18, 16, 152, 26, self.NAME_PLATE)
        t = self.tex(self.title, self.font, self.NAME_INK)
        self.draw_tex(t, 26, 20)
        self.disp.fill(16, 54, W - 32, 2, self.LINE)
        y = 68
        step = min(64, 340 // max(1, len(self.rows)))
        for i, (label, value) in enumerate(self.rows):
            on = (i == self.sel)
            self.plate(20, y, 600, step - 8, selected=on, edge=3 if on else 1,
                       band=6 if on else 3, low=4 if on else 2, shadow=3 if on else 0)
            lt = self.tex(label, self.font, self.ON_ACCENT if on else self.INK)
            vt = self.tex(value, self.font, self.ON_ACCENT if on else self.ACCENT)
            self.draw_tex(lt, 34, y + (step - 8 - lt[2]) // 2)
            self.draw_tex(vt, 600 - vt[1], y + (step - 8 - vt[2]) // 2)
            y += step
        self.key_bar()

    def draw_bottom(self):
        self.bg()
        self.plate(16, 14, 156, 30, edge=2, band=5, low=3, shadow=2)
        self.disp.fill(18, 16, 152, 24, self.NAME_PLATE)
        t = self.tex(self.title, self.font, self.NAME_INK)
        self.draw_tex(t, 26, 19)
        self.disp.fill(16, 50, W - 32, 2, self.LINE)
        label, value = self.rows[self.sel]
        self.plate(20, 62, 600, 210, edge=3, band=8, low=5, shadow=4)
        lt = self.tex(label, self.font_big, self.INK)
        self.draw_tex(lt, 40, 92)
        vt = self.tex(value, self.font_big, self.ACCENT)
        self.draw_tex(vt, 40, 146)
        ht = self.tex(self.hint_bottom, self.font_small, self.MUTED)
        self.draw_tex(ht, 40, 216)
        self.key_bar()

    def run(self):
        sdl = self.sdl
        joy = sdl.SDL_JoystickOpen(0)
        prev = [0] * 18
        axis_latch = 0
        ev = ctypes.create_string_buffer(128)
        dirty = True
        while self.keep:
            while sdl.SDL_PollEvent(ev):
                et = ctypes.cast(ev, ctypes.POINTER(ctypes.c_uint32)).contents.value
                if et == 0x100:
                    self.keep = False
                elif et == 0x301:
                    sc = ctypes.cast(ev[16:20], ctypes.POINTER(ctypes.c_int32)).contents.value
                    if sc == 41:
                        self.keep = False
                    elif sc == 82:
                        self.sel = (self.sel - 1) % len(self.rows); dirty = True
                    elif sc == 81:
                        self.sel = (self.sel + 1) % len(self.rows); dirty = True
                    elif sc == 40:
                        self.on_confirm(self.sel); dirty = True
            if not self.keep:
                break
            t = self.disp.touch()
            if t and t[2] == 1:
                tx, ty, _ = t
                if 24 <= tx < 140 and 428 <= ty < 462:
                    self.on_confirm(self.sel); dirty = True
                elif 220 <= tx < 340 and 428 <= ty < 462:
                    self.keep = False
                elif 68 <= ty < 408:
                    for i in range(len(self.rows)):
                        y = 68 + i * min(64, 340 // max(1, len(self.rows)))
                        if y <= ty < y + 56:
                            self.sel = i; dirty = True; break
            if not self.keep:
                break
            if joy:
                cur = [sdl.SDL_JoystickGetButton(joy, b) for b in range(len(prev))]
                for b in range(len(prev)):
                    if cur[b] and not prev[b]:
                        if b == 13:
                            self.sel = (self.sel - 1) % len(self.rows); dirty = True
                        elif b == 14:
                            self.sel = (self.sel + 1) % len(self.rows); dirty = True
                        elif b == 1:
                            self.on_confirm(self.sel); dirty = True
                        elif b == 0:
                            self.keep = False
                    prev[b] = cur[b]
                v = sdl.SDL_JoystickGetAxis(joy, 1)
                if v < -12000 and axis_latch >= 0:
                    self.sel = (self.sel - 1) % len(self.rows); dirty = True; axis_latch = -1
                elif v > 12000 and axis_latch <= 0:
                    self.sel = (self.sel + 1) % len(self.rows); dirty = True; axis_latch = 1
                elif -6000 < v < 6000:
                    axis_latch = 0
            if not self.keep:
                break
            if dirty:
                self.disp.present(self.draw_top, self.draw_bottom)
                dirty = False
            sdl.SDL_Delay(20)
        if self.fb is not None:
            self.fb.close()
        else:
            if self.font: self.ttf.TTF_CloseFont(self.font)
            if self.font_small: self.ttf.TTF_CloseFont(self.font_small)
        self.disp.close(stop=True)
        if self.on_back:
            self.on_back()


def pick_language_dual():
    """First-run language picker on both panels; writes ui-lang.conf."""
    import importlib.util
    path = os.path.join(APP_DIR, "langpick.py")
    spec = importlib.util.spec_from_file_location("easyrpg_langpick", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    cur = mod.saved_lang() or "zh"
    vals = {"zh": cur}
    rows = [("中文", "zh"), ("English", "en")]

    def refresh():
        rows[0] = ("中文", "zh")
        rows[1] = ("English", "en")

    refresh()
    form = DualForm(
        mod.tr("语言", "LANGUAGE"),
        [(r[0], "● " + r[0] if r[1] == vals["zh"] else "  " + r[0]) for r in rows],
        mod.tr("选择", "SELECT"), mod.tr("按 A 确认语言", "Press A to select language"),
        lambda sel: vals.__setitem__("zh", rows[sel][1]),
    )
    # Keep displayed selection in sync with the current value.
    orig_draw = form.draw_top
    def draw_top():
        form.rows = [(r[0], "● " + r[0] if r[1] == vals["zh"] else "  " + r[0]) for r in rows]
        form.sel = 0 if vals["zh"] == "zh" else 1
        orig_draw()
    form.draw_top = draw_top
    form.run()
    mod.save_lang(vals["zh"])
    return vals["zh"]


def show_settings_dual():
    """BananaOS dual-screen version of easyrpg-menu.py; returns 0 on success."""
    import importlib.util
    path = os.path.join(APP_DIR, "easyrpg-menu.py")
    spec = importlib.util.spec_from_file_location("easyrpg_menu_mod", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    vals = mod.load_settings()
    items = mod.ITEMS
    rows = []

    def refresh():
        rows.clear()
        for key, zn, en, opts, _d in items:
            rows.append((mod.tr(zn, en), vals[key]))

    refresh()
    form = DualForm(
        "SETTINGS", rows,
        mod.tr("修改", "CHANGE"), mod.tr("按 A 切换当前项，B 保存返回", "A change value, B save and back"),
        lambda sel: (vals.__setitem__(items[sel][0],
                                     items[sel][3][(items[sel][3].index(vals[items[sel][0]]) + 1) % len(items[sel][3])]),
                     refresh()),
    )
    orig_draw = form.draw_top
    def draw_top():
        refresh()
        orig_draw()
    form.draw_top = draw_top
    orig_bottom = form.draw_bottom
    def draw_bottom():
        refresh()
        orig_bottom()
    form.draw_bottom = orig_bottom
    form.run()
    mod.save_settings(vals)
    mod.apply_settings(vals)
    return 0
