## EasyRPG for BananaOS v0.5.3

Picker redesign plus in-game exit/restart fixes. Game launching, titles and saves are otherwise unchanged from v0.5.2.

### What's changed since v0.5.2

- **BananaOS-style picker** — neutral panels, EasyRPG purple accent, card rows with format/card badges, a details pane for the selected game, proportional scrollbar, and a one-line Controls footer. Fixed the startup texture crash and the last-row clipping (the final game is always visible, never under the footer).
- **Hold Select to restart** — holding Select for about 1 second in game restarts the current game; releasing earlier cancels. The system shelf emblem now uses the app icon via the current user theme.
- **Exit goes straight to the game list** — choosing exit in game now quits the RetroArch process (stdin `QUIT` on content unload; the quit FIFO must be created or the launch aborts loudly instead of silently stalling in the frontend menu) and reopens the picker list. Games launch directly through `launch-game.sh` on the verified path.
- Shell/Python sources are forced to LF line endings, preventing the CRLF shebang flash-crash.

### Install

1. Download `EasyRPG-v0.5.3-BananaOS-aarch64.zip`.
2. Extract to the root of the first card's data partition (`/data`), merging `store/`.
3. Run `sh /data/store/apps/easyrpg/install.sh` (or open the tile once — it installs on first start).
4. Put your own games (folders containing `RPG_RT.ldb`, `.zip`/`.lzh` packs or `.squashfs` images) in `roms/easyrpg/` on either card. No commercial games are included.

Source tarball: `EasyRPG-v0.5.3-source.tar.gz`.

---

## EasyRPG for BananaOS v0.5.3（简体中文）

选择器改版与游戏内退出/重启修复。游戏启动、标题与存档行为与 v0.5.2 相同。

### 相对 v0.5.2 的变更

- **BananaOS 风格新版选择器**——中性面板、EasyRPG 紫色强调、带格式/卡片徽章的卡片行、选中游戏详情面板、比例滚动条和单行按键提示；同时修复启动崩溃与最后一行被页脚遮挡（最后一个游戏始终可见）。
- **长按 Select 重启游戏**——游戏中长按 Select 约 1 秒重启当前游戏，提前松手取消；系统货架的 EasyRPG 图标已通过当前用户主题换成应用图标。
- **退出直进游戏列表**——游戏内选退出时 RetroArch 进程真正退出（内容卸载时经 stdin 发 `QUIT`；退出 FIFO 建不起来会明确报错中止，不再静默停在前端菜单），随后重开选择器列表。游戏仍走已验证的 `launch-game.sh` 直启路径。
- Shell/Python 源码强制 LF 换行，避免 CRLF 破坏 shebang 导致闪退。

### 安装

1. 下载 `EasyRPG-v0.5.3-BananaOS-aarch64.zip`；
2. 解压到第一张卡数据分区的根目录（`/data`），与已有 `store/` 合并；
3. 运行 `sh /data/store/apps/easyrpg/install.sh`（或直接打开磁贴一次，自动完成）；
4. 把你自己的游戏（文件夹含 `RPG_RT.ldb`、`.zip`/`.lzh` 包或 `.squashfs` 镜像）放到任意一张卡的 `roms/easyrpg/`。安装包不含任何商业游戏。

源码包为 `EasyRPG-v0.5.3-source.tar.gz`。
