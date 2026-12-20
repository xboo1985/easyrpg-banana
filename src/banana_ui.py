#!/usr/bin/env python3
"""BananaOS UI tokens for the EasyRPG app (graphical profile 1.0 alignment).

This module is deliberately dependency-free (stdlib only) so it can be
imported by the picker, the settings menu and the language picker alike.

It provides:
  * FontBook  -- Pixelify Sans (Latin/digits) + Fusion Pixel (CJK) loading,
                with graceful fallbacks for older SDL_ttf builds and for
                devices where the Pixelify files are absent.
  * Palette   -- colours read from /data/banana/settings.conf (theme + accent,
                five shades), falling back to the app's existing purple look.
  * panel()   -- the profile's "physical" box: 3px edge, top band, dark low
                edge and a hard drop shadow (no blur, no gradient).

Design constraints (see docs/BUILD.md and the Graphical Profile):
  * Never hard-code the yellow selection colour -- read the accent setting.
  * Everything degrades to the previous behaviour if the device lacks the
    new fonts or the SDL_ttf fallback API, so this cannot break a shipped app.
"""
import os
import re

# --- Font paths -----------------------------------------------------------
# Fusion Pixel is already shipped by BananaOS and is what the app used before.
FUSION_PATH = "/usr/share/banana/rnds/fonts/fusion-pixel-12px-proportional-zh_hans.ttf"
# Pixelify Sans is the profile's face for Latin / digits / UI chrome. We ship
# it inside the app (assets/fonts/) so we never depend on the image providing
# it; system paths are only a fallback for older installs.
_APP_DIR = os.path.dirname(os.path.abspath(__file__))
_BUNDLED = os.path.join(_APP_DIR, "assets", "fonts")
PIXELIFY_REG = os.path.join(_BUNDLED, "PixelifySans-Regular.ttf")
PIXELIFY_MED = os.path.join(_BUNDLED, "PixelifySans-Medium.ttf")
PIXELIFY_SYS_REG = "/usr/share/banana/rnds/fonts/PixelifySans-Regular.ttf"
PIXELIFY_SYS_MED = "/usr/share/banana/rnds/fonts/PixelifySans-Medium.ttf"

SETTINGS_CONF = "/data/banana/settings.conf"
THEME_DIR = "/data/banana/themes"

# --- Accent table (profile page 10 / colours/bananaos-tokens.json) --------
# Each accent has five shades: base (fill), light (rim/lit text), dark
# (shadow under), band (top strip), low (bottom edge).  Values are the
# device code's values (which win over the PDF text where they differ).
ACCENTS = {
    "yellow": {"base": (240, 180, 41), "light": (255, 230, 138), "dark": (138, 90, 0), "band": (255, 207, 92), "low": (201, 143, 18)},
    "orange": {"base": (240, 131, 44), "light": (255, 208, 166), "dark": (122, 54, 10), "band": (245, 164, 98), "low": (201, 102, 22)},
    "blue":   {"base": (74, 159, 224), "light": (183, 225, 255), "dark": (15, 63, 102), "band": (124, 192, 242), "low": (47, 127, 192)},
    "red":    {"base": (232, 87, 77), "light": (255, 184, 176), "dark": (122, 26, 20), "band": (245, 138, 128), "low": (194, 59, 50)},
    "green":  {"base": (86, 191, 107), "light": (191, 240, 200), "dark": (29, 90, 43), "band": (134, 216, 150), "low": (61, 154, 82)},
    "purple": {"base": (160, 122, 230), "light": (221, 208, 255), "dark": (67, 38, 110), "band": (191, 164, 242), "low": (127, 88, 196)},
    "pink":   {"base": (236, 111, 168), "light": (255, 198, 224), "dark": (122, 31, 74), "band": (245, 156, 196), "low": (201, 80, 138)},
}

# --- UI tokens (profile page 9) ------------------------------------------
# dark / light interface colours.  Themes may override by name at runtime;
# we read the base (dark/light) from settings.conf and otherwise use these.
_TOKENS = {
    "dark": {
        "screenBg": (23, 22, 28), "screenBand": (46, 43, 51), "screenFrame": (11, 10, 13),
        "ink": (241, 237, 226), "muted": (163, 157, 142), "line": (138, 131, 116),
        "edge": (232, 226, 211), "navy": (255, 246, 220),
        "panelBand": (58, 53, 64), "panelBody": (23, 22, 28), "panelLow": (11, 10, 13),
        "bubbleBand": (56, 51, 59), "bubbleBody": (25, 24, 32), "bubbleLow": (15, 14, 19),
        "kbdBg": (241, 237, 226), "kbdInk": (23, 22, 28),
    },
    "light": {
        "screenBg": (243, 239, 230), "screenBand": (253, 252, 249), "screenFrame": (212, 204, 189),
        "ink": (42, 38, 32), "muted": (122, 114, 98), "line": (166, 157, 140),
        "edge": (58, 52, 44), "navy": (255, 250, 240),
        "panelBand": (255, 255, 255), "panelBody": (246, 242, 234), "panelLow": (216, 208, 192),
        "bubbleBand": (255, 255, 255), "bubbleBody": (250, 247, 240), "bubbleLow": (221, 213, 198),
        "kbdBg": (58, 52, 44), "kbdInk": (242, 246, 250),
    },
}

