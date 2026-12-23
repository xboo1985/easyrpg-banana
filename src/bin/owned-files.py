#!/usr/bin/env python3
"""Ownership ledger for files EasyRPG installs outside its own app folder.

The core (retroarch/cores/easyrpg_libretro.so) and generated game covers
(roms/easyrpg/media/box/*.png) may already belong to the user or to another
installer (for example the CN wizard's 0.6.4 build). Only files that this
installer actually created are recorded, together with their SHA-256.

On removal we delete a recorded file ONLY when it still exists and its digest
still matches the record. Pre-existing files, files replaced by the user, and
old installations without a ledger are always left alone.

Usage:
  owned-files.py install <DATA> <APP_DIR>
  owned-files.py remove  <DATA>
"""
import hashlib
import json
import os
import shutil
import sys
from pathlib import Path

LEDGER = "banana/.easyrpg-owned.json"
CN_MARKER = "banana/.cn-easyrpg"
CORE_REL = "retroarch/cores/easyrpg_libretro.so"
GAMES = (".squashfs", ".sqsh", ".zip", ".lzh", ".ldb")
# Core binaries shipped by previous releases of this app. Used only to
# recognise an un-ledgered legacy install so a core bump can safely replace
# our own old binary without ever touching a user-supplied core.
LEGACY_CORE_SHA256 = frozenset({
    "79c56272a9a8cdce3ea33b02e3bf29d64959b0c71acd29356c1db037ab55275d",
})


def digest(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 18), b""):
            h.update(chunk)
    return h.hexdigest()


def read_ledger(data):
    """Return the owned-file dict, or None when there is no usable ledger."""
    p = data / LEDGER
    try:
        obj = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return None
    if not isinstance(obj, dict) or obj.get("version") != 1:
        return None
    files = obj.get("files")
    if not isinstance(files, dict):
        return None
    return {k: v for k, v in files.items() if isinstance(k, str) and isinstance(v, str)}


def write_ledger(data, files):
    p = data / LEDGER
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(p.name + ".tmpeasyrpg")
    payload = json.dumps({"version": 1, "files": files}, sort_keys=True, indent=1) + "\n"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(payload)
    os.replace(tmp, p)


def clear_cn_marker(data):
    """The Store takes over from the CN wizard; never leave it marked as managed."""
    try:
        (data / CN_MARKER).unlink()
    except OSError:
        pass


def install(data, app):
    owned = read_ledger(data) or {}
    added = False

    # 1) Core: create when absent; on upgrade replace only a core we own and
    #    that is still unmodified (digest matches the ledger). A pre-existing
    #    core with no ledger entry or replaced by the user is never touched.
    src = app / "runtime/easyrpg_libretro.so"
    dst = data / CORE_REL
    if src.is_file():
        src_digest = digest(src)
        if not dst.exists():
            try:
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dst)
                owned[CORE_REL] = src_digest
                added = True
            except OSError:
                pass
        elif CORE_REL in owned:
            try:
                if digest(dst) == owned[CORE_REL] and owned[CORE_REL] != src_digest:
                    shutil.copy2(src, dst)
                    owned[CORE_REL] = src_digest
                    added = True
            except OSError:
                pass
        else:
            # Legacy install without a ledger: adopt only our known old core.
            try:
                if digest(dst) in LEGACY_CORE_SHA256 and digest(dst) != src_digest:
                    shutil.copy2(src, dst)
                    owned[CORE_REL] = src_digest
                    added = True
            except OSError:
                pass

    # 2) Covers: same rule as install.sh (only for games actually present),
    #    never overwrite an existing cover, record each newly created one.
    manifest = app / "covers/manifest.txt"
    roms = data / "roms/easyrpg"
    if manifest.is_file() and roms.is_dir():
        try:
            names = [l.strip() for l in open(manifest, encoding="utf-8") if l.strip()]
        except OSError:
            names = []
        games = set()
        for n in os.listdir(roms):
            low = n.lower()
            for ext in GAMES:
                if low.endswith(ext):
                    games.add(n[:-len(ext)].lower())
                    break
        box = roms / "media/box"
        for fn in names:
            stem = fn[:-4] if fn.lower().endswith(".png") else fn
            if stem.lower() not in games:
                continue
            srcp = app / "covers" / fn
            if not srcp.is_file():
                continue
            dstp = box / fn
            if dstp.exists():
                continue
            try:
                box.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(srcp, dstp)
                owned.setdefault("roms/easyrpg/media/box/" + fn, digest(dstp))
                added = True
            except OSError:
                pass

    # Keep previous records on upgrade; append only newly created files.
    if added:
        write_ledger(data, owned)
    clear_cn_marker(data)


def remove(data):
    owned = read_ledger(data)
    if owned is not None:
        for rel, want in owned.items():
            if not isinstance(want, str) or ".." in Path(rel).parts:
                continue
            p = data / rel
            try:
                if p.is_file() and digest(p) == want:
                    p.unlink()
            except OSError:
                pass
        # Tidy the cover folders only when they are empty.
        for rel in ("roms/easyrpg/media/box", "roms/easyrpg/media"):
            try:
                (data / rel).rmdir()
            except OSError:
                pass
        try:
            (data / LEDGER).unlink()
        except OSError:
            pass
    # Without a ledger, nothing outside the app folder is touched.
    clear_cn_marker(data)


def main(argv):
    if len(argv) == 4 and argv[1] == "install":
        install(Path(argv[2]), Path(argv[3]))
    elif len(argv) == 3 and argv[1] == "remove":
        remove(Path(argv[2]))
    else:
        print(__doc__.strip(), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
