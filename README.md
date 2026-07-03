# greybox-director

**Direct AI video with Blender greyboxes instead of describing it with prompts.**

Choreograph a shot in Blender with basic colored boxes (timing, spatial blocking, camera
language), render it as a grey reference clip, restyle its first frame into a photoreal
start image, and feed both to a video model that supports motion reference (Seedance 2.0).
The model keeps your choreography and invents the reality on top.

Proven end-to-end on a 14-second night-market car chase: a dodge, a handcart near-miss, and
a drift turn all landed at the exact timestamps keyframed in Blender, with a crowd that
scatters on cue.

## Install (Claude Code skill)

```
npx skills add friscodanconia/greybox-director -s greybox-director -a claude-code -y -g
```

Or copy `skills/greybox-director/` into `~/.claude/skills/`.

## What's inside

- `skills/greybox-director/SKILL.md` — the operational skill: pipeline, craft rules, prompt
  pattern, QA gates
- `skills/greybox-director/references/playbook.md` — the full playbook with the why, the
  model-compatibility matrix, costs, and complete runnable code in the appendix
- `skills/greybox-director/scripts/` — working example: scripted Blender blockout
  (car chase with reacting pedestrians and a swooping camera), Seedance generation, a
  video-input QA judge, and an audio-mastering step

## Requirements

Blender and ffmpeg are free and need no accounts. Generation needs your own keys:
`FAL_KEY` (fal.ai, for Seedance 2.0) and `GEMINI_API_KEY` (start-frame restyle + QA judge).
Export them or put them in your project's `.env`. Rough costs: ~$2-3 per 720p prototype,
~$8-12 per 1080p 14s final.

## Credit

Workflow popularized by Reid Hannaford (@reidhannaford). This repo adds the scripted-headless
implementation, the frame-0 restyle trick, reaction choreography, QA gates, and the
hard-won gotchas.

## License

MIT
