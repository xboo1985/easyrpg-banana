#!/usr/bin/env python3
"""Host-side golden-frame regression for the EasyRPG BananaOS picker.

Drives the real picker on a handheld over ssh (device_runner.py renders each
scenario headlessly via the ONESHOT hook), pulls both panels back and compares
them against tests/regress/golden/<scenario>_{top,bottom}.png.

Run UI/script changes through this BEFORE installing them for manual testing:

    python tests/regress/regress.py               # compare vs golden
    python tests/regress/regress.py --update      # re-baseline golden images
    python tests/regress/regress.py --only grid-all

Device defaults to root@192.168.1.58 (override: --device or $EASYRPG_DEVICE).
The golden images are tied to the device's current game library, asset pack
and version; re-run --update whenever any of those legitimately change.
Exit code 0 = all scenarios pass.
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
GOLDEN = os.path.join(HERE, "golden")
WORK = os.path.join(tempfile.gettempdir(), "easyrpg-regress")


def sh(cmd, **kw):
    r = subprocess.run(cmd, shell=True, capture_output=True, text=True, **kw)
    if r.returncode != 0:
        sys.stderr.write(r.stdout[-2000:] + r.stderr[-2000:])
        raise SystemExit("command failed: %s" % cmd)
    return r.stdout


def fetch(dev, remote):
    r = subprocess.run("ssh -o BatchMode=yes %s 'cat %s'" % (dev, remote),
                       capture_output=True, shell=True)
    if r.returncode != 0:
        sys.stderr.write(r.stderr[-2000:])
        raise SystemExit("fetch failed: %s" % remote)
    return r.stdout


def run_scenario(dev, scen, updater):
    name = scen["name"]
    sh("scp -q -o BatchMode=yes %s %s:/tmp/" % (
        os.path.join(HERE, "device_runner.py"), dev))
    # Scenario JSON is piped over ssh stdin ("-" mode): Windows cmd.exe
    # mangles remote shell redirections, but stdin passes through untouched.
    scen_bytes = json.dumps(scen).encode("utf-8")
    r = subprocess.run("ssh -o BatchMode=yes %s python3 /tmp/device_runner.py -"
                       % dev, input=scen_bytes, capture_output=True, shell=True)
    if r.returncode != 0:
        sys.stderr.write(r.stdout[-2000:] + r.stderr[-2000:])
        raise SystemExit("runner failed for %s" % name)
    for fn in ("regress_%s_top.ppm" % name, "regress_%s_bottom.ppm" % name,
               "regress_%s.json" % name):
        data = fetch(dev, "/tmp/" + fn)
        open(os.path.join(WORK, fn), "wb").write(data)
    from PIL import Image, ImageChops

    frames = {}
    for scr in ("top", "bottom"):
        ppm = open(os.path.join(WORK, "regress_%s_%s.ppm" % (name, scr)), "rb").read()
        head = ppm[:15].decode()
        w, h = (int(x) for x in head.split()[1:3])
        img = Image.frombytes("RGB", (w, h), ppm[head.encode().find(b"255\n") + 4:])
        frames[scr] = img

    mani = json.load(open(os.path.join(WORK, "regress_%s.json" % name), encoding="utf-8"))
    results = {"name": name, "games": mani["games"], "version": mani["version"],
               "picker_md5": mani["picker_md5"][:8], "screens": {}}
    for scr, img in frames.items():
        gp = os.path.join(GOLDEN, "%s_%s.png" % (name, scr))
        if updater:
            img.save(gp)
            results["screens"][scr] = "updated"
            continue
        if not os.path.isfile(gp):
            results["screens"][scr] = "NO-GOLDEN"
            continue
        gold = Image.open(gp).convert("RGB").resize(img.size)
        diff = ImageChops.difference(gold, img)
        px = list(diff.getdata())
        tol = scen.get("pixel_tol", 24)
        changed = sum(1 for p in px if max(p) > tol)
        mean = sum(sum(p) for p in px) / (3.0 * len(px))
        frac = changed / float(len(px))
        ok = mean <= scen.get("mean_abs", 2.0) and frac <= scen.get("changed_frac", 0.005)
        results["screens"][scr] = "PASS mean=%.2f frac=%.4f" % (mean, frac) if ok \
            else "FAIL mean=%.2f frac=%.4f" % (mean, frac)
        if not ok:
            dp = os.path.join(WORK, "diff_%s_%s.png" % (name, scr))
            diff.save(dp)
            img.save(os.path.join(WORK, "got_%s_%s.png" % (name, scr)))
            results["screens"][scr] += " -> " + dp
    return results


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--device", default=os.environ.get("EASYRPG_DEVICE", "root@192.168.1.58"))
    ap.add_argument("--update", action="store_true", help="re-baseline golden images")
    ap.add_argument("--only", help="run a single scenario by name")
    args = ap.parse_args()

    cfg = json.load(open(os.path.join(HERE, "scenarios.json"), encoding="utf-8"))
    os.makedirs(WORK, exist_ok=True)
    os.makedirs(GOLDEN, exist_ok=True)
    scens = [s for s in cfg["scenarios"] if not args.only or s["name"] == args.only]
    for s in scens:
        json.dump(s, open(os.path.join(WORK, "scen_%s.json" % s["name"]), "w",
                          encoding="utf-8"))

    all_ok = True
    for s in scens:
        r = run_scenario(args.device, s, args.update)
        line = "%-14s v%s games=%-3d md5=%s | top: %s | bottom: %s" % (
            r["name"], r["version"], r["games"], r["picker_md5"],
            r["screens"]["top"], r["screens"]["bottom"])
        print(line)
        if not args.update and any(v.startswith(("FAIL", "NO-GOLDEN"))
                                   for v in r["screens"].values()):
            all_ok = False
    print("RESULT:", "GOLDEN UPDATED" if args.update else ("ALL PASS" if all_ok else "REGRESSION"))
    sys.exit(0 if (args.update or all_ok) else 1)


if __name__ == "__main__":
    main()
