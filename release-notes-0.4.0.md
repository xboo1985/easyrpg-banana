## EasyRPG for BananaOS v0.4.0

Adds `.squashfs` game packs on top of v0.3.1.

### What's new since v0.3.1

- **`.squashfs` / `.sqsh` game packs** — the picker now lists them alongside folders and ZIP/LZH packs. On launch the image is mount­read-only with the kernel squashfs driver, the core reads `RPG_RT.ldb` from the mount point, and the mount is cleaned up when the game exits. Mount failures fall back gracefully instead of hanging.
- Unchanged from v0.3.1: the installer creates the lowercase `roms/easyrpg` folder on both cards; in-game exit is hold **Select** ~1 s, then keep holding through the 3 s countdown back to the main menu.
- Version bumped to 0.4.0 everywhere (README ×2, packaging script, `VERSION`, release badge).

### Install

1. Download `EasyRPG-v0.4.0-BananaOS-aarch64.zip`.
2. Extract to the root of the first card's data partition (`/data`), merging `store/`.
3. Run `sh /data/store/apps/easyrpg/install.sh` (or open the tile once — it installs on first start).
4. Put your own RM2000/2003 game folders (containing `RPG_RT.ldb`), `.zip`/`.lzh` packs or `.squashfs` images in `roms/easyrpg/` on either card. No commercial games are included.

Source tarball: `EasyRPG-v0.4.0-source.tar.gz`.

---

## EasyRPG for BananaOS v0.4.0（简体中文）

在 v0.3.1 基础上新增 squashfs 游戏包支持。

### 相对 v0.3.1 的变更

- **`.squashfs` / `.sqsh` 游戏包**——选择器现在能识别并列显示，启动时用内核 squashfs 只读挂载，核心从挂载点读 `RPG_RT.ldb`，游戏结束自动卸载；挂载失败优雅回退不挂死。
- v0.3.1 的内容不变：安装时自动建小写 `roms/easyrpg` 目录；游戏中按住 **Select 约 1 秒**开始 3 秒倒计时、走完退出回主菜单。
- 全仓库版本号升至 0.4.0（双语 README、打包脚本、`VERSION`、徽章）。

### 安装

1. 下载 `EasyRPG-v0.4.0-BananaOS-aarch64.zip`；
2. 解压到第一张卡数据分区的根目录（`/data`），与已有 `store/` 合并；
3. 运行 `sh /data/store/apps/easyrpg/install.sh`（或直接打开磁贴一次，自动完成）；
4. 把你自己的 RM2000/2003 游戏文件夹（含 `RPG_RT.ldb`）、`.zip`/`.lzh` 包或 `.squashfs` 镜像放到任意一张卡的 `roms/easyrpg/`。安装包不含任何商业游戏。

源码包为 `EasyRPG-v0.4.0-source.tar.gz`。
