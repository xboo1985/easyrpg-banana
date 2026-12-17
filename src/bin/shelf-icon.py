#!/usr/bin/env python3
"""Install/uninstall the EasyRPG native-shelf system icon.

banana-ui renders a system's shelf icon from theme json "icons.<system id>".
If the active theme has no json (built-in dark/light) it falls back to the
generic sword.png, which is why EasyRPG kept showing a sword.  This tool:

  install:
    - active theme has a json  -> add icons.easyrpg to that json (no theme switch)
    - built-in dark/light       -> create a user theme that copies the built-in
                                  look (base dark/light) + icons.easyrpg, point
                                  settings.conf at it, and remember the old theme
  uninstall (reverse):
    - if we created a user theme -> restore the remembered theme and remove it
    - otherwise                  -> remove icons.easyrpg from the active json

Everything is idempotent and never touches files under /usr (read-only).
Usage: shelf-icon.py install|uninstall [settings.conf] [theme-dir]
"""
import json
import os
import re
import shutil
import sys

SYSTEM = "easyrpg"
THEME_STEM = "easyrpg-shelf"
SETTINGS = "/data/banana/settings.conf"
THEMEDIR = "/data/banana/themes"
ICON = "/data/store/apps/easyrpg/assets/icon.png"


def read_theme(path):
    """Parse a theme json, ignoring // comments; returns dict or None."""
    try:
        text = open(path, encoding="utf-8").read()
    except OSError:
        return None
    text = re.sub(r"(?m)^\s*//.*$", "", text)
    try:
        data = json.loads(text)
    except Exception:
        return None
    return data if isinstance(data, dict) else None


def write_theme(path, data):
    tmp = path + ".easyrpgtmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        fh.write(json.dumps(data, ensure_ascii=False, indent=2) + "\n")
    os.replace(tmp, path)


def get_theme_name(settings):
    try:
        for line in open(settings, encoding="utf-8", errors="ignore"):
            m = re.match(r"\s*theme\s*=\s*(\S+)", line)
            if m:
                return m.group(1)
    except OSError:
        pass
    return None


def set_theme_name(settings, value):
    lines = []
    changed = False
    try:
        with open(settings, encoding="utf-8", errors="ignore") as fh:
            for line in fh:
                if re.match(r"\s*theme\s*=", line) and not changed:
                    lines.append("theme = %s\n" % value)
                    changed = True
                else:
                    lines.append(line)
    except OSError:
        return False
    if not changed:
        lines.append("theme = %s\n" % value)
    tmp = settings + ".easyrpgtmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        fh.writelines(lines)
    os.replace(tmp, settings)
    return True


def theme_json_path(themedir, name):
    """Resolve a settings theme value to a json path (None for built-ins)."""
    if not name:
        return None
    if name.startswith("user:"):
        return os.path.join(themedir, name[5:] + ".json")
    if name.startswith("file:"):
        return name[5:]
    return None  # built-in dark/light


def install(settings, themedir):
    if not os.path.isfile(ICON):
        print("shelf-icon: icon missing, skip")
        return
    name = get_theme_name(settings)
    path = theme_json_path(themedir, name)
    data = read_theme(path) if path else None
    if data is not None:
        # Custom theme with a json: just map the icon there, no theme switch.
        icons = data.get("icons") or {}
        if icons.get(SYSTEM) != ICON:
            icons[SYSTEM] = ICON
            data["icons"] = icons
            write_theme(path, data)
            print("shelf-icon: mapped %s in %s" % (SYSTEM, os.path.basename(path)))
        else:
            print("shelf-icon: already mapped")
        return
    # Built-in theme (dark/light) has no json: create a user theme.
    base = "light" if (name or "").endswith("light") else "dark"
    shelf_path = os.path.join(themedir, THEME_STEM + ".json")
    data = read_theme(shelf_path) or {"name": "EasyRPG Shelf", "base": base}
    data["base"] = base
    icons = data.get("icons") or {}
    icons[SYSTEM] = ICON
    data["icons"] = icons
    os.makedirs(themedir, exist_ok=True)
    write_theme(shelf_path, data)
    # Remember the original theme once, before we switch.
    mark = settings + ".easyrpg-theme-before"
    if not os.path.isfile(mark):
        with open(mark, "w", encoding="utf-8") as fh:
            fh.write((name or "dark") + "\n")
    want = "user:" + THEME_STEM
    if name != want:
        set_theme_name(settings, want)
        print("shelf-icon: switched theme %s -> %s (original saved)" % (name, want))
    else:
        print("shelf-icon: shelf theme already active")


def uninstall(settings, themedir):
    mark = settings + ".easyrpg-theme-before"
    name = get_theme_name(settings)
    if name == "user:" + THEME_STEM:
        # Restore the theme we replaced.
        original = "dark"
        if os.path.isfile(mark):
            original = open(mark, encoding="utf-8").read().strip() or "dark"
        set_theme_name(settings, original)
        try:
            os.remove(mark)
        except OSError:
            pass
        # Also drop the shelf theme's icon mapping so no stale theme remains.
        shelf_path = os.path.join(themedir, THEME_STEM + ".json")
        data = read_theme(shelf_path)
        if data and SYSTEM in (data.get("icons") or {}):
            del data["icons"][SYSTEM]
            write_theme(shelf_path, data)
        print("shelf-icon: restored theme %s" % original)
    else:
        # Active theme is not ours: remove the mapping from it if present.
        path = theme_json_path(themedir, name)
        data = read_theme(path) if path else None
        if data and SYSTEM in (data.get("icons") or {}):
            del data["icons"][SYSTEM]
            write_theme(path, data)
            print("shelf-icon: removed %s mapping" % SYSTEM)
        else:
            print("shelf-icon: nothing to remove")


def main():
    if len(sys.argv) < 2 or sys.argv[1] not in ("install", "uninstall"):
        print(__doc__)
        sys.exit(2)
    settings = sys.argv[2] if len(sys.argv) > 2 else SETTINGS
    themedir = sys.argv[3] if len(sys.argv) > 3 else THEMEDIR
    (install if sys.argv[1] == "install" else uninstall)(settings, themedir)


if __name__ == "__main__":
    main()
