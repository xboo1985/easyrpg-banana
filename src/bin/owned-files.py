#!/usr/bin/env python3
"""Ownership ledger for files EasyRPG installs outside its own app folder.

The core (retroarch/cores/easyrpg_libretro.so), its aarch64 runtime libraries
(retroarch/lib/*.so*), and generated game covers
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
LIB_DIR_REL = "retroarch/lib"
GAMES = (".squashfs", ".sqsh", ".zip", ".lzh", ".ldb")
# Core binaries shipped by previous releases of this app. Used only to
# recognise an un-ledgered legacy install so a core bump can safely replace
# our own old binary without ever touching a user-supplied core.
LEGACY_CORE_SHA256 = frozenset({
    "79c56272a9a8cdce3ea33b02e3bf29d64959b0c71acd29356c1db037ab55275d",  # <=0.6.10
    "d80987d204a67eb7a6893663451412e57168eeb430a8b54cb85afc5f081b6215",  # 0.7.1
    "d2799776aa17b8922f7a21287214e754e3a572cd863860ecd565f2e156265a58",  # 0.8.0 (first dual-screen core)
    "49884561acd715a8f6fdac6d40674497924ea31c55c6c5e2e6cefba1c95dc0ee",  # 0.8.0 (app-dual core, SHM header offset bug)
    "4c6297bf8bfa219fa7f173a0eeffc46f2d40fba765171022952e74210f261e9f",  # 0.8.0 (SHM offset fixed, menu command duplication)
    "fb10a84965c880183815e161ed01df67154764c283a689b9b324255f2b56029a",  # 0.8.0 (duplicate menu fixed, B key quits sub-menu)
    "a11d28a5a7964fbc6e58c6d78a8698dffabef231e5c9382620400a3417630136",  # 0.8.0 (bridge/GBM race)
    "1872df267ad435293e06631c8aacad9a79b14dc8fae493d98470157d49609c94",  # 0.8.0 (BKEYFIX)
    "d66a888592d026759ad9fcdf82141c90f04de39847da2c307130ec7244fe03f8",  # 0.8.0 (BATFIX)
    "e9f5a2803c2f397f09ba9417aaf536527ffe9eb66a4e467eb29a343dd300c8e3",  # 0.8.0 (KEYFLOW)
    "1926f47b2fcb3ccb76f589dd7519ae8aba966bec57476fac6fe4fd2db9803ceb",  # 0.8.0 (BACKTOGAME)
    "e74a03d61a1266646f2f6dd6180927b1a32daeac5effada04df7c0f7fa13f3d2",  # 0.8.0 (FLICKERFIX)
    "69e484169690c6c3ab714104799414003367b1cd83a49a2a7b16fe91251619e4",  # 0.8.0 (FOCUS)
    "dd7452b4dee726b058ee150ec02cac7f7ebe2a4a76f33eddbff11a52da730106",  # 0.8.0 (XSWITCH)
    "43ea406c87e336f88aa53e221a458f84fc71ecb8085be44fb112661b3d9244c5",  # 0.8.0 (SHOPFIX)
    "a1851396ddf74721227921db7a196201754532b98bfa2126dc480d4d88cbc614",  # 0.8.0 (NATIVEKEY)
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


def install_owned(data, rel, src, owned):
    """Install one file under DATA if absent, or upgrade it only when we own it.

    Returns True when the ledger needs to be written. Never overwrites a file
    that is not already recorded as ours.
    """
    dst = data / rel
    try:
        src_digest = digest(src)
        if not dst.exists():
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
            owned[rel] = src_digest
            return True
        if rel in owned:
            if digest(dst) == owned[rel] and owned[rel] != src_digest:
                shutil.copy2(src, dst)
                owned[rel] = src_digest
                return True
        else:
            # Legacy install without a ledger: adopt only our known old core.
            # Runtime libraries are never adopted blindly because they may be
            # supplied by another installer or by the user.
            if rel == CORE_REL and digest(dst) in LEGACY_CORE_SHA256 and digest(dst) != src_digest:
                shutil.copy2(src, dst)
                owned[rel] = src_digest
                return True
    except OSError:
        pass
    return False


def install(data, app):
    owned = read_ledger(data) or {}
    added = False

    # 1) Core + runtime libraries: create when absent; on upgrade replace only
    #    files we own and that are still unmodified (digest matches ledger).
    #    A pre-existing file with no ledger entry or replaced by the user is
    #    never touched (except a recognised legacy core of our own).
    if install_owned(data, CORE_REL, app / "runtime/easyrpg_libretro.so", owned):
        added = True
    lib_src = app / "runtime/lib"
    if lib_src.is_dir():
        for p in sorted(lib_src.iterdir()):
            if not p.is_file() or p.is_symlink():
                continue
            name = p.name
            if name.startswith(".") or ".." in Path(name).parts:
                continue
            if install_owned(data, LIB_DIR_REL + "/" + name, p, owned):
                added = True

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
        # Tidy only directories that are now empty.
        for rel in (LIB_DIR_REL, "roms/easyrpg/media/box", "roms/easyrpg/media"):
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