# The app's original (pre-alignment) colours, used as the final fallback so
# behaviour on an unknown device is byte-for-byte the previous look.
LEGACY = {
    "screenBg": (35, 39, 45), "panelBody": (46, 52, 61), "card": (53, 59, 67),
    "cardSel": (64, 58, 86), "edge": (74, 81, 91), "ink": (238, 241, 244),
    "muted": (170, 179, 189), "accent": (160, 122, 212),
}


def _read_kv(path):
    """Parse a BananaOS `key = value` settings file (with # comments)."""
    out = {}
    try:
        with open(path, encoding="utf-8", errors="ignore") as fh:
            for line in fh:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                out[k.strip()] = v.strip()
    except OSError:
        pass
    return out


def read_settings(path=SETTINGS_CONF):
    """Return (theme_base, accent_name, accent_text) from settings.conf.

    theme can be `dark`, `light`, `user:<name>` or `file:<path>`; for the two
    built-ins there is no json, so we use them directly.  For user/file we
    peek at the theme json's `base` field (leniently, ignoring // comments).
    """
    kv = _read_kv(path)
    theme = kv.get("theme", "dark") or "dark"
    accent = (kv.get("accent", "") or "").lower()
    accent_text = (kv.get("accent_text", "auto") or "auto").lower()

    base = "dark"
    if theme == "light":
        base = "light"
    elif theme.startswith("user:"):
        p = os.path.join(THEME_DIR, theme[5:] + ".json")
        raw = _read_theme_base(p)
        if raw:
            base = raw
    elif theme.startswith("file:"):
        raw = _read_theme_base(theme[5:])
        if raw:
            base = raw
    if base not in ("dark", "light"):
        base = "dark"
    if accent not in ACCENTS:
        accent = ""  # unknown -> caller keeps app default
    return base, accent, accent_text


def _read_theme_base(path):
    try:
        with open(path, encoding="utf-8", errors="ignore") as fh:
            text = fh.read()
    except OSError:
        return None
    text = re.sub(r"(?m)^\s*//.*$", "", text)
    m = re.search(r'"base"\s*:\s*"(dark|light)"', text)
    return m.group(1) if m else None


