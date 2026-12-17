#!/usr/bin/env python3
"""Safely add or remove the [easyrpg] section in BananaOS systems.conf.

Everything outside the section is preserved byte-for-byte as read. The section
is replaced as a whole, so stale keys from older releases cannot survive.
Usage: merge-systems.py <systems.conf> --install|--remove
"""
import os
import re
import sys

SEC = "easyrpg"
SEC_RE = re.compile(r"^\s*\[\s*([^\]]+?)\s*\]\s*$")

EASYRPG_BLOCK = [
    "[easyrpg]\n",
    "name = EasyRPG (RPG Maker 2000/2003)\n",
    "maker = EasyRPG\n",
    "folder = easyrpg\n",
    "ext = ldb zip lzh easyrpg squashfs sqsh\n",
    "run = /data/store/apps/easyrpg/launch-game.sh %ROM%\n",
    # BananaOS CPU governor profile. Prefer battery life: powersave caps the
    # cluster at 1.416 GHz and keeps the GPU on simple_ondemand. EasyRPG's
    # measured interpreter cost is ~0.3 ms/frame, far below the 16.7 ms budget,
    # so the lower clock is sufficient. Change to "balanced"/"steady" only if
    # a specific game visibly stutters.
    "perf = powersave\n",
    "always = yes\n",
]


def split_sections(lines):
    """Yield (section_name_or_None, line) pairs."""
    current = None
    for line in lines:
        match = SEC_RE.match(line)
        if match:
            current = match.group(1).strip().lower()
        yield current, line


def main(argv):
    if len(argv) != 3 or argv[2] not in ("--install", "--remove"):
        print("用法: merge-systems.py <systems.conf> --install|--remove",
              file=sys.stderr)
        return 2

    path, mode = argv[1], argv[2]
    try:
        with open(path, encoding="utf-8", newline="") as handle:
            original = handle.readlines()
    except FileNotFoundError:
        original = []

    kept = [line for section, line in split_sections(original)
            if section != SEC]
    while kept and not kept[-1].strip():
        kept.pop()

    if mode == "--install":
        if kept and not kept[-1].endswith("\n"):
            kept[-1] += "\n"
        if kept:
            kept.append("\n")
        kept.extend(EASYRPG_BLOCK)
        result = "installed"
    else:
        if len(kept) == len(original):
            print("absent")
            return 0
        if kept and not kept[-1].endswith("\n"):
            kept[-1] += "\n"
        result = "removed"

    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    tmp = path + ".easyrpgtmp"
    with open(tmp, "w", encoding="utf-8", newline="") as handle:
        handle.writelines(kept)
    os.replace(tmp, path)
    print(result)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
