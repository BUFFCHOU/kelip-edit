# 把计划做成片：Remotion / HyperFrames 里怎么落

先选好框架（Remotion / HyperFrames），再按 `visual-style.md` 定画面。这里只讲把 `plan.resolved.json` 接到两套现成流水线上：
- Remotion：一个 composition 读 `plan.resolved.json`，每个 base 事件一个镜头组件，主讲人、字幕、音频各一层（见下文第 2 节）。
- HyperFrames：一个 build 脚本把 `plan.resolved.json` 转成 `data-start` / `data-duration`。
- 画面统一按 `visual-style.md` 定的那套做，别用框架模板自带的渐变底 + 卡片。

API 细节去 `/remotion-best-practices` 或 `/hyperframes`。

## 1. 时间只从 plan.resolved.json 拿

- 每个事件的 `t` / `frame`（开始）、`end` / `end_frame`（结束）已经算好了，包括提前量、吸进停顿、按帧取整。
- 代码里直接读，**不要再用模板的 `at()` / `W.at()` 重查**：那两个函数只返回整个 ASR 词的开头，不分字、不纠正停顿，也没有提前量。
- 粗剪改了：重新导出 words.json，重跑 `plan_timing.py`，再重新 build。

```ts
// Remotion：src/data/plan.json = plan.resolved.json
import plan from "../data/plan.json";
export const EV = Object.fromEntries(plan.events.map((e) => [e.id, e]));   // EV.e012.frame / EV.e012.end_frame
```

```python
# HyperFrames build.py
P = json.load(open(os.path.join(HERE, "..", "plan.resolved.json"), encoding="utf-8"))
EV = {e["id"]: e for e in P["events"]}          # EV["e012"]["t"], EV["e012"]["end"]
```

## 2. 五层怎么对应

| 计划里的层 | Remotion（口播模板） | HyperFrames（build.py 这套） |
|---|---|---|
| `base` 整屏画面 | 每段一个 `<Sequence from={frame} durationInFrames={end_frame - frame}>`，里面放素材组件（`<Img>` / `@remotion/media` 的 `<Video>` / 自制图表）；`host: true` 的段放整幅摄像头 | `B.scene(sid, t, end, inner)` 或 `B.video(vid, src, t, dur, box)`；`host: true` 用 `camIn(t, d)` / `camOut(t, d)` |
| `overlay` 叠加元素 | `<Sequence>` 包 `<Pop at={t} until={end} from="up|left|right|zoom">` | `B.overlay(oid, t, end, html)`，进场 `pop` / `fly` / `slam`，退场 `out(sel, end - 0.3)` |
| `host` 主讲人小窗 | `<Pip keys={[[t, pose], …]}>`：`pip`→`"tr"`，`side`→`"big"`，`hidden`→`"hide"`；base 层 `host: true` 的段用 `"full"` | `pip(t, state)`：`pip`→`"tr"`，`side`→`"big"` / `"bigc"`，`hidden`→`"hide"`；base 层 `host: true` 的段用 `camIn` / `camOut` |
| `camera` 运镜 | 给当前段外面包一层，`interpolate(frame, [f0, f1], [1, 1.08])` 驱动 `scale` / `translate` | `kb(sel, t, end, 1.0, 1.06)` 缓推，`mv(sel, t, {x, y, scale}, d)` 平移，`pulse(sel, t)` 脉冲 |
| `sound` 音效 | `<Sequence from={frame}><Audio src=…/></Sequence>`，或沿用 `sfx.py` 预混 | `fx(t, name, gain)`（写进 `sfx_cues.json`，`sfx.py` 混音） |

## 3. 常用原语的写法

按头部作者的用量排序。没列的看 `primitives.md` 的 Remotion / HyperFrames 两列。

