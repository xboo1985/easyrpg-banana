#!/bin/sh
# Cross-compile the game-side dual-screen bridge (ds_bridge.cpp) with the
# local aarch64-linux-musl toolchain + static libdrm objects.
# Usage: sh dualscreen/build_ds_bridge.sh   -> dualscreen/easyrpg-ds-bridge
set -eu
ROOT=$(cd "$(dirname "$0")/.." && pwd)
cd "$ROOT"
TC=_toolchain/aarch64-linux-musl/bin/aarch64-linux-musl-g++.exe
DRM=_toolchain/libdrm_build
"$TC" -O2 -std=c++17 -static \
    -I dualscreen \
    -I _toolchain/libdrm-2.4.115/include/drm \
    -I _toolchain/libdrm-2.4.115 \
    -o dualscreen/easyrpg-ds-bridge \
    dualscreen/ds_bridge.cpp \
    "$DRM/xf86drm.o" "$DRM/xf86drmMode.o" "$DRM/xf86drmHash.o" \
    "$DRM/xf86drmRandom.o" "$DRM/xf86drmSL.o"
ls -la dualscreen/easyrpg-ds-bridge
