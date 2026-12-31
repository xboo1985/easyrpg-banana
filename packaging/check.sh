#!/bin/sh
# Static self-checks for the EasyRPG for BananaOS repo (no device needed).
# Run from anywhere:  sh packaging/check.sh
# Exits non-zero on the first failing category and prints a summary.
set -eu
ROOT=$(cd "$(dirname "$0")/.." && pwd)
cd "$ROOT"
FAIL=0
note() { printf '%s\n' "$*"; }
bad() { printf 'FAIL: %s\n' "$*" >&2; FAIL=1; }

note "== 1. Required files =="
for f in VERSION LICENSE THIRD_PARTY.md README.md README.zh-CN.md \
         assets/current-release.svg \
         packaging/build-package.sh packaging/core-info.txt packaging/EasyRPG.sh \
         packaging/gen-gbk-table.py packaging/install-package.sh packaging/update-badge.sh \
         src/easyrpg-picker.py src/easyrpg-menu.py src/langpick.py src/banana_ui.py \
         src/banana_appds.py src/gameinfo.py src/bin/easyrpg-app-bridge \
         src/assets/gameinfo.json \
         src/launch.sh src/launch-game.sh \
         src/install.sh src/uninstall.sh \
         src/bin/panel-switcher.sh src/bin/merge-systems.py \
         src/bin/auto-cover.py src/bin/auto-cover-app.py src/bin/shelf-icon.py src/bin/unpack-zip.py \
         src/bin/owned-files.py src/bin/easyrpg-ds-bridge packaging/store-remove.sh \
         src/bin/game-profile.py src/assets/gameprofiles.json \
         src/bin/bridge-src/app_bridge.cpp src/bin/bridge-src/appds_shm.h \
         src/bin/bridge-src/build_app_bridge.sh \
         src/bin/bridge-src/ds_bridge.cpp src/bin/bridge-src/dualscreen_shm.h \
         src/bin/bridge-src/build_ds_bridge.sh \
         tests/regress/regress.py tests/regress/device_runner.py tests/regress/scenarios.json \
         src/assets/gbk_table.bin src/assets/icon.png \
         src/assets/fonts/PixelifySans-Regular.ttf src/assets/fonts/PixelifySans-Medium.ttf \
         src/assets/fonts/OFL.txt \
         packaging/covers/manifest.txt; do
    [ -f "$f" ] || bad "missing file: $f"
done
[ -d src/assets/ds-skin ] && [ "$(ls -1 src/assets/ds-skin/*.rgba 2>/dev/null | wc -l)" -ge 8 ] \
    || bad "src/assets/ds-skin shell RGBA files missing (need >= 8: shell_game + 7 accents)"
[ -d packaging/ds-libs ] && [ "$(ls -1 packaging/ds-libs/*.so* 2>/dev/null | wc -l)" -ge 24 ] || bad "packaging/ds-libs runtime libraries missing (need >= 24)"
# Every cover in the manifest must exist as a PNG in packaging/covers.
python3 -I - "$ROOT" <<'PY' || bad "cover manifest/png mismatch"
import os, sys
root = sys.argv[1]
cd = os.path.join(root, "packaging", "covers")
names = [l.strip() for l in open(os.path.join(cd, "manifest.txt"), encoding="utf-8") if l.strip()]
missing = [n for n in names if not os.path.isfile(os.path.join(cd, n))]
for n in missing[:5]:
    print("FAIL: cover png missing: %s" % n, file=sys.stderr)
print("  covers: %d images" % len(names))
sys.exit(1 if missing else 0)
PY
[ "$FAIL" = 0 ] && note "  all present"

note "== 2. VERSION (single source of truth) =="
VER=$(tr -d ' \r\n' < VERSION)
case "$VER" in
    [0-9]*.[0-9]*.[0-9]*) note "  VERSION=$VER" ;;
    *) bad "VERSION looks wrong: '$VER'" ;;
esac
[ -f src/VERSION ] && bad "src/VERSION still exists (stale placeholder; version now comes from root VERSION)"