| 原语 | 什么时候用（数据） | Remotion | HyperFrames |
|---|---|---|---|
| `CUT.HARD` 硬切 | 换素材时 87–95% 不加转场 | 相邻 `<Sequence>` 首尾相接 | 两个 scene 首尾相接 |
| `CUT.SCALE` 景别突变 | 转折、设问、抖包袱时让主讲人"凑近"：每 10 分钟 9–14 次 | 同一路摄像头下一段 `scale(1.25)` | `B.video` 第二段换更紧的 box |
| `GFX.CHART` 图表 | 数据句：小Lin说 61% 出字、58% 出图形 | SVG + `@remotion/paths` 的 `evolvePath` 画线，柱子用 `interpolate` 长高 | `draw(sel, t, d)` 描线、`count(id, t, a, b, d)` 跳数 |
| `TXT.NUMBER` 数字强调 | 数据句里的那个数字 | `interpolate` 数值 + 格式化 | `count()` |
| `TXT.LABEL` 标注文字 | 对比、数据、证据句 | 自建小标签 + `@remotion/shapes` 箭头 | 小标签 `pop`，箭头 `draw` |
| `GFX.HIGHLIGHT` 标记强调 | 证据句（截图上框出那句话）、强调句 | 框和荧光条用 `evolvePath` / `scaleX` | `marker(sel, t, d)` 荧光条、`draw` 描框 |
| `GFX.BUILD` 分步揭示 | 列举、机制、步骤：小Lin说列举句 137 次 | 各元素按各自事件的 `frame` 错开入场 | 各元素按各自 `t` 依次 `pop` |
| `TXT.DEFINE` 名词解释卡 | 定义句：小Lin说 71% 出字 | 卡片组件（词条 + 一行小字） | `B.overlay` + `pop` |
| `TXT.LIST` 要点逐条 | 列举 | 每条一个 `<Pop>`，`at` 用各条的 `frame` | 每条一个 `pop` |
| `TXT.TITLE` 标题章节卡 | 章节、转场（小Lin说） | 自建大标题 + `spring` | `slam` 或 `pop` 大标题 |
| `TXT.KEYWORD` 关键词强调 | 强调句，把这个词本身打在屏幕上 | `<Pop>` 大字 | `slam` 大字 |
| `TXT.LOWER_THIRD` 人名条 | 身份句、介绍他人 | 自建 | `fly` 进场的小条 |
| `TXT.SOURCE` 来源注释 | 外部素材：何同学的网上素材角上都标「素材源于网络」 | 角落静态小字，跟着素材那一段 | 同左 |
| `TRN.DISSOLVE` 叠化 | 少用：每 10 分钟 1–6 次 | `@remotion/transitions` 的 `fade()` | Crossfade |
| `TRN.DIP` 过黑过白 | 何同学换段落时用（每 10 分钟 5.7 次） | 纯色 `AbsoluteFill` + 两段 fade | Color Dip |
| `CAM.PAN` / `CAM.PUSH` 平移 / 缓推 | 静图、截图别干放：何同学证据句 26% 做推拉 | `interpolate` 驱动 `translate` / `scale` | `kb()` / `mv()` |
| `LAY.PIP` 主讲人小窗 | 小Lin说放素材时 24% 留小窗；可lip 的口播成片以头像小圆窗为主 | `<Pip>` | `pip()` |
| `FX.GRADE` / `FX.RETRO` 调色 / 复古 | 讲历史、旧事件（小Lin说时间地点句） | CSS `filter` | media-use 处理配方 / CSS `filter` |

## 4. 插播和接缝

- `plan.resolved.json` 的 `inserts` 列出粗剪里的插播（电影片段等）。它们的 base 事件是用 `at_time` 挂的，画面和声音按 `edl.json` 的 `src` / `src_a` / `dur` 接进来；插播期间小窗写 `hidden`。
- `seams` 是粗剪接缝。没盖住的接缝已经列在 `warnings` 里，落地前确认每个都处理了。

## 5. 素材文件放哪

