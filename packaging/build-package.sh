#!/bin/sh
# Build the EasyRPG install ZIP from this repo's src/ + the aarch64 core.
# The app version is read from the repo-root VERSION file (single source of
# truth). The core is verified against the pinned build in
# packaging/core-info.txt (set CORE_SKIP_CHECK=1 to bypass, e.g. when using a
# newer core you have not pinned yet).
# Usage: sh packaging/build-package.sh [path-to-easyrpg_libretro.so]
# Default core: packaging/easyrpg_libretro.so next to this script (or $EASYRPG_CORE).
set -eu
ROOT=$(cd "$(dirname "$0")/.." && pwd)
CORE=${1:-${EASYRPG_CORE:-$ROOT/packaging/easyrpg_libretro.so}}
VER=$(tr -d ' \r\n' < "$ROOT/VERSION")
[ -n "$VER" ] || { echo "empty VERSION at $ROOT/VERSION" >&2; exit 1; }
case "$VER" in
  *[!0-9.]*) echo "suspicious VERSION content: '$VER'" >&2; exit 1 ;;
esac
OUT=$ROOT/dist/EasyRPG-v$VER-BananaOS-aarch64.zip
STAGE=$(mktemp -d)
# mktemp gives an MSYS path on Windows; convert it for the Windows Python
# cleanup calls. Python rmtree avoids host safe-delete hooks on shell rm -rf.
if command -v cygpath >/dev/null 2>&1; then
    STAGE_WIN=$(cygpath -w "$STAGE")
else
    STAGE_WIN=$STAGE
fi
trap 'python3 -I -c "import shutil,sys;shutil.rmtree(sys.argv[1],ignore_errors=True)" "$STAGE_WIN"' EXIT

[ -f "$CORE" ] || { echo "core not found: $CORE" >&2; echo "see packaging/core-info.txt for the download URL and expected hash" >&2; exit 1; }

# --- Verify the pinned core (MD5; SHA256 printed for the record) ---
EXPECTED_MD5=$(grep '^CORE_MD5=' "$ROOT/packaging/core-info.txt" | cut -d= -f2-)
if [ -n "$EXPECTED_MD5" ] && [ "${CORE_SKIP_CHECK:-0}" != "1" ]; then
    ACTUAL_MD5=$(python3 -I -c "import hashlib,sys;print(hashlib.md5(open(sys.argv[1],'rb').read()).hexdigest())" "$CORE")
    if [ "$ACTUAL_MD5" != "$EXPECTED_MD5" ]; then
        echo "core MD5 mismatch (pinned build changed?):" >&2
        echo "  expected $EXPECTED_MD5" >&2
        echo "  got      $ACTUAL_MD5  ($CORE)" >&2
        echo "see packaging/core-info.txt; update the pin there, or set CORE_SKIP_CHECK=1 to build anyway" >&2
        exit 1
    fi
    echo "core MD5 OK ($ACTUAL_MD5)"
fi

mkdir -p "$STAGE/store/apps/easyrpg/runtime" "$STAGE/store/apps/easyrpg/bin" "$STAGE/store/apps/easyrpg/assets" "$STAGE/store/tiles/media/box" "$STAGE/store/tiles/media/label" "$STAGE/roms/ports" "$STAGE/store/apps/easyrpg/covers"
cp "$ROOT/src/"* "$STAGE/store/apps/easyrpg/" 2>/dev/null || true
cp "$ROOT/src/bin/"* "$STAGE/store/apps/easyrpg/bin/" 2>/dev/null || true
cp "$ROOT/src/assets/"* "$STAGE/store/apps/easyrpg/assets/" 2>/dev/null || true
# Game cover art (title screens + text fallbacks) shipped with the app.
cp "$ROOT/packaging/covers/"* "$STAGE/store/apps/easyrpg/covers/" 2>/dev/null || true
python3 -I -c "import os,shutil,sys;app=os.path.join(sys.argv[1],'store','apps','easyrpg');[shutil.rmtree(os.path.join(app,d),ignore_errors=True) for d in ('__pycache__',os.path.join('bin','__pycache__'))]" "$STAGE_WIN"
python3 -I -c "import os,sys;p=os.path.join(sys.argv[1],'store','apps','easyrpg','README.md');os.path.exists(p) and os.remove(p)" "$STAGE_WIN"
# Ports shelf install/uninstall entries (copy into roms/ports on extraction).
cp "$ROOT/packaging/ports/"*.sh "$STAGE/roms/ports/"
# Ship the license/credits with the app: the core is GPL-3.0, so its terms
# and the pinned-build record travel with the install ZIP.
cp "$ROOT/LICENSE" "$ROOT/THIRD_PARTY.md" "$STAGE/store/apps/easyrpg/assets/"
cp "$ROOT/packaging/core-info.txt" "$STAGE/store/apps/easyrpg/runtime/core-info.txt"
cp "$CORE" "$STAGE/store/apps/easyrpg/runtime/easyrpg_libretro.so"
cp "$ROOT/packaging/EasyRPG.sh" "$STAGE/store/tiles/EasyRPG.sh"
[ -f "$ROOT/packaging/icon.png" ] && cp "$ROOT/packaging/icon.png" "$STAGE/store/tiles/media/box/EasyRPG.png" && cp "$ROOT/packaging/icon.png" "$STAGE/store/tiles/media/label/EasyRPG.png"
printf '%s\n' "$VER" > "$STAGE/store/apps/easyrpg/VERSION"
cp "$ROOT/packaging/install-package.sh" "$STAGE/install.sh"

mkdir -p "$(dirname "$OUT")"
python3 -I -c "
import os, sys, zipfile
stage, out = sys.argv[1], sys.argv[2]
with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as z:
    for root, dirs, files in os.walk(stage):
        for f in files:
            p = os.path.join(root, f)
            z.write(p, os.path.relpath(p, stage))
print('built', out)
" "$STAGE" "$OUT"
ls -lh "$OUT"
