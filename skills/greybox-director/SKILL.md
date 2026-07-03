---
name: greybox-director
description: Direct AI video with Blender greybox blockouts instead of prompt text — choreograph timing, spatial blocking, crowd reactions, and camera language in a scripted 3D scene, then transfer the motion to a video model (Seedance 2.0 reference-to-video). Use when a video shot needs PRECISE choreography (action scenes, chases, near-misses, camera moves, timed beats, reacting crowds), when prompt-only generations keep ignoring timing/spatial direction, or when the user mentions blockout, greybox, previz, motion reference, or "Blender + video model".
---

# Greybox Director

Direct, don't describe. Choreograph the shot in Blender with colored boxes, render a grey
reference clip, restyle its frame 0 into a photoreal start frame, feed BOTH to Seedance 2.0
reference-to-video. The model keeps your choreography and invents reality on top.

**Read `references/playbook.md` for the full playbook** (craft rules, model matrix, costs).
Working example scripts are in `scripts/` (a 14s car-chase blockout, generation, QA, audio).

## Requirements

- Blender 4.x/5.x (free) and ffmpeg (free) — no keys needed for the blockout
- `FAL_KEY` (fal.ai) for Seedance 2.0 generation; `GEMINI_API_KEY` for the start-frame
  restyle and video QA judge. Export them or put them in the project's `.env`.
  ~$2-3 per 720p fast prototype, ~$8-12 per 1080p 14s final.

## Pre-flight (do these BEFORE building)

1. $0 provider auth probe + balance-vs-batch-cost estimate — a balance lock mid-batch stalls
   silently.
2. Lock with the user: concept, duration (4–15s per generation; ~14s max useful single shot),
   orientation(s) — vertical is a different composition, not a crop.

## Pipeline

```
shot spec -> scripted Blender blockout -> greybox clip + frame0
  -> image model restyles frame0 = START FRAME (spatially locked by construction)
  -> Seedance reference-to-video (@Image1 + @Video1), /fast prototype -> full-tier final
  -> QA: video-input judge + HUMAN frame arbitration -> loudnorm -14 LUFS -> deliver
```

- Blender headless: `blender -b -P scripts/blockout_example.py`
- Blender 5.x: NO video encoder (render PNG seq, assemble with ffmpeg
  `-g 2*fps -keyint_min fps -sc_threshold 0 -movflags +faststart`); `Action.fcurves` is GONE —
  bake procedural motion (e.g. sum-of-sines camera shake) directly into keyframes.
- Workbench engine, object-color shading, studio light, dark plain sky, 1280x720@24fps.
- Start frame: top image tier (e.g. `gemini-3-pro-image`), prompt = "re-render this greybox as
  photoreal, EXACT same camera and placement" + role mapping + "one unbroken frame, not a
  diptych/collage" + no real brands/likenesses.
- Seedance: fal `bytedance/seedance-2.0/reference-to-video` (+`/fast`), `image_urls` +
  `video_urls`, `bitrate_mode: "high"`, `generate_audio: true`.

## Craft rules (each one paid for — details in playbook)

1. **Color-code roles + map them in the prompt** (red box = hero car, blue boxes = pedestrians).
   Unmapped colors are just boxes.
2. **Reactions are choreography, not adjectives** — boxes must actually dash aside (ratchet the
   displacement, never un-flinch); give idle objects a small sway.
3. **Populate the shot's EXIT** — the model can't invent structure the greybox lacks; empty
   turn/exit areas render as voids.
4. **Collision-check the camera in greybox frames before spending** — trailing cams swing
   OUTSIDE through turns; ease lateral offsets to zero in corners.
5. One continuous shot per reference clip; strong silhouettes; one readable idea per beat.
6. Camera grammar that transfers: trailing follow + baked handheld shake, swoops, lateral
   offset for 3/4 views, ~26mm. Flat rear-follow reads cheap.

## Prompt pattern

```
Follow the camera movement, speed, timing, and spatial choreography of @Video1 exactly.
The look, scene, and [hero] come from @Image1: [one line].
In @Video1: the red box is [hero]; the blue boxes are [people + how they react]; ...
[Story beats in order.] [One camera line.]
Sound: [explicit full soundscape — or you get a thin bed].
Respect motion from reference: reinterpret texture and color. [2-3 style words].
```

No negative prompts. Describe what CHANGES, not what the start frame already shows.

## QA + delivery (the agent is deaf and blind)

- Judge MUST receive actual video (Gemini Files API), never frame strips — but **verify the
  verifier**: judges swing ±2 points on identical content; extract frames at the beat
  timestamps and arbitrate yourself before re-rolling.
- Max 2 takes per tier, then re-design the shot instead of rolling a third.
- Video models master audio at ~-23 LUFS — ALWAYS loudnorm the deliverable to -14 LUFS
  (two-pass, `-c:v copy`) or it reads as "no sound" on phones.
- **Verify multimodal ingestion, not request success**: check the API's usage/token metadata
  to confirm each input modality was actually tokenized — some APIs silently drop inputs and
  bill anyway.

## Model notes (as of Jul 2026)

Native motion-reference video = **Seedance 2.0 only** among hosted models. Gemini Omni Flash
kill-tested 2026-07-03: its Interactions API accepts video input but silently drops it when
the output modality is video (Google's docs: video references "are not correctly processed by
the model at this time") — re-test on later releases. Veo 3.1 / Kling 3.0 take reference
IMAGES only — the blockout still supplies previz + a spatially-true start frame. Runway v2v
and Wan+VACE (depth pass from the same Blender scene) are the restyle/self-hosted control paths.
