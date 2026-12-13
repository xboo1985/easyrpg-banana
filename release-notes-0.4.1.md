## EasyRPG for BananaOS v0.4.1

Fix release: fresh installs now find games on the main shelf too, not just in the picker.

### What's fixed since v0.4.0

- **Shelf system registration** — the `[easyrpg]` section now sets `folder = easyrpg` (lowercase, matching where the installer creates `roms/easyrpg` on both cards) and adds `squashfs sqsh` to `ext`. Previously the shelf looked in a derived path/extension set, so games placed per the README showed in the picker but not on the shelf.
- **Shelf launches go through `launch-game.sh`** — `.squashfs` packs clicked on the shelf now mount and unmount correctly instead of being handed raw to RetroArch.
- Existing installs are repaired in place by rerunning `install.sh` (idempotent upgrade of the section).

### Install

1. Download `EasyRPG-v0.4.1-BananaOS-aarch64.zip`.
2. Extract to the root of the first card's data partition (`/data`), merging `store/`.
3. Run `sh /data/store/apps/easyrpg/install.sh` (or open the tile once — it installs on first start).
4. Put your own RM2000/2003 game folders (containing `RPG_RT.ldb`), `.zip`/`.lzh` packs or `.squashfs` images in `roms/easyrpg/` on either card. No commercial games are included.

Source tarball: `EasyRPG-v0.4.1-source.tar.gz`.

---

## EasyRPG for BananaOS v0.4.1（简体中文）

修复版：全新安装后游戏在主菜单货架也能找到了，不再只是选择器里能看到。

### 相对 v0.4.0 的修复

- **货架系统注册修正**——`[easyrpg]` 段增加 `folder = easyrpg`（小写，与安装脚本创建的 `roms/easyrpg` 一致），`ext` 增加 `squashfs sqsh`。此前货架按派生路径/扩展名扫描，按 README 放的游戏在选择器里有、货架里没有。
- **货架启动走 `launch-game.sh`**——在货架点 squashfs 包也会正确挂载/卸载，不再把原始包直接丢给 RetroArch。
- 已装用户重跑 `install.sh` 即可原地修复（幂等升级该段）。

### 安装

1. 下载 `EasyRPG-v0.4.1-BananaOS-aarch64.zip`；
2. 解压到第一张卡数据分区的根目录（`/data`），与已有 `store/` 合并；
3. 运行 `sh /data/store/apps/easyrpg/install.sh`（或直接打开磁贴一次，自动完成）；
4. 把你自己的 RM2000/2003 游戏文件夹（含 `RPG_RT.ldb`）、`.zip`/`.lzh` 包或 `.squashfs` 镜像放到任意一张卡的 `roms/easyrpg/`。安装包不含任何商业游戏。

源码包为 `EasyRPG-v0.4.1-source.tar.gz`。
