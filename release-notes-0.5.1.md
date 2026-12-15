## EasyRPG for BananaOS v0.5.1

In-game controls rework: hold Select to restart the game, double-tap B to exit the picker, and quitting in game goes straight back to the game list.

### What's changed since v0.5.0

**In game — hold Select to restart**

- Holding **Select for about 1 second** (still held) now **restarts the current game** from its title screen — no countdown. Releasing before 1 second cancels and the game continues.
- The daemon marks a restart request and ends only the game process; the launcher immediately relaunches the same game. It never returns to the picker or the system frontend on this path, and the app session is no longer at risk (see the fix below).

**Picker exit — double-tap B**

- Exiting the picker is now **double-tap B** (two presses within 0.5 s). A single press does nothing; after the window expires the count resets. The old **Start+Select** combo was removed; long-press Home (0.8 s) still works as a fallback but is no longer shown in the footer.

**Footer — one line**

- The picker footer is a single line starting with **“Controls:”** / **「按键提示：」**, followed by the explanations: A launch · Y settings · double-tap B exit · in-game hold Select to restart (release cancels). The earlier two-line footer (with the long-press Home hint) was removed, and the list page size again reserves space for just this one line.

**Quit in game — straight back to the game list**

- Choosing exit inside a game now quits RetroArch right away (`quit_on_close_content=true` in the per-launch config) and lands back on the **picker game list** — no stop at the RetroArch frontend menu. The main `retroarch.cfg` is untouched.

**Bug fix carried over from the earlier 0.5.1 build**

- The in-game exit daemon used to signal the whole process group, which could take the store-app session down with the game (“back to main menu, then the game exits”). RetroArch now runs in its own session (`setsid`) and only the game PID is signalled; the countdown window no longer grabs the display either.

Packaging from v0.4.2 unchanged: GPL-3.0 LICENSE shipped in the ZIP, pinned core build verified at build time, `packaging/check.sh` self-checks. Shell/Python sources are now forced to LF line endings (`.gitattributes`), which also prevents the CRLF breakage that once broke the daemon script on device.

### Install

1. Download `EasyRPG-v0.5.1-BananaOS-aarch64.zip`.
2. Extract to the root of the first card's data partition (`/data`), merging `store/`.
3. Run `sh /data/store/apps/easyrpg/install.sh` (or open the tile once — it installs on first start).
4. Put your own games (folders containing `RPG_RT.ldb`, `.zip`/`.lzh` packs or `.squashfs` images) in `roms/easyrpg/` on either card. No commercial games are included.

Source tarball: `EasyRPG-v0.5.1-source.tar.gz`.

---

## EasyRPG for BananaOS v0.5.1（简体中文）

游戏内操作重做：长按 Select 重启游戏、双按 B 退出选择器、游戏里退出直接回游戏列表。

### 相对 v0.5.0 的变更

**游戏内 —— 长按 Select 重启游戏**

- **长按 Select 约 1 秒**（仍按住）现在**重启当前游戏**，从标题画面重新开始，不再有倒计时。1 秒内松手则取消，游戏继续。
- 守护进程写重启标记后只终止游戏本身，启动脚本立即用同一路径重新拉起；这条路径不回选择器、也不回系统前端，应用会话不再受牵连（见下方修复）。

**选择器退出 —— 双按 B**

- 退出选择器改成**双按 B**（0.5 秒内按两次）：按一下没反应，超过窗口自动重新计时。原来的 **Start+Select** 组合已删除；长按 Home（0.8 秒）仍可退出，但底栏不再提示。

**底栏 —— 合成一行**

- 选择器底栏收成一行，以**「按键提示：」**开头，后面是各项说明：A 启动 · Y 设置 · 双按 B 退出 · 游戏中长按 Select 重启（松手取消）。原来两行底栏（带长按 Home 提示）已去掉，列表分页也只为这一行预留空间。

**游戏内退出 —— 直接回游戏列表**

- 在游戏里选退出时，RetroArch 直接退出（启动临时配置里加了 `quit_on_close_content=true`），回到**选择器游戏列表**，不再停在 RetroArch 前端菜单。系统主配置 `retroarch.cfg` 不动。

**沿用自更早 0.5.1 构建的修复**

- 游戏内退出守护原先向整个进程组发信号，可能把商店应用会话一起带走（表现为“回到主页后游戏退出”）。现在 RetroArch 用 `setsid` 单独成组，只向游戏 PID 发信号；倒计时小窗也不再抢显示。

v0.4.2 的打包改进不变：安装包内附 GPL-3.0 LICENSE、构建时校验核心固定版本、`packaging/check.sh` 自检。Shell/Python 源码已强制 LF 换行（`.gitattributes`），避免曾出现过的 CRLF 把守护脚本弄坏的问题再发生。

### 安装

1. 下载 `EasyRPG-v0.5.1-BananaOS-aarch64.zip`；
2. 解压到第一张卡数据分区的根目录（`/data`），与已有 `store/` 合并；
3. 运行 `sh /data/store/apps/easyrpg/install.sh`（或直接打开磁贴一次，自动完成）；
4. 把你自己的游戏（文件夹含 `RPG_RT.ldb`、`.zip`/`.lzh` 包或 `.squashfs` 镜像）放到任意一张卡的 `roms/easyrpg/`。安装包不含任何商业游戏。

源码包为 `EasyRPG-v0.5.1-source.tar.gz`。
