#!/bin/sh
# Manual installer for a ZIP extracted into /data/store on BananaOS.
#   unzip EasyRPG-vX.Y.Z-BananaOS-aarch64.zip -d /data/store
#   sh /data/store/install.sh
# The Store itself does not use this script: it follows catalog.json's package
# contract. This is only a convenience for manual installs.
set -eu
D=/data/store/apps/easyrpg
[ -f "$D/install.sh" ] || { echo "no app at $D (extract the ZIP into /data/store)" >&2; exit 1; }
chmod +x "$D/"*.sh "$D/"*.py 2>/dev/null || true
sh "$D/install.sh"
echo "EasyRPG installed; open the EasyRPG tile once to finish registration."