note "== 3. Core pin (packaging/core-info.txt) =="
PIN_MD5=$(grep '^CORE_MD5=' packaging/core-info.txt | cut -d= -f2-)
PIN_SHA=$(grep '^CORE_SHA256=' packaging/core-info.txt | cut -d= -f2-)
PIN_VER=$(grep '^CORE_UPSTREAM_VERSION=' packaging/core-info.txt | cut -d= -f2-)
[ -n "$PIN_MD5" ] || bad "no CORE_MD5 pin in packaging/core-info.txt"
[ -n "$PIN_SHA" ] || bad "no CORE_SHA256 pin in packaging/core-info.txt"
[ -n "$PIN_VER" ] || bad "no CORE_UPSTREAM_VERSION in packaging/core-info.txt"
if [ -f packaging/easyrpg_libretro.so ]; then
    ACT_MD5=$(python3 -I -c "import hashlib,sys;print(hashlib.md5(open(sys.argv[1],'rb').read()).hexdigest())" packaging/easyrpg_libretro.so)
    ACT_SHA=$(python3 -I -c "import hashlib,sys;print(hashlib.sha256(open(sys.argv[1],'rb').read()).hexdigest())" packaging/easyrpg_libretro.so)
    [ "$ACT_MD5" = "$PIN_MD5" ] || bad "core MD5 differs from pin ($ACT_MD5 != $PIN_MD5); update packaging/core-info.txt"
    [ "$ACT_SHA" = "$PIN_SHA" ] || bad "core SHA256 differs from pin"
    note "  core matches pin: $PIN_VER"
else
    note "  (core not present locally; pin check skipped — build-package.sh will verify at build time)"
fi

note "== 4. Python sources compile =="
python3 -I -m py_compile packaging/gen-gbk-table.py src/easyrpg-picker.py \
    src/easyrpg-menu.py src/langpick.py src/banana_ui.py src/banana_appds.py \
    src/gameinfo.py src/bin/merge-systems.py \
    src/bin/auto-cover.py src/bin/auto-cover-app.py src/bin/shelf-icon.py src/bin/unpack-zip.py \
    src/bin/owned-files.py src/bin/game-profile.py || bad "python compile failed"
note "  compiled OK"

note "== 5. Shell scripts: dash syntax =="
for f in packaging/build-package.sh packaging/check.sh packaging/update-badge.sh src/launch.sh \
         src/launch-game.sh src/bin/panel-switcher.sh src/install.sh \
         src/uninstall.sh packaging/store-remove.sh packaging/install-package.sh packaging/EasyRPG.sh; do
    sh -n "$f" || bad "sh -n failed: $f"
done
note "  syntax OK"

note "== 6. LICENSE looks like GPL-3.0 =="
grep -q "GNU GENERAL PUBLIC LICENSE" LICENSE || bad "LICENSE does not contain the GPL title"
grep -q "Version 3" LICENSE || bad "LICENSE is not GPL version 3"

note "== 7. Build the install ZIP =="
sh packaging/build-package.sh
ZIP=dist/EasyRPG-v$VER-BananaOS-aarch64.zip
[ -f "$ZIP" ] || bad "built ZIP not found: $ZIP"
python3 -I - "$ZIP" "$VER" <<'PY'
import sys, zipfile
z = zipfile.ZipFile(sys.argv[1])
names = z.namelist()
want = {
    'apps/easyrpg/VERSION': sys.argv[2],
    'apps/easyrpg/easyrpg-picker.py': None,
    'apps/easyrpg/easyrpg-menu.py': None,
    'apps/easyrpg/langpick.py': None,
    'apps/easyrpg/launch.sh': None,
    'apps/easyrpg/launch-game.sh': None,
    'apps/easyrpg/bin/panel-switcher.sh': None,
    'apps/easyrpg/install.sh': None,
    'apps/easyrpg/uninstall.sh': None,
    'apps/easyrpg/bin/merge-systems.py': None,
    'apps/easyrpg/bin/auto-cover.py': None,
    'apps/easyrpg/bin/auto-cover-app.py': None,
    'apps/easyrpg/bin/shelf-icon.py': None,
    'apps/easyrpg/bin/unpack-zip.py': None,
    'apps/easyrpg/bin/owned-files.py': None,
    'apps/easyrpg/bin/game-profile.py': None,
    'apps/easyrpg/assets/gameprofiles.json': None,
    'apps/easyrpg/assets/ds-skin/shell_game.rgba': None,
    'apps/easyrpg/bin/easyrpg-ds-bridge': None,
    'apps/easyrpg/bin/easyrpg-app-bridge': None,
    'apps/easyrpg/banana_appds.py': None,
    'apps/easyrpg/gameinfo.py': None,
    'apps/easyrpg/assets/gameinfo.json': None,
    'apps/easyrpg/covers/manifest.txt': None,
    'apps/easyrpg/assets/gbk_table.bin': None,
    'apps/easyrpg/assets/LICENSE': None,
    'apps/easyrpg/assets/THIRD_PARTY.md': None,
    'apps/easyrpg/assets/icon.png': None,
    'apps/easyrpg/banana_ui.py': None,
    'apps/easyrpg/assets/fonts/PixelifySans-Regular.ttf': None,
    'apps/easyrpg/assets/fonts/PixelifySans-Medium.ttf': None,
    'apps/easyrpg/assets/fonts/OFL.txt': None,
    'apps/easyrpg/images/icon.png': None,
    'apps/easyrpg/runtime/easyrpg_libretro.so': None,
    'apps/easyrpg/runtime/core-info.txt': None,
    'tiles/EasyRPG.sh': None,
    'install.sh': None,
}
ok = True
forbidden = [n for n in names if n.startswith('roms/ports/') or n.startswith('store/')]
if forbidden:
    print('FAIL: ZIP still contains store/ or roms/ports/ entries: %s' % forbidden[:5], file=sys.stderr)
    ok = False
