## EasyRPG for BananaOS v0.5.2

Icon-only update. The EasyRPG store tile and repository logo now use the new artwork; game behavior is unchanged from v0.5.1.

### What's changed since v0.5.1

- Replaced the store tile icon (`packaging/icon.png`) and repository logo (`assets/logo.png`) with the supplied square artwork, resized without distortion to 128×128.
- Kept a 256×256 version as `packaging/icon-256.png` for future packaging/store use.
- The BananaOS system-shelf emblem remains owned by the system theme and is unchanged.

### Install

1. Download `EasyRPG-v0.5.2-BananaOS-aarch64.zip`.
2. Extract to the root of the first card's data partition (`/data`), merging `store/`.
3. Run `sh /data/store/apps/easyrpg/install.sh` (or open the tile once — it installs on first start).
4. Put your own games (folders containing `RPG_RT.ldb`, `.zip`/`.lzh` packs or `.squashfs` images) in `roms/easyrpg/` on either card. No commercial games are included.

Source tarball: `EasyRPG-v0.5.2-source.tar.gz`.

---

## EasyRPG for BananaOS v0.5.2（简体中文）

图标更新版。EasyRPG 商店磁贴和仓库 logo 已换成新图，游戏行为与 v0.5.1 相同。

### 相对 v0.5.1 的变更

- 商店磁贴图标（`packaging/icon.png`）和仓库 logo（`assets/logo.png`）已换成你提供的新方形图，未拉伸变形，尺寸为 128×128。
- 另保留一张 256×256 版本 `packaging/icon-256.png`，供后续打包或商店使用。
- BananaOS 系统货架图标仍由系统主题管理，本版没有改动。

### 安装

1. 下载 `EasyRPG-v0.5.2-BananaOS-aarch64.zip`；
2. 解压到第一张卡数据分区的根目录（`/data`），与已有 `store/` 合并；
3. 运行 `sh /data/store/apps/easyrpg/install.sh`（或直接打开磁贴一次，自动完成）；
4. 把你自己的游戏（文件夹含 `RPG_RT.ldb`、`.zip`/`.lzh` 包或 `.squashfs` 镜像）放到任意一张卡的 `roms/easyrpg/`。安装包不含任何商业游戏。

源码包为 `EasyRPG-v0.5.2-source.tar.gz`。
