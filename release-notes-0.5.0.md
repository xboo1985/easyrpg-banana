## EasyRPG for BananaOS v0.5.0

Picker footer cleanup and a list/footer overlap fix. No behavior change to launching games.

### What's fixed/changed since v0.4.2

- **Footer text corrected** — the picker footer now reads "…Y settings · Start+Select exit · long-press Home exit picker". The in-game Select behavior is shown on its own line: hold Select ~1 s → 3 s countdown → back to the main menu (release to cancel). Previously the footer mixed the picker's Home-hold exit with the in-game Select action.
- **List no longer overlaps the footer** — the page size is now computed from the actual rendered row height and the footer occupies the space reserved below the list, instead of a hard-coded 16 rows. With many games the last visible row no longer paints over the footer text.
- Packaging from v0.4.2 unchanged: GPL-3.0 LICENSE shipped in the ZIP, pinned core build verified at build time, `packaging/check.sh` self-checks.

### Install

1. Download `EasyRPG-v0.5.0-BananaOS-aarch64.zip`.
2. Extract to the root of the first card's data partition (`/data`), merging `store/`.
3. Run `sh /data/store/apps/easyrpg/install.sh` (or open the tile once — it installs on first start).
4. Put your own games (folders containing `RPG_RT.ldb`, `.zip`/`.lzh` packs or `.squashfs` images) in `roms/easyrpg/` on either card. No commercial games are included.

Source tarball: `EasyRPG-v0.5.0-source.tar.gz`.

---

## EasyRPG for BananaOS v0.5.0（简体中文）

选择器底栏提示修正，并修复游戏列表与底栏重叠的问题。启动游戏的行为不变。

### 相对 v0.4.2 的变更

- **底栏提示修正**——选择器底栏现在写「…Y 设置 · Start+Select 退出 · 长按返回键退出选择器」；游戏中长按 Select 的行为单独一行提示：按住约 1 秒进入 3 秒倒计时、走完返回游戏主菜单（松手取消）。此前底栏把选择器的长按 Home 退出和游戏内的 Select 动作混在了一行。
- **列表不再压到底栏**——每页行数改为按实际渲染行高计算，底栏区域在列表下方预留，不再写死 16 行；游戏多时最后一行不会再画到底栏文字上。
- v0.4.2 的打包改进不变：安装包内附 GPL-3.0 LICENSE、构建时校验核心固定版本、`packaging/check.sh` 自检。

### 安装

1. 下载 `EasyRPG-v0.5.0-BananaOS-aarch64.zip`；
2. 解压到第一张卡数据分区的根目录（`/data`），与已有 `store/` 合并；
3. 运行 `sh /data/store/apps/easyrpg/install.sh`（或直接打开磁贴一次，自动完成）；
4. 把你自己的游戏（文件夹含 `RPG_RT.ldb`、`.zip`/`.lzh` 包或 `.squashfs` 镜像）放到任意一张卡的 `roms/easyrpg/`。安装包不含任何商业游戏。

源码包为 `EasyRPG-v0.5.0-source.tar.gz`。
