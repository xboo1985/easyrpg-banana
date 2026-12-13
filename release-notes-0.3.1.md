## EasyRPG for BananaOS v0.3.1

Small release: automatic lowercase game folder on install, and an in-game exit that returns to the main menu by holding Select.

### What's changed since v0.3.0

- **Installer creates the game folder** — `install.sh` now creates lowercase `roms/easyrpg` on whichever card(s) are present (both `/data/roms` and `/run/sd2/Roms`), with a bilingual `README.txt` inside. No uppercase folder is created.
- **In-game exit to main menu** — hold **Select** for about a second to start a 3-second countdown; keep holding to exit back to the picker. Releasing Select cancels. (Replaces the old long-press-Home panel switcher.)
- Version bumped to 0.3.1 everywhere (README ×2, packaging script, `VERSION`, release badge).

### Install

1. Download `EasyRPG-v0.3.1-BananaOS-aarch64.zip`.
2. Extract to the root of the first card's data partition (`/data`), merging `store/`.
3. Run `sh /data/store/apps/easyrpg/install.sh` (or open the tile once — it installs on first start).
4. Put your own RM2000/2003 game folders (containing `RPG_RT.ldb`) in `roms/easyrpg/` on either card. No commercial games are included.

Source tarball: `EasyRPG-v0.3.1-source.tar.gz`.

---

## EasyRPG for BananaOS v0.3.1（简体中文）

小版本：安装时自动建小写游戏目录，游戏内改为长按 Select 倒计时退出回主菜单。

### 相对 v0.3.0 的变更

- **安装时自动建游戏目录**——`install.sh` 现在在有卡的任一分区自动创建小写 `roms/easyrpg`（`/data/roms` 与 `/run/sd2/Roms` 都建），目录内放中英双语说明；不再建大写目录。
- **游戏内退出主菜单**——按住 **Select 约 1 秒**开始 3 秒倒计时，一直按住走完才退出回选择器；期间松开自动取消。（替代旧的长按 HOME 开面板守护。）
- 全仓库版本号升至 0.3.1（双语 README、打包脚本、`VERSION`、徽章）。

### 安装

1. 下载 `EasyRPG-v0.3.1-BananaOS-aarch64.zip`；
2. 解压到第一张卡数据分区的根目录（`/data`），与已有 `store/` 合并；
3. 运行 `sh /data/store/apps/easyrpg/install.sh`（或直接打开磁贴一次，自动完成）；
4. 把你自己的 RM2000/2003 游戏文件夹（含 `RPG_RT.ldb`）放到任意一张卡的 `roms/easyrpg/`。安装包不含任何商业游戏。

源码包为 `EasyRPG-v0.3.1-source.tar.gz`。