for name, expect in want.items():
    if name not in names:
        print('FAIL: ZIP missing %s' % name, file=sys.stderr); ok = False
    elif expect is not None and z.read(name).decode().strip() != expect:
        print('FAIL: ZIP %s content %r != %r' % (name, z.read(name), expect), file=sys.stderr); ok = False
covers = [n for n in names if n.startswith('apps/easyrpg/covers/') and n.endswith('.png')]
manifest = [n for n in names if n.endswith('covers/manifest.txt')]
if len(covers) < 1 or not manifest:
    print('FAIL: covers missing from ZIP (%d png, %d manifest)' % (len(covers), len(manifest)), file=sys.stderr)
    ok = False
else:
    libs = [n for n in names if n.startswith('apps/easyrpg/runtime/lib/') and '.so.' in n]
    if len(libs) < 24:
        print('FAIL: bundled runtime libs missing (%d)' % len(libs), file=sys.stderr)
        ok = False
    else:
        print('  ZIP runtime libs: %d SONAME files' % len(libs))
    print('  ZIP covers: %d images + manifest' % len(covers))
icons = [n for n in names if n.startswith('apps/easyrpg/assets/gameicons/') and n.endswith('.png')]
blurs = [n for n in names if n.startswith('apps/easyrpg/assets/gameicons_blur/') and n.endswith('.png')]
boxes = [n for n in names if n.startswith('apps/easyrpg/assets/shelfboxes/') and n.endswith('.png')]
if len(icons) < 100 or len(blurs) < 100 or len(boxes) < 100:
    print('FAIL: offline game database icons/blur/boxart missing (%d icons, %d blur, %d boxart)' % (len(icons), len(blurs), len(boxes)), file=sys.stderr)
    ok = False
else:
    print('  ZIP game database: %d icons + %d blurred backdrops + %d shelf boxart' % (len(icons), len(blurs), len(boxes)))
if ok:
    print('  ZIP contents OK (%d entries)' % len(names))
sys.exit(0 if ok else 1)
PY
[ $? -eq 0 ] || bad "ZIP content check failed"
note "== 8. README + SVG version badges in sync =="
grep -q "tag/v$VER" README.md || bad "README.md does not reference v$VER"
grep -q "tag/v$VER" README.zh-CN.md || bad "README.zh-CN.md does not reference v$VER"
python3 -I - "$VER" <<'PY' || bad "assets/current-release.svg version out of sync (run sh packaging/update-badge.sh)"
import sys, re
want = "v" + sys.argv[1]
svg = open("assets/current-release.svg", encoding="utf-8").read()
found = re.findall(r"v\d+\.\d+\.\d+", svg)
if found != [want]:
    print("FAIL: badge shows %s, expected %s" % (found, want), file=sys.stderr)
    sys.exit(1)
print("  badges reference v%s (README x2 + SVG)" % sys.argv[1])
PY

if [ "$FAIL" != 0 ]; then
    note "check: FAILED"
    exit 1
fi
note "check: ALL OK (app v$VER)"
