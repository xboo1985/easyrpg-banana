## EasyRPG for BananaOS v0.5.1

Fix: long-pressing Select in game now reliably returns to the main menu instead of exiting the app.

### What's fixed since v0.5.0

- **Process-group kill bug (root cause)** — the in-game exit daemon used `killpg(game_pid)` to stop RetroArch. The game shared a process group with the whole store-app session, so the signal reached `run-store-app` and its trap killed the entire app session. `launch-game.sh` now starts RetroArch under `setsid` in its own process group, and the daemon signals only the game PID.
- **Countdown no longer grabs the display** — the old countdown opened a second full-screen SDL window on the same KMSDRM display while RetroArch was running; destroying it could leave the display mode unrestored and the game exited right after. The countdown is now pure evdev timing (no extra window), release-to-cancel behavior unchanged.

Hold Select ~1 s → 3 s countdown → keep holding to exit to the main menu; release at any point to cancel and keep playing.

### Install

1. Download `EasyRPG-v0.5.1-BananaOS-aarch64.zip`.
2. Extract to the root of the first card's data partition (`/data`), merging `store/`.
3. Run `sh /data/store/apps/easyrpg/install.sh` (or open the tile once — it installs on first start).
4. Put your own games (folders containing `RPG_RT.ldb`, `.zip`/`.lzh` packs or `.squashfs` images) in `roms/easyrpg/` on either card. No commercial games are included.

Source tarball: `EasyRPG-v0.5.1-source.tar.gz`.

---

## EasyRPG for BananaOS v0.5.1（简体中文）

修复：游戏中长按 Select 现在能可靠地回到主菜单，不再把整个应用一起退出。

### 相对 v0.5.0 的修复

- **进程组误杀（根源）**——游戏内退出守护原用 `killpg(game_pid)` 停 RetroArch，而游戏和整个商店应用会话同在一个进程组，信号会打到 `run-store-app` 并触发其陷阱把整个会话杀掉。`launch-game.sh` 现在用 `setsid` 把 RetroArch 单独放进自己的进程组，守护只向游戏 PID 发信号。
- **倒计时不再抢显示**——旧倒计时在 RetroArch 运行中于同一 KMSDRM 显示上另开全屏 SDL 窗口，窗口销毁后显示模式可能无法恢复、游戏随即退出。现改为纯 evdev 计时（不再开窗口），松手取消的行为不变。

长按 Select 约 1 秒 → 3 秒倒计时 → 一直按住退出回主菜单；任意时刻松手取消并继续游戏。

### 安装

1. 下载 `EasyRPG-v0.5.1-BananaOS-aarch64.zip`；
2. 解压到第一张卡数据分区的根目录（`/data`），与已有 `store/` 合并；
3. 运行 `sh /data/store/apps/easyrpg/install.sh`（或直接打开磁贴一次，自动完成）；
4. 把你自己的游戏（文件夹含 `RPG_RT.ldb`、`.zip`/`.lzh` 包或 `.squashfs` 镜像）放到任意一张卡的 `roms/easyrpg/`。安装包不含任何商业游戏。

源码包为 `EasyRPG-v0.5.1-source.tar.gz`。
