#!/bin/sh
# Ports shelf entry: install EasyRPG for BananaOS after copying the ZIP to /data.
D=/data/store/apps/easyrpg
LOG=/data/roms/easyrpg-install.log
mkdir -p /data/roms
{
    printf '=== %s EasyRPG install ===\n' "$(date '+%F %T')"
    if [ -f "$D/install.sh" ]; then
        sh "$D/install.sh"
    else
        printf 'missing %s/install.sh\n' "$D"
    fi
} >> "$LOG" 2>&1
sync
