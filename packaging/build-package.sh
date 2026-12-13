#!/bin/sh
# Build the EasyRPG 0.3.0 install ZIP from this repo's src/ + the aarch64 core.
# Usage: sh packaging/build-package.sh [path-to-easyrpg_libretro.so]
# Default core: packaging/easyrpg_libretro.so next to this script (or $EASYRPG_CORE).
set -eu
ROOT=$(cd "$(dirname "$0")/.." && pwd)
CORE=${1:-${EASYRPG_CORE:-$ROOT/packaging/easyrpg_libretro.so}}
OUT=$ROOT/dist/EasyRPG-v0.3.0-BananaOS-aarch64.zip
STAGE=$(mktemp -d)
trap 'rm -rf "$STAGE"' EXIT

[ -f "$CORE" ] || { echo "core not found: $CORE" >&2; echo "pass its path as \$1 or put it next to this script" >&2; exit 1; }

mkdir -p "$STAGE/store/apps/easyrpg/runtime" "$STAGE/store/tiles/media/box" "$STAGE/store/tiles/media/label"
cp "$ROOT/src/"* "$STAGE/store/apps/easyrpg/"
rm -f "$STAGE/store/apps/easyrpg/README.md"
cp "$CORE" "$STAGE/store/apps/easyrpg/runtime/easyrpg_libretro.so"
cp "$ROOT/packaging/EasyRPG.sh" "$STAGE/store/tiles/EasyRPG.sh"
[ -f "$ROOT/packaging/icon.png" ] && cp "$ROOT/packaging/icon.png" "$STAGE/store/tiles/media/box/EasyRPG.png" && cp "$ROOT/packaging/icon.png" "$STAGE/store/tiles/media/label/EasyRPG.png"
printf '0.3.0\n' > "$STAGE/store/apps/easyrpg/VERSION"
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
