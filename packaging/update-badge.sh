#!/bin/sh
# Regenerate assets/current-release.svg from the root VERSION file.
# VERSION is the single source of truth; never hand-edit the SVG.
# Run from anywhere:  sh packaging/update-badge.sh
set -eu
ROOT=$(cd "$(dirname "$0")/.." && pwd)
VER=$(tr -d ' \r\n' < "$ROOT/VERSION")
case "$VER" in
    [0-9]*.[0-9]*.[0-9]*) ;;
    *) printf 'update-badge: VERSION looks wrong: %s\n' "$VER" >&2; exit 1 ;;
esac

OUT="$ROOT/assets/current-release.svg"
cat > "$OUT" <<SVG
<svg xmlns="http://www.w3.org/2000/svg" width="102" height="20">
<rect width="52" height="20" fill="#17161C"/>
<rect x="52" width="46" height="20" fill="#3fa0d8"/>
<text x="5" y="14" font-family="Verdana" font-size="11" fill="#F1EDE2">release</text>
<text x="57" y="14" font-family="Verdana" font-size="11" fill="#17161C">v$VER</text>
</svg>
SVG
printf 'updated %s -> v%s\n' "$OUT" "$VER"
