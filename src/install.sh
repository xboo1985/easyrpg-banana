#!/bin/sh
# 一次性安装/注册（幂等）：核心就位 + 在用户配置里追加 [easyrpg] 系统段。
# 核心已在 /data/retroarch/cores 时跳过；系统段已存在时不重复添加。
set -eu
D=/data/store/apps/easyrpg
CORE_DST=/data/retroarch/cores/easyrpg_libretro.so
mkdir -p /data/retroarch/cores
# 新装系统里用户级 retroarch.cfg 可能还没有（系统模板在 /etc/banana/retroarch.cfg）。
# launch-game.sh 直启核心需要它；缺失时幂等复制模板，不改系统只读模板本身。
if [ ! -f /data/retroarch/retroarch.cfg ] && [ -f /etc/banana/retroarch.cfg ]; then
    cp /etc/banana/retroarch.cfg /data/retroarch/retroarch.cfg 2>/dev/null || true
fi
# 游戏目录：只用小写 roms/easyrpg（两张卡都建；已有的大写 EASYRPG 是同一目录，不重复建）。
for base in /data/roms /run/sd2/Roms; do
    [ -d "$base" ] || continue
    mkdir -p "$base/easyrpg" 2>/dev/null || continue
    d="$base/easyrpg"
    [ -f "$d/README.txt" ] || cat > "$d/README.txt" <<'EOF'
把 RPG Maker 2000/2003 的游戏文件夹（含 RPG_RT.ldb）放进这个目录，
或把游戏打包成 .zip，放进本目录即可。打开 EasyRPG 应用即可游玩。

Put your RM2000/2003 game folders (containing RPG_RT.ldb) here,
or drop .zip packs here. Open the EasyRPG app to play.
EOF
done
if [ ! -f "$CORE_DST" ] && [ -f "$D/runtime/easyrpg_libretro.so" ]; then
    cp "$D/runtime/easyrpg_libretro.so" "$CORE_DST"
fi
SYS=/data/banana/systems.conf
mkdir -p "$(dirname "$SYS")"
touch "$SYS"
if ! grep -qi '^\[easyrpg\]' "$SYS"; then
    {
        echo ''
        echo '[easyrpg]'
        echo 'name = EasyRPG (RPG Maker 2000/2003)'
        echo 'maker = EasyRPG'
        echo 'folder = easyrpg'
        echo 'ext = ldb zip lzh easyrpg squashfs sqsh'
        echo 'run = /data/store/apps/easyrpg/launch-game.sh %ROM%'
        echo 'perf = balanced'
    } >> "$SYS"
else
    # 已有旧段（0.4.0 前装的）补齐 folder/ext/run 三行，幂等。
    python3 - "$SYS" <<'PY'
import re, sys
p = sys.argv[1]
text = open(p, encoding="utf-8", errors="ignore").read()
lines = text.splitlines()
out, in_sec, seen_keys = [], False, set()
for ln in lines:
    s = ln.strip().lower()
    if s.startswith("[") and s.endswith("]"):
        if in_sec:
            for k, v in (("folder", "easyrpg"),
                         ("ext", "ldb zip lzh easyrpg squashfs sqsh"),
                         ("run", "/data/store/apps/easyrpg/launch-game.sh %ROM%")):
                if k not in seen_keys:
                    out.append("%s = %s" % (k, v))
        in_sec = (s == "[easyrpg]")
        seen_keys = set()
        out.append(ln)
        continue
    if in_sec:
        m = re.match(r"\s*([A-Za-z_]+)\s*=", ln)
        if m:
            seen_keys.add(m.group(1).lower())
            if m.group(1).lower() == "ext":
                ln = "ext = ldb zip lzh easyrpg squashfs sqsh"
            elif m.group(1).lower() == "folder":
                ln = "folder = easyrpg"
            elif m.group(1).lower() == "run":
                ln = "run = /data/store/apps/easyrpg/launch-game.sh %ROM%"
    out.append(ln)
if in_sec:
    for k, v in (("folder", "easyrpg"),
                 ("ext", "ldb zip lzh easyrpg squashfs sqsh"),
                 ("run", "/data/store/apps/easyrpg/launch-game.sh %ROM%")):
        if k not in seen_keys:
            out.append("%s = %s" % (k, v))
open(p, "w", encoding="utf-8").write("\n".join(out) + "\n")
PY
fi
# 系统货架图标：主题按系统 id 取图标（未设置时 easyrpg 与 openbor 等共用
# sword.png）。当前用户主题里写入 easyrpg 专属映射，指向应用内 icon.png；
# 找不到当前主题或主题不可解析时跳过（不影响其余安装步骤）。
python3 - "$D/icon.png" <<'PY'
import json, os, re, sys
icon = sys.argv[1]
settings = "/data/banana/settings.conf"
theme_name = None
try:
    for line in open(settings, encoding="utf-8", errors="ignore"):
        m = re.match(r"\s*theme\s*=\s*(\S+)", line)
        if m:
            theme_name = m.group(1)
            break
except OSError:
    pass
if not theme_name or not os.path.isfile(icon):
    sys.exit(0)
base = theme_name.split(":", 1)[-1]
theme_path = "/data/banana/themes/%s.json" % base
if not os.path.isfile(theme_path):
    sys.exit(0)
try:
    text = open(theme_path, encoding="utf-8").read()
    parsed = json.loads(re.sub(r"(?m)^[ \t]*//.*$", "", text))
except Exception:
    sys.exit(0)
icons = parsed.get("icons") or {}
if icons.get("easyrpg") != icon:
    icons["easyrpg"] = icon
    parsed["icons"] = icons
    with open(theme_path, "w", encoding="utf-8") as fh:
        fh.write(json.dumps(parsed, ensure_ascii=False, indent=2) + "\n")
PY
# 让正在运行的前端立刻重读系统列表：删除合并缓存由 systems-merge 在前端下次启动时重建；
# 若前端支持热重扫，文件变化事件会自动触发（实测 tiles 目录有变化事件，系统列表同理）。
[ -f /run/banana/systems.conf ] && /usr/libexec/banana/systems-merge >/dev/null 2>&1 || true
exit 0
