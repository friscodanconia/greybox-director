---
name: greybox-director
description: Direct AI video with Blender greybox blockouts instead of prompt text — choreograph timing, spatial blocking, crowd reactions, and camera language in a scripted 3D scene, then transfer the motion to a video model (Seedance 2.0 reference-to-video). Use when a video shot needs PRECISE choreography (action scenes, chases, near-misses, camera moves, timed beats, reacting crowds), when prompt-only generations keep ignoring timing/spatial direction, or when the user mentions blockout, greybox, previz, motion reference, "Blender + video model", or the Reid Hannaford workflow. Proven end-to-end July 2026 (14s night-market car chase).
---

# Greybox Director

Direct, don't describe. Choreograph the shot in Blender with colored boxes, render a grey
reference clip, restyle its frame 0 into a photoreal start frame, feed BOTH to Seedance 2.0
reference-to-video. The model keeps your choreography and invents reality on top.

**Read `references/playbook.md` for the full playbook** (craft rules, model matrix, costs).
Reference implementations: `~/Code/blockout-chase/scripts/` (car chase) and
`~/Code/falcon-dive/scripts/` (rooftop parkour: blockout, restyle, gen, blind+declared judge).

## Entry modes (scene in -> finished video out)

- **Scene mode** (user describes a scene in words): compile the brief into a SCENE spec
  FIRST — read `references/scene-spec.md` and follow its compile checklist. Get the spec
  approved, then write the Blender script on top of `scripts/blockout_lib.py` (scene_setup,
  box, Path, Ratchet, blend_rigs, shake, check_support, render — do not re-derive these).
- **Reference mode** (user gives a public video URL or file): run
  `scripts/analyze_reference.py <url> <outdir>` to extract a beat sheet
  (beats/camera/impact_moments JSON via Gemini video analysis), map it into the SCENE spec
  per scene-spec.md, disclose what is reconstruction vs. tracking, then proceed as scene mode.
- Both modes then follow the pipeline below (restyle frame 0 -> Seedance R2V -> QA -> master).
- `check_support()` is a HARD gate: never render a blockout whose subject stands on air
  outside declared airborne windows.
- **Multi-shot coverage** (Record Jump 2026-07-25): multi-camera = separate SHOTS over event
  windows (replays re-show a beat from a second camera; slow-mo = render the window at 48fps,
  assemble at 24). fal REJECTS reference videos under 2.0s — pad short windows, trim in the
  edit. Seedance stretches short refs to the requested duration — restore pace with
  setpts/atempo, or expect floaty motion. Cross-shot world continuity: restyle every shot's
  start frame with the SAME approved world still AND an approved neighboring-shot still as a
  third reference; single-anchor restyles drift props and invent geometry (a landing moved
  off its mound). Within-shot decal/number drift still happens — helmets attract real-brand
  marks; check for them. Music bed: audio-mix-playbook flow, SFX on top, bed ~6-10 dB under
  program, Gemini ear-check before showing.

## Pre-flight (do these BEFORE building)

1. Run the **media-preflight** skill (taste lock, gotchas, verify-before-show).
2. $0 fal auth probe + balance-vs-batch-cost estimate — a balance lock mid-batch stalls silently.
3. Lock with the user: concept, duration (4–15s per generation; ~14s max useful single shot),
   orientation(s) — vertical is a different composition, not a crop.

## Pipeline

```
shot spec -> scripted Blender blockout -> greybox clip + frame0
  -> image model restyles frame0 = START FRAME (spatially locked by construction)
  -> Seedance reference-to-video (@Image1 + @Video1 [+ @Video2...]), /fast prototype -> full-tier final
  -> QA: video-input judge + HUMAN frame arbitration -> loudnorm -14 LUFS -> deliver
```

- Blender headless: `/Applications/Blender.app/Contents/MacOS/Blender -b -P blockout.py`
- Blender 5.x: `Action.fcurves` is GONE (slotted actions — use
  `bpy_extras.anim_utils.action_ensure_channelbag_for_slot`); bake procedural motion into
  keyframes. EEVEE engine id is now `'BLENDER_EEVEE'` (was `_EEVEE_NEXT`). FFmpeg output was
  NOT removed, but `ImageFormatSettings.media_type` must be set before `file_format`;
  PNG seq -> ffmpeg stays the safest pattern (`-g 2*fps -keyint_min fps -sc_threshold 0
  -movflags +faststart`). EEVEE renders headless fine on macOS (Metal backend).
