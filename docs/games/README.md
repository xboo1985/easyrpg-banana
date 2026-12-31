# 逐游戏 Profiles（gameprofiles.json）

双屏情报功能的逐款开关集中在这份配置里：
`/data/store/apps/easyrpg/assets/gameprofiles.json`。

## 字段

| 字段 | 默认 | 说明 |
|---|---|---|
| `info_bar` | `true` | 下屏顶栏情报条（当前地图名 · 步数 · 游玩时长）。关闭后核心完全停止渲染情报条，主游戏零开销。 |
| `idle_logo` | `true` | 游戏加载期下屏的封面闲置卡（复用 v0.9.0 自动封面）。 |

## 规则

- `default` 段是全局默认；`games` 段按**游戏目录名**（不含扩展名，不区分大小写）逐款覆盖。
- 未命中的游戏使用 `default`。
- 修改后下次启动游戏生效，无需重启选择器。

## 示例

```json
{
  "version": 1,
  "default": {"info_bar": true, "idle_logo": true},
  "games": {
    "某侦探游戏": {"info_bar": false},
    "某像素冒险": {"idle_logo": false}
  }
}
```

## 逐游戏玩法笔记（docs/games/<游戏名>.md）

每款游戏的操作要点、存档位置、已知问题等记录在 `docs/games/<游戏名>.md`。
模板见 `_TEMPLATE.md`。这些文档目前是给人看的知识库；后续版本会让选择器
详情页直接展示对应笔记。
