#!/usr/bin/env python3
"""把 RPG Maker 游戏的 ZIP 解包到可写缓存目录，供 EasyRPG core 直接读取。

EasyRPG 的 libretro core 在 0.8.0 的 RetroArch 下无法可靠地从压缩包里定位
嵌套子目录中的 RPG_RT.ldb，结果停在前端菜单（看起来像“进游戏进了模拟器”）。
这里找到最浅的 RPG_RT.ldb，只解包它所在的目录子树，并把该子树的内容平铺到
缓存根目录，使 RPG_RT.ldb 恰好落在根目录——core 打开目录必定能加载。

同时把游戏放到 /data 的可写分区，core 的存档就写在缓存目录里，重启不丢。

用法: python3 unpack-zip.py <game.zip> <cache_dir>
成功返回 0；缓存目录由调用方负责失效（源 mtime+size 变化才重建）。
"""
import os
import shutil
import sys
import zipfile


def main():
    if len(sys.argv) != 3:
        print("usage: unpack-zip.py <game.zip> <cache_dir>", file=sys.stderr)
        return 2
    src, dst = sys.argv[1], sys.argv[2]
    try:
        z = zipfile.ZipFile(src)
    except Exception as exc:
        print("unpack-zip: cannot open %s: %s" % (src, exc), file=sys.stderr)
        return 1

    with z:
        names = z.namelist()
        ldb = [n for n in names if n.rsplit("/", 1)[-1].lower() == "rpg_rt.ldb"]
        if not ldb:
            print("unpack-zip: no RPG_RT.ldb in %s" % src, file=sys.stderr)
            return 1
        # 最浅、最短的 ldb 路径就是游戏入口
        ldb.sort(key=lambda n: (n.count("/"), len(n)))
        base = ldb[0].rsplit("/", 1)[0] + "/" if "/" in ldb[0] else ""

        tmp = dst + ".tmp"
        shutil.rmtree(tmp, ignore_errors=True)
        os.makedirs(tmp, exist_ok=True)
        try:
            for info in z.infolist():
                name = info.filename
                if not name.startswith(base):
                    continue
                rel = name[len(base):]
                if not rel or info.is_dir():
                    continue
                # 防目录穿越（本地游戏也应稳妥）
                if rel.startswith("/") or ".." in rel.split("/"):
                    continue
                out = os.path.join(tmp, rel)
                parent = os.path.dirname(out)
                if parent:
                    os.makedirs(parent, exist_ok=True)
                with z.open(info) as fin, open(out, "wb") as fout:
                    shutil.copyfileobj(fin, fout)
        except Exception as exc:
            print("unpack-zip: extract failed: %s" % exc, file=sys.stderr)
            shutil.rmtree(tmp, ignore_errors=True)
            return 1

    if not os.path.isfile(os.path.join(tmp, "RPG_RT.ldb")):
        print("unpack-zip: RPG_RT.ldb missing after extract", file=sys.stderr)
        shutil.rmtree(tmp, ignore_errors=True)
        return 1
    shutil.rmtree(dst, ignore_errors=True)
    os.rename(tmp, dst)
    return 0


if __name__ == "__main__":
    sys.exit(main())
