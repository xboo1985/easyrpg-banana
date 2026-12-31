# EasyRPG for BananaOS v0.9.1

# 更新内容 / What's New

## 双屏情报工程（P1）/ Dual-screen intelligence

- **加载期闲置封面卡 / Idle cover card**: 启动游戏后、核心出帧前，下屏显示该游戏的封面卡（封面 + 分隔线 + 标题），出帧后自动切回正常皮肤。
  While the core has not published its first frame, the bottom screen shows a per-game cover card instead of a blank panel.
- **逐游戏 profiles / Per-game profiles**: 新增 `assets/gameprofiles.json`，可按游戏覆盖 `info_bar`（顶栏情报条）与 `idle_logo`（闲置封面卡）；`docs/games/` 提供逐游戏笔记模板。
- **情报条通道 / Info-strip channel**: 菜单 SHM 扩展 320×16 RGBA 情报区与 `info_seq`/`scene_type` 头部字段（双屏核心后续版本启用；旧核心完全兼容）。桥接已支持把情报条合成到下屏顶栏。
- **帧校验 / Frame CRC**: SHM 帧新增 CRC32 校验（offset 36），桥接端校验失败保留上一帧，坏帧不再闪屏；`crc==0` 兼容旧生产端。

## 封面策略 / Cover policy

- **复用掌机刮削封面 / Reuse device-scraped covers**: 掌机已有刮削封面（`<roms>/media/box/<stem>.png`）时，EasyRPG 不再自行刮削——闲置封面卡优先用刮削图；选择器配图缺失时直接复用刮削盒装图；已刮削的货架封面永不被重建（`--shelf-force` 也不碰）。

## 稳定性 / Stability

- **单实例守护 / Stale-instance guard**: 启动游戏前自动清理上次未退干净的 RetroArch/桥接实例。修复：上一局（含系统货架原生启动）残留 + 新启动 = 双实例 OOM 整机假死（1GB 内存机型必现）。
- **皮肤随包分发 / Shipped skins**: `assets/ds-skin/` 8 张下屏皮肤首次进入发布包（此前仅存在于已配置过的设备，新装机为裸显示）。
- **质量工程 / Quality engineering**: GitHub Actions CI（核心校验 + 包检查 + tag 自动发布）、无头回归框架（golden 帧逐像素比对）、桥接源码入库。

## 下载 / Downloads

| 文件 | 用途 |
|---|---|
| `EasyRPG-v0.9.1-BananaOS-aarch64.zip` | 手动安装包（解压到 `/data/store` 后运行 `install.sh`） |
| `EasyRPG-0.9.1-aarch64.zip` | Banana Store 商店包 |
| `EasyRPG-v0.9.1-source.tar.gz` | 源码包（GPL-3.0） |
| `SHA256SUMS-v091` | 校验和 |

安装后打开一次 EasyRPG 图标完成注册。核心版本：EasyRPG Player 0.8.2（双屏版）。
