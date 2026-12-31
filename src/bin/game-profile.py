#!/usr/bin/env python3
"""Per-game profile + idle cover card for the dual-screen app (P1).

Called once by launch-game.sh before the bridge starts:

    eval "$(python3 bin/game-profile.py "$GAME" "$D")"

Side effects:
  * prints "BANANA_DS_INFO=0" when the per-game profile disables the bottom
    info strip (consumed by the EasyRPG core via the environment);
  * generates /dev/shm/easyrpg-idle.rgba (640x480 RGBA shell with the game's
    cover composited into the card area) for the loading-phase idle screen,
    or removes the file when disabled / no cover is available.

Profile file: assets/gameprofiles.json
    {
      "version": 1,
      "default": {"info_bar": true, "idle_logo": true},
      "games": { "<game folder name>": {"info_bar": false} }
    }
Game lookup is by folder/stem name, case-insensitive; missing keys fall back
to "default". Any failure exits 0 and prints nothing - launching the game
must never fail because of this helper.
"""

import ctypes
import hashlib
import os
import sys

IDLE_PATH = "/dev/shm/easyrpg-idle.rgba"
SKIN_W, SKIN_H = 640, 480
CARD_INNER_X, CARD_INNER_Y = 60, 42
CARD_INNER_W, CARD_INNER_H = 520, 391
RGBA_FMT = 0x16462004  # SDL_PIXELFORMAT_RGBA8888

VP = ctypes.c_void_p
_sdl = _img = None


class Surface(ctypes.Structure):
    _fields_ = [("flags", ctypes.c_uint32), ("format", VP),
                ("w", ctypes.c_int), ("h", ctypes.c_int),
                ("pitch", ctypes.c_int), ("pixels", VP)]


def game_name(path):
    return os.path.splitext(os.path.basename(path.rstrip("/")))[0]


def cache_key(path):
    return hashlib.md5(path.encode("utf-8")).hexdigest()[:12]


def path_variants(path):
    out = {path, path.lower()}
    out.add(path.replace("/data/roms/EASYRPG", "/data/roms/easyrpg"))
    out.add(path.replace("/run/sd2/Roms/EASYRPG", "/run/sd2/roms/easyrpg"))
    return out


def load_profile(app, name):
    import json
    prof = {"info_bar": True, "idle_logo": True}
    try:
        with open(os.path.join(app, "assets", "gameprofiles.json"),
                  encoding="utf-8") as fh:
            data = json.load(fh)
        base = data.get("default") or {}
        if isinstance(base, dict):
            prof.update({k: bool(v) for k, v in base.items()
                         if k in ("info_bar", "idle_logo")})
        games = data.get("games") or {}
        low = name.lower()
        for key, val in games.items():
            if isinstance(val, dict) and str(key).lower() == low:
                prof.update({k: bool(v) for k, v in val.items()
                             if k in ("info_bar", "idle_logo")})
                break
    except Exception:
        pass
    return prof


def init_sdl():
    global _sdl, _img
    try:
        _sdl = ctypes.CDLL("libSDL2-2.0.so.0")
        _img = ctypes.CDLL("libSDL2_image-2.0.so.0")
    except OSError:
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
    return True


def load_surface(data):
    if not data:
        return None
    buf = ctypes.create_string_buffer(bytes(data), len(data))
    rw = _sdl.SDL_RWFromConstMem(ctypes.cast(buf, VP), len(data))
    if not rw:
        return None
    raw = _img.IMG_Load_RW(rw, 1)
    if not raw:
        return None
    conv = _sdl.SDL_ConvertSurfaceFormat(raw, RGBA_FMT, 0)
    if conv:
        _sdl.SDL_FreeSurface(raw)
        return conv
    return raw


def surface_rgba(surf):
    if not surf:
        return None
    conv = _sdl.SDL_ConvertSurfaceFormat(surf, RGBA_FMT, 0)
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


