#!/bin/sh
# EasyRPG 0.1.0 安装包安装脚本：在 /data 下解压本 zip 后到任意目录执行
#   unzip EasyRPG-v0.1.0-BananaOS-aarch64.zip -d /data
#   sh /data/store/apps/easyrpg/install.sh
# 然后在货架打开「EasyRPG」磁贴即可（首次先选中文/English）。
set -eu
D=/data/store/apps/easyrpg
[ -f "$D/install.sh" ] && chmod +x "$D/"*.sh "$D/"*.py 2>/dev/null || true
sh "$D/install.sh"
echo "EasyRPG 0.1.0 installed."
