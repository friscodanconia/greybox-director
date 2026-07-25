---
name: greybox-director
description: Direct AI video with Blender greybox blockouts instead of prompt text — choreograph timing, spatial blocking, crowd reactions, and camera language in a scripted 3D scene, then transfer the motion to a video model (Seedance 2.0 reference-to-video). Use when a video shot needs PRECISE choreography (action scenes, chases, near-misses, camera moves, timed beats, reacting crowds), when prompt-only generations keep ignoring timing/spatial direction, when the user gives a scene description or a reference-video URL to turn into a choreographed shot, or when the user mentions blockout, greybox, previz, motion reference, "Blender + video model", or the Reid Hannaford workflow.
---

# Greybox Director

Direct, don't describe. Choreograph the shot in Blender with colored boxes, render a grey
reference clip, restyle its frame 0 into a photoreal start frame, feed BOTH to Seedance 2.0
reference-to-video. The model keeps your choreography and invents reality on top.

**Read `references/playbook.md` for the full playbook** (craft rules, model matrix, costs).
Working example scripts are in `scripts/` (a 14s car-chase blockout, generation, QA, audio).

## Entry modes (scene in -> finished video out)

- **Scene mode** (a scene described in words): compile the brief into a SCENE spec FIRST —
  read `references/scene-spec.md` and follow its compile checklist. Get the spec approved,
  then write the Blender script on top of `scripts/blockout_lib.py` (scene_setup, box, Path,
  Ratchet, blend_rigs, shake, check_support, render — do not re-derive these).
- **Reference mode** (a public video URL or local file): run
  `scripts/analyze_reference.py <url> <outdir>` to extract a beat sheet
  (beats/camera/impact_moments JSON via Gemini video analysis), map it into the SCENE spec
  per scene-spec.md, disclose what is reconstruction vs. tracking, then proceed as scene mode.
- Both modes then follow the pipeline below (restyle frame 0 -> Seedance R2V -> QA -> master).
- `check_support()` is a HARD gate: never render a blockout whose subject stands on air
  outside declared airborne windows.
- **Multi-shot coverage** (proven 2026-07-25, 8-cut moto-jump recreation): multi-camera =
  separate SHOTS over event windows (replays re-show a beat from a second camera; slow-mo =
  render the window at 48fps, assemble at 24; bullet-time = orbit rig around the subject).
  fal REJECTS reference videos under 2.0s — pad short windows, trim in the edit. Seedance
  stretches short refs to the requested duration — restore pace with setpts/atempo. Cross-shot
  world continuity: restyle every shot's start frame with the SAME approved world still AND an
  approved neighboring-shot still as a third reference; single-anchor restyles drift props and
  invent geometry. Within-shot decal/number drift still happens — helmets attract real-brand
  marks; check frames for them.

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
7. **Support check:** the model copies reference DEFECTS as faithfully as intent — a hero
   animated 2m past a roof edge air-walked in the final (Falcon Dive, 2026-07-25). Gate every
   blockout with `check_support()` before rendering; declare airborne windows explicitly.
8. **Skyline below the course:** for rooftop shots, flanking buildings must sit BELOW the
   course roofline or roofs read as streets and the hero reads as floating (cost 4 iterations).
9. **QA the spectacle, not just the checklist:** a shot can hit every keyframed beat on time
   and still land flat. If the brief promises thrill, the spec needs at least one
   comfort-violating beat (near-miss AT the lens, whip, real speed change), and the QA judge
   must be asked affect questions ("is this thrilling to a phone viewer?"), not only beat
   presence. Fast-tier Seedance renders humans CG-ish — set that expectation before showing
   a prototype.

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
