#!/usr/bin/env python3
"""Offline game info database loader + text wrapping for the dual-screen picker."""
import ctypes
import json
import os

APP_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(APP_DIR, "assets", "gameinfo.json")
ICON_DIR = os.path.join(APP_DIR, "assets", "gameicons")


def load():
    try:
        with open(DB_PATH, encoding="utf-8") as f:
            return json.load(f).get("games", {})
    except Exception:
        return {}


def icon_path(entry):
    if not entry or not entry.get("icon"):
        return ""
    return os.path.join(ICON_DIR, entry["icon"])


def wrap_lines(disp, font, text, max_width, max_lines=10, line_height=22):
    """Wrap Chinese/ASCII text to fit max_width, returning (lines, omitted)."""
    ttf = disp.ttf
    w_out = ctypes.c_int(0)
    h_out = ctypes.c_int(0)

    def width(s):
        if not s:
            return 0
        if ttf.TTF_SizeUTF8(font, s.encode("utf-8"), ctypes.byref(w_out), ctypes.byref(h_out)) != 0:
            return len(s) * 12
        return w_out.value

    lines = []
    truncated = False
    for para in (text or "").replace("\r", "").split("\n"):
        para = para.strip()
        if not para:
            continue
        pos = 0
        while pos < len(para):
            if len(lines) >= max_lines:
                truncated = True
                break
            rest = para[pos:]
            if width(rest) <= max_width:
                lines.append(rest)
                pos = len(para)
                break
            # Binary search the longest fitting prefix (~7 SizeUTF8 calls
            # instead of one per character).
            lo, hi = 1, len(rest)
            while lo < hi:
                mid = (lo + hi + 1) // 2
                if width(rest[:mid]) <= max_width:
                    lo = mid
                else:
                    hi = mid - 1
            lines.append(rest[:lo])
            pos += lo
        if truncated:
            break
    if truncated and lines:
        last = lines[-1]
        while last and width(last + "…") > max_width:
            last = last[:-1]
        lines[-1] = last.rstrip() + "…"
    return lines
