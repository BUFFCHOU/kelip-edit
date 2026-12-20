# kelip-edit · 教 AI 学会剪辑：什么时候剪、剪成什么

**简体中文** | [English](README.en.md)

## BUFFCHOU v1.5.0 · 素材先行的中文口播剪辑

新增[中文口播写作与试读](references/narration.md)，按人物、结果、动机、情绪评价、玩法的优先级选择开头，从人、事或处境切入，用一次完整的使用过程讲清产品，从八个方向中按需提炼一个承接上文的商业观点，再试读并核对镜头。

基于 [skJack 原版](https://github.com/skJack/kelip-edit) 扩展。先看素材，再写台词，录后对齐并制作竖屏画面。保留原剪辑参数和作者署名。

- [更新说明](CHANGELOG.md) · [新版入口](SKILL.md) · [镜头表、翻译与竖屏构图示例](references/material-first.md)
- Python 3.10+。采集和竖屏预演需要 FFmpeg、ffprobe。真人原声 B 版另执行 `python -m pip install -r requirements-voice.txt`。
- 可直接说“先找产品演示和独立测评，给我逐句镜头表和纯口播稿”或“保留原声语速，用 B 版处理这条口播”。

## 原版方法与统计

一个给 Claude Code（也能给 Codex 用）的口播剪辑 skill。

Remotion、HyperFrames 这类框架让 AI 写代码就能做动画、图表、字卡，画面本身已经不难了。难的是 AI 不知道**什么时候该剪**、**该剪成什么**：什么规则都不给，它会每句话都切一刀，每分钟三四十刀，剪出来像一页一页翻的 PPT。

这个 skill 把三位中文区头部作者的剪法统计成规则，让 AI 先出一份**挂在口播原话上的剪辑计划**：每一刀挂在哪个词上、做什么动作、配什么素材、为什么在这儿剪。人审过计划，再交给 Remotion 或 HyperFrames 出片。

## 规则从哪来

- 小Lin说（财经科普）、何同学（科技纪录片）、影视飓风（数码测评）各 10 条片子，共 613 分钟。
- 程序先找镜头切点、分离人声找停顿、逐字转写；再用 OpenAI 的 Decisions API 让模型做选择题：这一刀是 108 个固定剪辑动作里的哪一个、挂在口播的哪个词上、这句话在干嘛（给数据、下定义、举例子、转折……27 类）。
- 一共标出 14,663 个剪辑点、7,698 句话、11,591 段素材，花了 40 美元左右。人工抽查 17 条，16 条和模型一致。

统计出来的几条规律：
- 画面卡在**词**上，不卡在句子上：小Lin说 91% 的剪辑能对到一个具体的词，挂的多是名词、地名、型号、数字。
- 画面比那个词**早一百多毫秒**出来，三个人都差不多；换整屏画面爱落在说话的停顿里。
- **不是每句都剪**：字幕换一行，画面跟着变的只有三四成；带转场的只有 5–13%，绝大多数是硬切。
- 字和图出来**至少停 1 秒**，一般停 3 秒多。
- 节奏差别很大：每分钟剪 27.5 / 24.2 / 17.7 刀，三套参数都存在 `data/presets.json` 里，想剪成谁的节奏就选谁。

## 安装

```bash
git clone https://github.com/BUFFCHOU/kelip-edit.git ~/.claude/skills/kelip-edit
# Codex：克隆到 ~/.codex/skills/kelip-edit
```

原版时间计算脚本只用 Python 标准库。逐字时间要自己准备（比如 faster-whisper 的 `word_timestamps=True`）。

## 怎么用

装好后在 Claude Code 里直接说，比如：
- 「把这段口播剪成片，像小Lin说那样」
- 「这期稿子还没录，先出剪辑计划和素材清单」
- 「这里该怎么剪？节奏太平了」

它会按 `SKILL.md` 的流程走：

```bash
S=~/.claude/skills/kelip-edit/scripts
# 还没录：按稿子和语速估一份逐字时间
python3 $S/script_words.py 口播稿.md > words.json
# 计划挂在词上 → 算出帧号、吸进停顿、加提前量，出给人审的 plan.md
python3 $S/plan_timing.py plan.json --words words-cut.json --voice voice-cut.wav --script 口播稿.md --edl edl.json
# 和参照作者逐项对比：密度、停留、转场、停顿……
python3 $S/check_plan.py plan.resolved.json
```

## 里面有什么

| 文件 | 内容 |
|---|---|
| `SKILL.md` | 工作流、时机规则、句子类型 → 剪法、素材摘要、三套风格、别做的事 |
| `references/timing.md` | 时机规则全文和依据 |
| `references/content-to-edit.md` | 27 类句子三位作者各自怎么剪（自动生成） |
| `references/assets.md` | 每类句子配什么素材、从哪来、对得多准（自动生成） |
| `references/primitives.md` | 108 个剪辑动作：怎么认、三人用量、Remotion / HyperFrames 写法提示（自动生成） |
| `references/styles.md` | 三人全部风格参数（自动生成） |
| `references/visual-style.md` | 画面照谁、几套做过成片的画风和坑 |
| `references/implement.md` | 把计划接到 Remotion / HyperFrames；加速、音效 |
| `references/plan-format.md` | `plan.json` / `plan.resolved.json` / `plan.md` / `assets-todo.md` 的格式 |
| `references/assets-howto.md`、`motionface.md` | 素材怎么找、怎么做；动效参考怎么用 |
| `scripts/` | `plan_timing.py`（挂靠词 → 帧号）、`check_plan.py`（对照参照作者）、`script_words.py`（录前估时间） |
| `data/` | 三位作者的参数、原语 ID → 中文名 |

## 要知道的几件事

- **全部是模型标注**，可信度见 `references/upstream.md` 末尾；三位都是中文知识 / 科技区，别的类型的视频不一定适用。
- **仓库里没有三位作者的任何视频、画面或完整逐字稿**，只有统计出来的数字和规则。标注用的原始数据不公开。
- 文中写到的三位作者只是分析对象，本项目和他们没有任何关系，也没有得到他们的认可或背书。
- 引用别人的画面要克制：整段播放、大图连放、截图墙容易被平台判「复制他人素材」限流（作者自己的一期就因此被限流过）。讲别人的片子优先手绘重画。
- `kelip` 预设是作者自己频道的默认（小Lin说的节奏 + 头像小圆窗为主），换成你的频道习惯就行。

## 作者

可lip（抖音 / 公众号「可lip说AI」）。讲这个 skill 的那期视频，本身就是用它剪的。

## 许可

[MIT](LICENSE)