def luminance(rgb):
    def ch(c):
        c = c / 255.0
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (ch(x) for x in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast_ratio(a, b):
    la, lb = luminance(a), luminance(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


def ink_on(rgb, accent_text="auto"):
    """Charcoal or white, whichever has more WCAG contrast (profile page 10).

    Comparison is by contrast *ratio*, not absolute luminance distance: all
    seven accent bases end up with charcoal (yellow 9.65:1 ... red 5.05:1),
    and only darker system/app colours get white.  A tie goes to charcoal.
    """
    charcoal = (23, 22, 28)
    white = (241, 237, 226)
    if accent_text == "dark":
        return charcoal
    if accent_text == "light":
        return white
    return charcoal if contrast_ratio(rgb, charcoal) >= contrast_ratio(rgb, white) else white


class Palette:
    """Resolved colours for the current theme/accent, with legacy fallback."""

    def __init__(self, settings_path=SETTINGS_CONF):
        base, accent_name, accent_text = read_settings(settings_path)
        self.base = base
        self.accent_name = accent_name
        self.accent_text = accent_text
        t = _TOKENS[base]
        self.bg = t["screenBg"]
        self.panel = t["panelBody"]
        self.band = t["panelBand"]
        self.low = t["panelLow"]
        self.edge = t["edge"]
        self.line = t["line"]
        self.ink = t["ink"]
        self.muted = t["muted"]
        if accent_name:
            a = ACCENTS[accent_name]
            self.accent = a["base"]
            self.accent_light = a["light"]
            self.accent_dark = a["dark"]
            self.accent_band = a["band"]
            self.accent_low = a["low"]
            self.on_accent = ink_on(a["base"], accent_text)
        else:
            # Unknown/no accent -> keep the app's original purple exactly.
            self.accent = LEGACY["accent"]
            self.accent_light = (198, 170, 236)
            self.accent_dark = (92, 66, 140)
            self.accent_band = (186, 156, 228)
            self.accent_low = (120, 88, 172)
            self.on_accent = (255, 255, 255)
        # Legacy aliases used by the app's drawing code.
        self.card = LEGACY["card"]
        self.card_sel = mix(self.panel, self.accent, 0.30)
        self.screen_bg = self.bg

    def as_legacy(self):
        """Return the tuple of colours used by run_ui(), for easy assignment."""
        return {
            "BG": self.bg, "PANEL": self.panel, "CARD": self.card,
            "CARD_SEL": self.card_sel, "EDGE": self.edge,
            "ACCENT": self.accent, "INK": self.ink, "MUTED": self.muted,
        }


def mix(a, b, t):
    """Linear blend of two RGB tuples; t in [0,1]."""
    return tuple(int(round(a[i] * (1 - t) + b[i] * t)) for i in range(3))


class FontBook:
    """Open Pixelify (Latin) + Fusion (CJK) with layered fallbacks.

    Usage from an app that already has `ttf` bound:
        fb = FontBook(ttf)
        font  = fb.open(28)      # primary face for a given pixel size
        font_small = fb.open(20)
        fb.close()
    The returned font renders Latin in Pixelify and CJK in Fusion whenever
    the device's SDL_ttf supports fallback fonts; otherwise `pick()` can be
    used to choose a face per string.
    """

    def __init__(self, ttf):
        self.ttf = ttf
        self._opened = []
        self.has_fallback = hasattr(ttf, "TTF_AddFallbackFont")
        # Bundled fonts first, then system paths.
        self._pixel_reg = next((p for p in (PIXELIFY_REG, PIXELIFY_SYS_REG) if os.path.isfile(p)), None)
        self._pixel_med = next((p for p in (PIXELIFY_MED, PIXELIFY_SYS_MED) if os.path.isfile(p)), None)
        self.pixelify_ok = bool(self._pixel_reg or self._pixel_med)

    def _open_one(self, path, size):
        if not os.path.isfile(path):
            return None
        try:
            f = self.ttf.TTF_OpenFont(path.encode("utf-8"), size)
        except Exception:
            return None
        if f:
            self._opened.append(f)
        return f

    def open(self, size, medium=False):
        """Return a font handle. Prefers Pixelify with Fusion as fallback."""
        fusion = self._open_one(FUSION_PATH, size)
        pixel = self._open_one(self._pixel_med or self._pixel_reg, size) if medium else None
        if not pixel:
            pixel = self._open_one(self._pixel_reg or self._pixel_med, size)

        if pixel and fusion and self.has_fallback:
            try:
                self.ttf.TTF_AddFallbackFont(pixel, fusion)
                return pixel
            except Exception:
                pass
        # No fallback API or no Pixelify: Fusion alone renders both scripts.
        return fusion or pixel

    def pick(self, text, size, medium=False):
        """Fallback helper: choose a single face for a whole string.

        Only used when TTF_AddFallbackFont is unavailable.  Pure-ASCII text
        goes to Pixelify (profile U3), anything with non-ASCII to Fusion.
        """
        if not self.pixelify_ok:
            return self.open(size, medium)
        ascii_only = all(ord(c) < 128 for c in text)
        if not ascii_only:
            return self.open(size, medium=False)  # CJK -> Fusion
        f = self._open_one(self._pixel_med or self._pixel_reg, size) if medium else None
        if not f:
            f = self._open_one(self._pixel_reg or self._pixel_med, size)
        return f or self.open(size, medium)

    def close(self):
        for f in self._opened:
            try:
                self.ttf.TTF_CloseFont(f)
            except Exception:
                pass
        self._opened = []


# --- Shape / depth helpers ------------------------------------------------
def panel(sdl, x, y, w, h, pal, selected=False, edge=3, band=8, low=6, shadow=4):
    """Draw a profile-style physical panel into the current renderer.

    Layers back-to-front: hard shadow -> low edge -> body -> top band ->
    3px edge border.  All colours come from `pal`; the selected variant uses
    the accent five-shade recipe.  `sdl` must have `_ren` set and fill_rect /
    draw_border helpers attached (as in easyrpg-picker.py).
    """
    fill = pal.accent if selected else pal.panel
    top = pal.accent_band if selected else pal.band
    bottom = pal.accent_low if selected else pal.low
    border = pal.accent_light if selected else pal.edge
    shadow_col = (0, 0, 0) if pal.base == "dark" else (58, 46, 20)

    fill_rect = sdl.fill_rect
    draw_border = sdl.draw_border
    # Hard drop shadow (down-right, no blur).
    fill_rect(sdl, x + shadow, y + shadow, w, h, shadow_col)
    # Dark low edge, inset from the bottom.
    fill_rect(sdl, x, y + h - low, w, low, bottom)
    # Body + top band.
    fill_rect(sdl, x, y, w, h, fill)
    fill_rect(sdl, x, y, w, band, top)
    # Border.
    draw_border(sdl, x, y, w, h, border, edge)
