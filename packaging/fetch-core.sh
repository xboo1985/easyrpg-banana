#!/bin/sh
# Fetch the pinned aarch64 core (packaging/easyrpg_libretro.so) for CI builds.
#
# The core is not committed to git (.gitignore); it ships inside the install
# ZIP of every GitHub Release. This script downloads the latest release's
# EasyRPG-vX.Y.Z-BananaOS-aarch64.zip, extracts
# apps/easyrpg/runtime/easyrpg_libretro.so and verifies it against the SHA256
# pin in packaging/core-info.txt.
#
# Asset lookup prefers `gh` (authenticated; used in CI with GH_TOKEN) and
# falls back to the unauthenticated GitHub API. An explicit asset URL can be
# passed as $1.
#
# Usage: sh packaging/fetch-core.sh [asset-url]
set -eu
ROOT=$(cd "$(dirname "$0")/.." && pwd)
cd "$ROOT"
REPO=${EASYRPG_REPO:-xboo1985/easyrpg-banana}
mkdir -p dist

PIN_SHA=$(grep '^CORE_SHA256=' packaging/core-info.txt | cut -d= -f2-)
[ -n "$PIN_SHA" ] || { echo "no CORE_SHA256 pin" >&2; exit 1; }

if [ -f packaging/easyrpg_libretro.so ]; then
    HAVE=$(python3 -I -c "import hashlib,sys;print(hashlib.sha256(open(sys.argv[1],'rb').read()).hexdigest())" packaging/easyrpg_libretro.so)
    if [ "$HAVE" = "$PIN_SHA" ]; then
        echo "core already present and matches pin ($PIN_SHA)"
        exit 0
    fi
    echo "existing core differs from pin; re-fetching" >&2
    rm -f packaging/easyrpg_libretro.so
fi

ASSET_URL=${1:-}
if [ -z "$ASSET_URL" ] && command -v gh >/dev/null 2>&1; then
    echo "looking up latest release install ZIP via gh..."
    ASSET_URL=$(gh release view --repo "$REPO" --json assets \
        --jq '.assets[] | select(.name | endswith("-BananaOS-aarch64.zip")) | .browser_download_url' 2>/dev/null || true)
fi
if [ -z "$ASSET_URL" ]; then
    echo "looking up latest release install ZIP via API..."
    ASSET_URL=$(python3 - <<'PY'
import json, os, subprocess, sys, urllib.request, urllib.error
repo = os.environ.get("EASYRPG_REPO", "xboo1985/easyrpg-banana")
hdrs = {"Accept": "application/vnd.github+json", "User-Agent": "easyrpg-ci"}
try:
    fill = subprocess.run(["git", "credential", "fill"],
                          input="protocol=https\nhost=github.com\n\n",
                          capture_output=True, text=True, timeout=15)
    tok = [l.split("=", 1)[1] for l in fill.stdout.splitlines()
           if l.startswith("password=")]
    if tok:
        hdrs["Authorization"] = "Bearer " + tok[0]
except Exception:
    pass
req = urllib.request.Request(
    "https://api.github.com/repos/%s/releases?per_page=10" % repo, headers=hdrs)
try:
    rels = json.load(urllib.request.urlopen(req, timeout=60))
except urllib.error.HTTPError as e:
    print("HTTP", e.code, e.read()[:300], file=sys.stderr)
    raise
for r in rels:
    if r.get("draft") or r.get("prerelease"):
        continue
    for a in r.get("assets", []):
        if a["name"].endswith("-BananaOS-aarch64.zip"):
            print(a["browser_download_url"])
            raise SystemExit(0)
raise SystemExit("no BananaOS-aarch64.zip asset found in recent releases")
PY
)
fi
echo "downloading $ASSET_URL"
curl -fsSL --retry 3 -o dist/_ci-core.zip "$ASSET_URL"

python3 - <<'PY'
import zipfile, hashlib, sys
z = zipfile.ZipFile("dist/_ci-core.zip")
names = [n for n in z.namelist() if n.endswith("runtime/easyrpg_libretro.so")]
if not names:
    sys.exit("core not found inside install ZIP")
data = z.read(names[0])
got = hashlib.sha256(data).hexdigest()
pin = [l.split("=", 1)[1].strip() for l in open("packaging/core-info.txt", encoding="utf-8")
       if l.startswith("CORE_SHA256=")][0]
if got != pin:
    sys.exit("core SHA256 mismatch: got %s, pin %s" % (got, pin))
open("packaging/easyrpg_libretro.so", "wb").write(data)
print("core fetched OK (%d bytes, sha256 %s)" % (len(data), got))
PY
rm -f dist/_ci-core.zip
echo "packaging/easyrpg_libretro.so ready"
