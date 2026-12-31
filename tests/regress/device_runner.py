#!/usr/bin/env python3
"""Regression runner that executes ON THE DEVICE (BananaOS handheld).

Renders one scenario of the EasyRPG picker headlessly (ONESHOT mode: one
present, no input loop), then dumps both panels as PPM plus a small manifest.
The host-side tests/regress/regress.py pushes this file over ssh, runs it and
compares the frames against tests/regress/golden/*.png.

Usage: python3 device_runner.py /tmp/regress_scen.json
"""
import hashlib
import importlib.util
import json
import os
import struct
import sys

APP = "/data/store/apps/easyrpg"


def frame_to_ppm(bgra):
    """RGBA8888 canvas bytes -> P6 PPM bytes (host PPM writers need RGB)."""
    n = len(bgra) // 4
    rgb = bytearray(n * 3)
    rgb[0::3] = bgra[2::4]
    rgb[1::3] = bgra[1::4]
    rgb[2::3] = bgra[0::4]
    return b"P6\n640 480\n255\n" + bytes(rgb)


def main():
    # Scenario JSON comes either from a file or stdin ("-"; stdin avoids
    # Windows cmd.exe quoting problems when piping over ssh).
    raw = sys.stdin.buffer.read() if sys.argv[1] == "-" else \
        open(sys.argv[1], "rb").read()
    scen = json.loads(raw.decode("utf-8"))
    name = scen["name"]
    os.environ["EASYRPG_APPDS_ONESHOT"] = "1"
    if scen.get("screen"):
        os.environ["EASYRPG_APPDS_SCREEN"] = scen["screen"]
    else:
        os.environ.pop("EASYRPG_APPDS_SCREEN", None)

    sys.path.insert(0, APP)
    import banana_appds
    real_stop = banana_appds.stop_bridge
    banana_appds.stop_bridge = lambda: None  # frames must survive until dumped

    spec = importlib.util.spec_from_file_location("picker", APP + "/easyrpg-picker.py")
    m = importlib.util.module_from_spec(spec)
    sys.modules["picker"] = m
    spec.loader.exec_module(m)

    games = m.scan_games()
    pick = scen.get("pick")
    if pick:
        # "=name" is an exact match; otherwise substring (first hit wins).
        hits = ([g for g in games if g[0] == pick[1:]] if pick.startswith("=")
                else [g for g in games if pick in g[0]])
        if hits:
            games = hits
    m.run_ui(games)

    FB = banana_appds.FRAME_BYTES
    for scr in ("top", "bottom"):
        with open("/dev/shm/easyrpg-app-" + scr, "rb") as fh:
            d = fh.read()
        fi = struct.unpack_from("<I", d, 16)[0]
        off = 64 + (fi & 1) * FB
        with open("/tmp/regress_%s_%s.ppm" % (name, scr), "wb") as out:
            out.write(frame_to_ppm(d[off:off + FB]))

    manifest = {
        "name": name,
        "picker_md5": hashlib.md5(open(APP + "/easyrpg-picker.py", "rb").read()).hexdigest(),
        "games": len(games),
        "version": open(APP + "/VERSION", encoding="utf-8").read().strip(),
    }
    with open("/tmp/regress_%s.json" % name, "w", encoding="utf-8") as fh:
        json.dump(manifest, fh)
    real_stop()


if __name__ == "__main__":
    main()
