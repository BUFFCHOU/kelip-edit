# kelip-edit · Teaching AI *when* to cut and *what* to cut to

[简体中文](README.md) | **English**

## BUFFCHOU v1.5.0 · Footage-first editing

The [Chinese narration guide](references/narration.md) covers five opening templates in priority order, three narrative sequences, eight optional angles for closing insights, spoken phrasing and checking the final script against the footage.

Extends [skJack's original](https://github.com/skJack/kelip-edit). Review source footage before drafting, match narration to shots and carry Chinese translations and credits into the edit. [Changes](CHANGELOG.md) · [Workflow](SKILL.md) · [Examples](references/material-first.md) (Chinese).

Use Python 3.10+. Collection and portrait previews require FFmpeg and ffprobe. For optional voice processing run `python -m pip install -r requirements-voice.txt`. Source review, translation and final rendering involve external tools or editorial work.

## Original approach and statistics

A skill for Claude Code (it also works with Codex) for editing talking-head and explainer videos.

Frameworks like Remotion and HyperFrames let an AI write code that renders animations, charts and title cards, so producing visuals is no longer the hard part. The hard part is that the AI doesn't know **when to cut** or **what to cut to**. Without rules, it cuts on every sentence — 30 to 40 cuts a minute — and the result feels like flipping through slides.

This skill turns the editing habits of three leading Chinese creators into rules. The AI first writes an **edit plan anchored on the spoken words**: which word each cut hangs on, what happens on screen, which asset is used, and why the cut is there. A human reviews the plan, and only then is it built in Remotion or HyperFrames.

## Where the rules come from

- 30 videos, 613 minutes in total: 10 each from 小Lin说 (finance explainers), 何同学 (tech documentaries) and 影视飓风 (gadget reviews).
- Code first finds the shot cuts, separates the voice to find speech pauses, and transcribes word by word. Then OpenAI's Decisions API answers multiple-choice questions for every cut: which of 108 fixed editing primitives it is, which spoken word it hangs on, and what the sentence is doing (giving data, defining, giving an example, turning… 27 types).
- 14,663 cuts, 7,698 sentences and 11,591 asset shots were labelled for about USD 40. In a manual spot check, 16 of 17 labels agreed with the model.

A few things the statistics show:
- Visuals lock onto **words**, not sentences: 91% of 小Lin说's cuts can be tied to one specific word, mostly nouns, place names, model names and numbers.
- The picture arrives **a little over 0.1 s before** that word, for all three creators; full-screen changes like to land in speech pauses.
- **Not every sentence gets a cut**: only 26–43% of subtitle lines start with a visual change, and only 5–13% of cuts use a transition — almost everything is a hard cut.
- Text and graphics stay on screen **at least 1 s**, usually a bit over 3 s.
- Pacing differs a lot: 27.5 / 24.2 / 17.7 cuts per minute. All three presets are stored in `data/presets.json`; pick whichever rhythm you want.

## Install

```bash
git clone https://github.com/BUFFCHOU/kelip-edit.git ~/.claude/skills/kelip-edit
# Codex: clone into ~/.codex/skills/kelip-edit
```

The original timing scripts only use the Python standard library. You need to bring your own word-level timestamps (e.g. faster-whisper with `word_timestamps=True`). The skill's own documentation is written in Chinese.

## How to use

Once installed, just ask Claude Code, for example:
- "Cut this narration into a video, edited like 小Lin说"
- "The script isn't recorded yet — draft the edit plan and the asset list first"
- "How should this part be cut? The pacing feels flat"

It follows the workflow in `SKILL.md`:

```bash
S=~/.claude/skills/kelip-edit/scripts
# Not recorded yet: estimate a word timeline from the script and speaking pace
python3 $S/script_words.py script.md > words.json
# Plan anchored on words → exact frame numbers, cuts pulled into pauses, lead times added; writes plan.md for review
python3 $S/plan_timing.py plan.json --words words-cut.json --voice voice-cut.wav --script script.md --edl edl.json
# Compare against the reference creators: density, holds, transitions, pauses…
python3 $S/check_plan.py plan.resolved.json
```

## What's inside

| File | What it is |
|---|---|
| `SKILL.md` | Workflow, timing rules, sentence type → edit, asset summary, the three styles, things not to do |
| `references/timing.md` | Full timing rules and the evidence behind them |
| `references/content-to-edit.md` | How each creator edits each of the 27 sentence types (generated) |
| `references/assets.md` | What assets each sentence type gets, where they come from, how closely they match (generated) |
| `references/primitives.md` | The 108 editing primitives: how to spot them, usage per creator, Remotion / HyperFrames hints (generated) |
| `references/styles.md` | All style parameters of the three creators (generated) |
| `references/visual-style.md` | Which look to follow, plus several looks used in finished videos and their pitfalls |
| `references/implement.md` | Wiring the plan into Remotion / HyperFrames; speed-up and sound effects |
| `references/plan-format.md` | Formats of `plan.json` / `plan.resolved.json` / `plan.md` / `assets-todo.md` |
| `references/assets-howto.md`, `motionface.md` | How to find or make assets; how to use motion references |
| `scripts/` | `plan_timing.py` (anchor word → frame), `check_plan.py` (compare with the reference creators), `script_words.py` (estimate timing before recording) |
| `data/` | Parameters of the three creators; primitive ID → Chinese name |

## Good to know

- **All labels are model-generated**; see the end of `references/upstream.md` for how far to trust them. The three creators are all Chinese knowledge / tech channels, so other genres may behave differently.
- **The repo contains no video, frames or full transcripts of the three creators** — only aggregate statistics and rules. The raw labelling data is not published.
- The three creators are named only as subjects of the analysis. This project is not affiliated with them and has not been endorsed by them.
- Be careful when quoting other people's footage: playing whole clips, showing large frames back to back or screenshot walls can get a video throttled for "copying others' material" (the author's own episode was throttled for exactly this). When talking about someone else's video, prefer redrawing it by hand.
- The `kelip` preset is the author's own channel default (小Lin说's pacing + a small round host window most of the time); swap in your own channel's habits.

## Author

可lip (Douyin / WeChat: 可lip说AI). The episode about this skill was itself edited with it.

## License

[MIT](LICENSE)
