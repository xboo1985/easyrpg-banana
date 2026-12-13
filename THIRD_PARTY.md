# Credits and sources

- **EasyRPG Player** (version 0.8.1.1-git, libretro core `easyrpg_libretro.so` for
  linux/aarch64, nightly build from the libretro buildbot) — GPL-3.0.
  Source: https://github.com/EasyRPG/Player
- **liblcf** (EasyRPG's RPG Maker data library, linked into the core) — GPL-3.0.
  Source: https://github.com/EasyRPG/liblcf
- **SDL2 / SDL2_ttf** — system libraries on BananaOS, used via ctypes at runtime.
- **Fusion Pixel font** (`fusion-pixel-12px-proportional-zh_hans.ttf`) — shipped with
  BananaOS, OFL license; used for Chinese UI text.
- **GBK mapping table** (`src/gbk_table.bin`) — generated from CP936 mappings by
  `packaging/gen-gbk-table.py` (build host's Python `gbk` codec).
- Test game used during development (`InterpreterTestGame`) is **not** included in
  releases; it is an upstream EasyRPG interpreter test fixture.

The core binary is distributed as a release asset (not committed to git history).