def scale_rgba(rgba, w, h, tw, th):
    """Nearest-neighbour scale of an RGBA bytearray (pure Python, small sizes)."""
    if (w, h) == (tw, th):
        return rgba, w, h
    out = bytearray(tw * th * 4)
    for y in range(th):
        sy = min(h - 1, y * h // th)
        row = sy * w * 4
        drow = y * tw * 4
        for x in range(tw):
            s = row + min(w - 1, x * w // tw) * 4
            d = drow + x * 4
            out[d:d + 4] = rgba[s:s + 4]
    return out, tw, th


def find_cover(game, app):
    # Device-scraped shelf boxart wins: the handheld already carries covers
    # (<roms>/media/box/<stem>.png), so EasyRPG must not scrape on its own
    # when one exists. Bundled/generated art is only a fallback.
    stem = game_name(game)
    p = os.path.join(os.path.dirname(game), "media", "box", stem + ".png")
    if os.path.isfile(p):
        return p
    gen = os.path.join(app, "assets", "generated")
    blur = os.path.join(app, "assets", "gameicons_blur")
    for var in path_variants(game):
        key = cache_key(var)
        p = os.path.join(gen, key + ".png")
        if os.path.isfile(p):
            return p
        p = os.path.join(blur, key + ".png")
        if os.path.isfile(p):
            return p
    return None


def build_idle(game, app):
    import struct
    skin_path = os.path.join(app, "assets", "ds-skin", "shell_game.rgba")
    if not os.path.isfile(skin_path):
        return False
    cover_file = find_cover(game, app)
    if not cover_file:
        return False
    with open(skin_path, "rb") as fh:
        skin = bytearray(fh.read())
    if len(skin) != SKIN_W * SKIN_H * 4:
        return False
    if not init_sdl():
        return False
    with open(cover_file, "rb") as fh:
        cover = load_surface(fh.read())
    if not cover:
        return False
    cv_w, cv_h, cv_rgba = surface_rgba(cover)
    _sdl.SDL_FreeSurface(cover)
    if not cv_rgba:
        return False
    # Fit the cover inside the card with a small margin, keep aspect.
    mx, my = 24, 20
    avail_w, avail_h = CARD_INNER_W - mx * 2, CARD_INNER_H - my * 2
    scale = min(avail_w / max(1, cv_w), avail_h / max(1, cv_h), 1.0)
    tw, th = max(1, int(cv_w * scale)), max(1, int(cv_h * scale))
    if (tw, th) != (cv_w, cv_h):
        cv_rgba, cv_w, cv_h = scale_rgba(cv_rgba, cv_w, cv_h, tw, th)
    # Card fill colour: sample the shell's own top bar (dark theme aware).
    s = 20 * SKIN_W * 4 + 320 * 4
    br, bg_, bb = skin[s], skin[s + 1], skin[s + 2]
    ox = CARD_INNER_X + (CARD_INNER_W - cv_w) // 2
    oy = CARD_INNER_Y + (CARD_INNER_H - cv_h) // 2
    for y in range(CARD_INNER_Y, CARD_INNER_Y + CARD_INNER_H):
        base = y * SKIN_W * 4
        skin[base + 0:base + CARD_INNER_W * 4:4] = [br] * CARD_INNER_W
        skin[base + 1:base + CARD_INNER_W * 4:4] = [bg_] * CARD_INNER_W
        skin[base + 2:base + CARD_INNER_W * 4:4] = [bb] * CARD_INNER_W
        skin[base + 3:base + CARD_INNER_W * 4:4] = [255] * CARD_INNER_W
    for y in range(cv_h):
        d = ((oy + y) * SKIN_W + ox) * 4
        s2 = y * cv_w * 4
        skin[d:d + cv_w * 4] = cv_rgba[s2:s2 + cv_w * 4]
    tmp = IDLE_PATH + ".tmp"
    with open(tmp, "wb") as fh:
        fh.write(bytes(skin))
    os.replace(tmp, IDLE_PATH)
    return True


def main():
    argv = [a for a in sys.argv[1:] if a != "--exports-only"]
    if len(argv) < 2:
        return 0
    game, app = argv[0], argv[1]
    name = game_name(game)
    prof = load_profile(app, name)
    if prof["idle_logo"]:
        try:
            if not build_idle(game, app):
                if os.path.exists(IDLE_PATH):
                    os.unlink(IDLE_PATH)
        except Exception:
            try:
                if os.path.exists(IDLE_PATH):
                    os.unlink(IDLE_PATH)
            except OSError:
                pass
    else:
        try:
            if os.path.exists(IDLE_PATH):
                os.unlink(IDLE_PATH)
        except OSError:
            pass
    if not prof["info_bar"]:
        print("export BANANA_DS_INFO=0")
    return 0


if __name__ == "__main__":
    sys.exit(main())
