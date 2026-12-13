# EasyRPG (BananaOS 商店应用)

在掌机上运行 EasyRPG 游戏（RPG Maker 2000 / 2003 作品，如《黑暗圣剑传说》等经典中文 RM 游戏）的商店应用。

## 组成

| 文件 | 说明 |
|---|---|
| `runtime/easyrpg_libretro.so` | EasyRPG Player 0.8.1.1 的 libretro 核心（aarch64 nightly，libretro 构建农场） |
| `easyrpg-picker.py` | 双屏游戏选择器（纯 Python + ctypes SDL2，无需编译）；下屏说明、上屏列表，手柄操作 |
| `launch.sh` | 商店磁进入口：先安装/注册再打开选择器 |
| `install.sh` | 一次性幂等安装：核心 → `/data/retroarch/cores/`，在 `/data/banana/systems.conf` 末尾追加 `[easyrpg]` 系统段 |

## 在 BananaOS 里怎么用

安装后有两个入口：

1. **商店应用磁贴「EasyRPG」**：打开选择器，方向键选游戏、A 启动；
2. **主菜单的 EasyRPG 系统**（注册后出现，与 GBA/NDS 并列）：游戏以列表形式出现在系统货架里，
   封面/最近游玩等走系统原生流程。

## 游戏放哪

把 RM2000/2003 游戏**整个文件夹**（含 `RPG_RT.ldb`、`RPG_RT.ini`）放进：

- 卡2：`Roms/EASYRPG/`（或 `/run/sd2/Roms/EASYRPG/`)
- 或内置存储：`/data/roms/EASYRPG/`

也支持 `.zip` / `.lzh` 打包游戏文件（核心自解压）。

> RM2k 游戏文件夹名建议不要带特殊符号（空格可以，前端显示为文件夹名或 `RPG_RT.ini` 的 `GameTitle`）。

## 无头测试（不占用屏幕）

```sh
sh /data/store/apps/easyrpg/test_headless.sh
```

依次验证：核心文件、ctypes 加载、游戏扫描、RetroArch null 视频实际装载。

## 还原

```sh
rm -rf /data/store/apps/easyrpg /data/store/tiles/EasyRPG.sh /data/store/tiles/media/box/EasyRPG.png /data/store/tiles/media/label/EasyRPG.png
rm -f /data/retroarch/cores/easyrpg_libretro.so
# 从 /data/banana/systems.conf 删掉末尾 [easyrpg] 段后重启桌面即可
```

## 说明

- 核心版本 0.8.1.1-git（nightly）：RPG_RT 数据解析与事件解释完整；新版核心更新后把
  `.so` 覆盖到 `runtime/` 再打开一次应用即可（install.sh 会补装；已存在时保留现有版本，
  想强制升级删 `/data/retroarch/cores/easyrpg_libretro.so` 即可）。
- 游戏内语言/字体由核心设置（默认 WenQuanYi 字体随核心内置）；中文 RM2k 游戏注意其
  编码（GBK 游戏在核心里显示正常）。
