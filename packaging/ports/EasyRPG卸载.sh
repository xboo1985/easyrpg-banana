#!/bin/sh
# Ports shelf entry: uninstall EasyRPG, keeping games and saves.
D=/data/store/apps/easyrpg
LOG=/data/roms/easyrpg-install.log
mkdir -p /data/roms
{
    printf '=== %s EasyRPG uninstall ===\n' "$(date '+%F %T')"
    if [ -f "$D/uninstall.sh" ]; then
        sh "$D/uninstall.sh"
    else
        printf 'missing %s/uninstall.sh\n' "$D"
    fi
} >> "$LOG" 2>&1
sync
