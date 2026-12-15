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
         packaging/build-package.sh packaging/core-info.txt packaging/EasyRPG.sh \
         packaging/gen-gbk-table.py packaging/install-package.sh \
         src/easyrpg-picker.py src/easyrpg-menu.py src/langpick.py \
         src/launch.sh src/launch-game.sh src/panel-switcher.sh src/install.sh \
         src/gbk_table.bin src/icon.png; do
    [ -f "$f" ] || bad "missing file: $f"
done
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
    src/easyrpg-menu.py src/langpick.py || bad "python compile failed"
note "  compiled OK"

note "== 5. Shell scripts: dash syntax =="
for f in packaging/build-package.sh packaging/check.sh src/launch.sh \
         src/launch-game.sh src/panel-switcher.sh src/install.sh \
         packaging/install-package.sh packaging/EasyRPG.sh; do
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
    'store/apps/easyrpg/VERSION': sys.argv[2],
    'store/apps/easyrpg/easyrpg-picker.py': None,
    'store/apps/easyrpg/easyrpg-menu.py': None,
    'store/apps/easyrpg/langpick.py': None,
    'store/apps/easyrpg/launch.sh': None,
    'store/apps/easyrpg/launch-game.sh': None,
    'store/apps/easyrpg/panel-switcher.sh': None,
    'store/apps/easyrpg/install.sh': None,
    'store/apps/easyrpg/gbk_table.bin': None,
    'store/apps/easyrpg/LICENSE': None,
    'store/apps/easyrpg/THIRD_PARTY.md': None,
    'store/apps/easyrpg/icon.png': None,
    'store/apps/easyrpg/runtime/easyrpg_libretro.so': None,
    'store/apps/easyrpg/runtime/core-info.txt': None,
    'store/tiles/EasyRPG.sh': None,
    'install.sh': None,
}
ok = True
for name, expect in want.items():
    if name not in names:
        print('FAIL: ZIP missing %s' % name, file=sys.stderr); ok = False
    elif expect is not None and z.read(name).decode().strip() != expect:
        print('FAIL: ZIP %s content %r != %r' % (name, z.read(name), expect), file=sys.stderr); ok = False
if ok:
    print('  ZIP contents OK (%d entries)' % len(names))
sys.exit(0 if ok else 1)
PY
[ $? -eq 0 ] || bad "ZIP content check failed"
note "== 8. README version badges in sync =="
grep -q "tag/v$VER" README.md || bad "README.md does not reference v$VER"
grep -q "tag/v$VER" README.zh-CN.md || bad "README.zh-CN.md does not reference v$VER"
note "  badges reference v$VER"

if [ "$FAIL" != 0 ]; then
    note "check: FAILED"
    exit 1
fi
note "check: ALL OK (app v$VER)"