- **Blockout signal upgrade (2026-07 research, see playbook §9):** EEVEE + 1k Poly Haven HDRI
  + AO + an exported DEPTH pass beats flat Workbench as conditioning signal; models read
  depth/occlusion better than color. Workbench stays the fast fallback.
- **Split references per concern (Seedance takes up to 12 inputs):** send a camera-clean
  pass (EEVEE clay) AND a motion-readable pass (Workbench colors) as separate @Videos, plus
  the start frame, with the prompt declaring what each reference contributes (camera /
  blocking / timing / look). **HARD LIMIT (kill-tested 2026-07-26, fal 422): combined input
  video duration must be ≤15.1s** — so two full-length passes only work for shots ≤7.5s.
  For 8-15s shots, send ONE reference: the Workbench color pass (A/B 2026-07-26: color
  beat clay on exit-camera fidelity; EEVEE clay reserved for ≤7.5s split-ref shots and
  depth export), role mapping spelled out in the prompt.
- **Camera rigs & crowds:** Blender's bundled `add_camera_rigs` extension works headless
  (enable in startup template, drive bones procedurally) — build the shot library on it.
  Crowds: `People Going Places` (free GN add-on) fills walk areas from plain modifier params,
  bakeable headless; a ~50-line boids loop is the dependency-free alternative.
- Start frame: top image tier (gemini-3-pro-image), prompt = "re-render this greybox as
  photoreal, EXACT same camera and placement" + role mapping + anti-diptych clause + no real
  brands/likenesses. For look-only revisions later, use REGION edits on a good take instead
  of re-generating the shot.
- **Beat-anchor stills (proven 2026-07-26, arena-flip A/B):** add 2-3 blockout frames as
  extra image refs (@Image2/@Image3) at the shot's critical beats (apex, touchdown), with
  the prompt declaring each a keyframe the shot MUST pass through (and what the backdrop
  should contain). Zero extra generation cost; measurably steers composition at those
  beats (fixed an empty-sky apex). Script: `gen_video_stills.py` in greybox-reel-rebuild.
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
7. **Support check (Falcon Dive 2026-07-25):** the model copies reference DEFECTS as
   faithfully as intent — a hero animated 2m past a roof edge air-walked in the final.
   Verify per-phase that the subject has geometry under it outside declared airborne beats.
8. **Skyline below the course:** for rooftop shots, flanking buildings must sit BELOW the
   course roofline or roofs read as streets and the hero reads as floating (cost 4 iterations).
9. **QA the spectacle, not just the checklist:** beats-on-time passed while the human called
   the result "meh." If the brief says thrilling, the shot needs at least one comfort-violating
   beat (near-miss AT the lens, whip, real speed change), and the judge must be asked affect
   questions ("is this thrilling to a phone viewer?"), not only beat presence. Fast-tier
   Seedance renders humans CG-ish — say so before showing a prototype; never pre-narrate an
   artifact as stunning.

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
  verifier**: the judge swings ±2 points on identical content; extract frames at the beat
  timestamps and arbitrate yourself before re-rolling.
- Max 2 takes per tier, then re-design the shot instead of rolling a third.
- Video models master audio at ~-23 LUFS — ALWAYS loudnorm the deliverable to -14 LUFS
  (two-pass, `-c:v copy`) or it reads as "no sound" on phones.

## Model notes

Native motion-reference video = **Seedance 2.0 only** (proven; ByteDance now officially
documents the blockout/"white model" workflow). References GUIDE, they don't LOCK — declare
in the prompt exactly what each reference contributes. **Gemini Omni Flash**
kill-tested 2026-07-03: FAILS — on its Interactions API (`POST /v1beta/interactions`; rejects
`generateContent`), video input works for understanding (text out) but is **silently dropped**
when output modality is video; you get billed for plain i2v. Detection: check
`usage.input_tokens_by_modality` for video tokens — request "success" proves nothing.
Re-test on later Omni releases. Veo 3.1 / Kling 3.0 take reference IMAGES only — blockout
still supplies previz + a spatially-true start frame. **Wan 2.2 VACE (depth) kill-tested
2026-07-26: FAILS for greybox** — depth conditioning preserves box silhouettes literally
(textured cuboids at the apex, $1.50 tuition); it cannot semantically reinterpret boxes as
subjects. VACE/Luma-Modify remain valid for restyling REAL footage. Kling Motion Control /
Wan Animate / Viggle are CHARACTER-motion retarget (still image + motion video): they lose
your camera grammar — wrong tool for blockout shots. Runway v2v untested. There is no "Veo 3.5".