- 按事件 ID 命名，比如 `e007-白宫航拍.mp4`、`e015-官邸记者会.png`，计划、todo、代码三处对得上。
- Remotion 放 `public/`，用 `staticFile()`；HyperFrames 放工程的 `assets/`。
- 外部素材在画面角落标来源，学何同学写「素材源于网络」或具体出处，用 `TXT.SOURCE`。

## 6. 做完自查

1. 先出约 1 分钟样片确认风格，再渲全片。
2. 按每个事件的 `frame` 和 `frame + 15` 抽帧拼图，看画面有没有在该出现时出现。Remotion 用 `npx remotion still`，HyperFrames 用 `snapshot`。
3. HyperFrames 跑 `check` 查遮挡、溢出；Remotion 只能抽帧自己看。
4. 渲完量响度：短视频平台口播成片一般在 −14 到 −15 LUFS。

## 7. 频道规矩示例（作者自己的，按你的频道改）

- 说到哪动画跳到哪，配音效；**不要 PPT 风格**（整页整页地翻）。
- 主讲人：设问、转折、表态整屏出镜；讲解时主讲在小窗或缩小的窗口里，旁边放卡片。**主讲画面不放大超过摄像头原画 1.0 倍**，粗剪接缝用 5 帧叠化盖住，不靠推近。
- 开头直接进口播或正文，不加独立封面片头、静音字卡或空白等待；封面另外导出，不放进时间线。
- 私人信息（健康数据、分数、别人的名字和头像）不进画面；工作单位的内部画面、同事不露。
- **产品段先展示真实产品**。按 plan.bound.json 绑定的原始素材渲染，读取 visual.caption 和 attribution 标注来源。展示关键动作和反馈，译文保留专名。不要因为 editorial_review 临时换成手绘。检查导出画面与已审片段一致。
- 竖屏 1080×1920 / 横屏 1920×1080，30 fps。

## 8. 整体加速和音效

**加速：只加速口播，在新时间轴上重做计划。**
1. 粗剪产物按倍数换算，原文件不动：
   - 人声 `atempo`，不变调；
   - `words-cut.json` 的 start / end 除以倍数；
   - `edl.json` 的 `out_a` / `out_b` / `total` 除以倍数。
2. 计划里写死的秒数（接缝的 `at_time`、`after`）在生成 plan.json 时统一除以倍数。
3. 重跑 `plan_timing.py`。字和图停留时间会变短，有几条会掉到 1 秒以下，把挂靠词往前挪。
4. 落地：摄像头 `<Video playbackRate={倍数}>` 直接按倍速取帧；字幕和总长按倍数换算；动画、官方素材保持原速。

**音效：要多、要明显、要对准。**
- **密度**：每分钟 20–35 个，太轻太少观众听不出来。
  - 非主讲的整屏换画面：嗖；从主讲切出去的那下最响。切回主讲人不加声。
  - 卡片、列表、标签出现：啵。数字：叮。框选、高亮：咔哒。盖章、标题：低频重击。
  - 镜头里自己的动作（打字、点鼠标、代码一行行出）：按镜头代码里的帧数补拟音。
  - 0.12–0.18 秒以内撞在一起的只留优先级高的。
- **音量**：每个音效先归一到 50 ms RMS 峰值 −21 dBFS 再乘增益（0.25–0.45）；人声 400 ms 响度中位约 −16.6 dBFS 时，音效 p95 在 −30 dBFS 左右。
- **对齐**：很多音效素材开头有一段静音（叮约 0.31 s、和弦 0.41 s、打字 0.45 s、啵 0.11 s，嗖的峰值在 0.17 s），播放起点要减掉这段：嗖用峰值对刀，其余用起音对元素出现那一帧。riser 是 10 秒的长铺垫，要从高潮前 10 秒起放。
- **配乐**：铺在人声下面，人声一出来自动压低 8–9 dB，整片响度 −14.5 LUFS 左右。
