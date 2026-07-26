# The Blockout Playbook

**Direct AI video with Blender greyboxes instead of describing it with prompts.**

Text prompts can *describe* a shot; a blockout *directs* one. You choreograph the scene in
Blender with basic colored boxes — timing, spatial blocking, camera language — render it as a
grey reference clip, and feed it to a video model together with one photoreal "start frame."
The model keeps your choreography and invents the reality on top.

Proven end-to-end on a 14s night-market car chase (July 2026): dodge, handcart near-miss, and
a drift turn all landed **at the exact timestamps choreographed in Blender**, with a crowd that
scatters on cue. None of that is achievable with prompt text alone.

---

## 1. Why this beats prompting

| Prompting a shot | Directing with a blockout |
|---|---|
| "The car swerves around a cart" — model picks when, where, how | The swerve happens at 5.6s, missing the cart by 1.2m, because that's what the reference shows |
| One camera move per shot, described in words | Any camera path you can keyframe: swoop, trail, whip, offset — transferred as motion |
| Iteration = re-roll the dice ($) | Iteration = move waypoints in Python (free), re-render greybox in ~2 min |
| Crowd reactions "people scatter" get ignored | Reaction *choreography* (boxes that dive aside) gets followed |
| Physics/timing drift | Timing is pinned to the reference clip's frames |

The failure modes that remain (wheel morphing, fine-texture melt in fast pans) are **model-tier
quality issues**, not directing issues — they improve with the model's full tier and future models.

## 2. The pipeline

```
shot spec (one page)
   └─> Blender blockout, fully scripted (blender -b -P blockout.py)
         └─> greybox reference clip  (PNG seq -> ffmpeg H.264)
         └─> frame 0 still
                └─> image model restyles frame 0 -> photoreal START FRAME
                      └─> video model: reference-to-video(@Image1 + @Video1 + prompt)
                            └─> QA judge (actual video input) + human frame arbitration
                                  └─> audio loudness master (-14 LUFS) -> deliverable
```

**The frame-0 trick** (improvement over the original workflow): don't hand-compose the start
frame in Midjourney. Restyle the blockout's own first frame with an image model
("re-render this greybox as photoreal, EXACT same camera and object placement, red box = X,
grey boxes = Y..."). Image and motion reference are then spatially locked by construction.

## 3. Blockout craft rules (each one paid for)

1. **Color-code roles, then map them in the prompt.** Red box = hero car, orange = handcart,
   blue = pedestrians. The video model maps colors to objects *only if the prompt names the
   mapping* ("the small blue boxes are pedestrians and vendors").
2. **Reactions are choreography, not adjectives.** "People scatter" in a prompt does little.
   Blue boxes that *actually dash aside* as the hero approaches (ratcheting displacement,
   never un-flinching) produce a crowd that reacts on cue. Give idle objects a small sway so
   they read as alive in the reference.
3. **Populate the END of the shot.** The model cannot invent spatial structure the greybox
   doesn't have. An empty exit street renders as a void. Line the turn/exit with boxes —
   they became parked auto-rickshaws and storefronts.
4. **Camera collision-check at greybox stage.** A trailing camera swings OUTSIDE through turns;
   with a lateral offset it will clip corner geometry. Scrub the greybox frames before spending.
   Ease camera offsets to zero through turns.
5. **One continuous shot per reference.** No cuts inside the clip. 3–8s is the sweet spot per
   the model docs; 14s worked with strong, readable choreography.
6. **Camera grammar that transfers:** trailing follow + handheld shake (bake as sum-of-sines
   on location — don't rely on fcurve noise modifiers), slow swoops, lateral offsets for 3/4
   views. Wide-ish lens (26mm) + elevation reads more cinematic than a flat rear follow.
7. **Strong silhouettes, readable depth.** The model needs to *read* the motion — and 2026
   testing (ByteDance's own blockout docs + our probes) says it reads depth/occlusion better
   than color. Upgraded default: EEVEE (headless-safe on macOS Metal) + 1k Poly Haven HDRI +
   AO + a DEPTH pass exported as an extra conditioning clip. Workbench (studio light,
   object-color, night-dark sky) stays the fast fallback and for color-role mapping.
8. **Blender headless specifics (5.x):** `blender -b -P script.py`; `Action.fcurves` is gone
   (slotted actions) — bake procedural motion into keyframes via
   `bpy_extras.anim_utils.action_ensure_channelbag_for_slot`; EEVEE id `'BLENDER_EEVEE'`;
   FFmpeg output was NOT removed but `media_type` must be set before `file_format` — PNG seq
   -> ffmpeg (`-g 2*fps -keyint_min fps -sc_threshold 0 -movflags +faststart`) remains the
   robust pattern.

## 4. Prompt pattern (reference-to-video)

Keep it lean; the reference carries the shot. Structure:

```
Follow the camera movement, speed, timing, and spatial choreography of @Video1 exactly.
The look, scene, and [hero] come from @Image1: [one-line hero description].
In @Video1: the red box is [hero]; the orange box is [prop + its beat];
the small blue boxes are [people + how they react].
[The one or two story beats, in order.]
[Camera line: "Handheld pursuit camera from @Video1, starting elevated and swooping low."]
Sound: [the full soundscape you want — crowd, engine, horns, screech].
Respect motion from reference: reinterpret texture and color. [2-3 style words].
```

Rules: no negative prompts; one idea per beat; describe *changes and motion*, not what's
already visible in the start frame; ask for the soundscape explicitly or you'll get a thin bed.

## 5. Model compatibility

| Model | Mechanism | Status |
|---|---|---|
| **Seedance 2.0** (`bytedance/seedance-2.0/reference-to-video` on fal) | Native multimodal reference: up to 12 inputs, `@Image1`/`@Video1` syntax, native audio gen | **Proven with this playbook.** Prototype on `/fast` (720p), final on full (1080p, `bitrate_mode: high`). 4–15s. **Split references per concern**: camera-clean pass + motion-readable pass + start frame, prompt declares what each contributes |
| **Gemini Omni Flash** (Google, API since Jun 30 2026) | Any-to-any on the new Interactions API (`POST /v1beta/interactions`, typed input blocks; `generateContent` is rejected) | **Kill-tested 2026-07-03: FAILS for motion transfer — confirmed model-side.** Video input silently dropped when output is video (zero video tokens in `usage.input_tokens_by_modality`), billed as plain i2v. Start-frame conditioning works. Re-test on later releases; ALWAYS verify ingestion via usage modalities |
| Kling 3.0 (Motion Control) | Character-motion retarget: still image + reference video | **Wrong tool for blockouts** — transfers subject body motion only; camera grammar is lost (framing comes from the still). $0.126–0.168/s if a character-only shot ever needs it |
| Veo 3.1 | Reference images + first/last frame; no motion-reference video | Blockout as previz + start-frame conditioning |
| Wan 2.2 VACE (depth/pose) | Structural conditioning from input video | **Kill-tested 2026-07-26: FAILS for greybox** — keeps box silhouettes literally (textured cuboids); cannot semantically reinterpret boxes as subjects. Valid for restyling REAL footage ($0.10/s @720p on fal) |
| Wan 2.2 Animate / Viggle | Character retarget (open weights / hosted) | Same limitation as Kling MC — character-only, no camera transfer |
| Runway (Gen-4 family) | Video-to-video restyle | Untested here, worth a kill-test |
| Luma Ray (Modify Video) | Restyle footage keeping motion | Untested; candidate for real-footage restyle only |

Bottom line: **native video-reference is Seedance's differentiator today.** References GUIDE,
they don't LOCK — and structural conditioners (depth/pose/VACE) transfer structure, not
semantics. The box→subject semantic mapping is the core magic; only Seedance-class reference
models do it.

**Seedance 2.5 (staged enterprise rollout since 2026-07-21; NOT on fal as of 2026-07-26,
pricing TBD and expected to carry a premium):** announced specs are 30s single-shot, 50
reference inputs, native blockout input, region editing, 4K. **Seedance 2.0 remains the
workhorse — don't plan around 2.5.** When/if it becomes price-competitive on fal: re-run the
split-reference protocol (the 15.1s combined-input cap is a 2.0 constraint), use region
edits for revisions. Community-proven 2.0 techniques to reuse (JP Blender-MCP scene, X
sweep 2026-07-26): still-frame references from beginning/middle/end of the blockout
alongside the video; a multi-panel depth storyboard as an ordered spatial keyframe
reference; reference-type comparisons confirm v2v references beat text prompts outright —
keep directing with blockouts. **Beat-anchor stills — PROVEN 2026-07-26 (arena-flip A/B):**
2-3 blockout frames as extra image refs at critical beats, prompt-declared as must-hit
keyframes, steered the apex composition (stands-filled backdrop) at zero extra generation
cost. Adopt as default on every R2V call. (X search for 2.0 tips is ~95% prompt-dumps/platform ads —
low signal.)

## 6. QA gates (the agent is deaf and blind)

- **Judge on actual video input** (Gemini Files API + inline mp4) — frame strips are
  structurally blind to temporal defects.
- **Verify the verifier.** Our flash-tier judge swung ±2 points on identical content and
  ranked a visibly better render below a worse one. Extract frames at the choreography beats
  and arbitrate with your own eyes before re-rolling on a judge's word.
- **Max 2 takes per tier, then re-design the shot** — don't brute-force with re-rolls.
- **Audio: measure, don't assume.** Video models master quiet (~-23 LUFS). Loudness-normalize
  deliverables to -14 LUFS (two-pass `loudnorm`, video stream copied) or the mix "has no sound"
  on phones.

## 7. Cost & time profile (this build)

- Blender blockout: free, ~2 min render per iteration (336 frames, 720p Workbench)
- Start frame: ~$0.10–0.25 per candidate (Gemini 3 Pro Image)
- Seedance fast 720p 14s prototype: ~$2–3 · full 1080p 14s final: ~$8–12
- Wall-clock per full cycle (blockout edit → final): ~30 min, most of it generation wait
- **Preflight a $0 auth probe and check balance vs batch cost first** — a mid-batch balance
  lock cost us the final render on the first attempt.

## 8. Tooling upgrades (2026-07 research sweep)

Adopted into the workflow; details + sources live here so they don't get relearned.

1. **Split references per concern** — Seedance accepts up to 12 reference inputs. Send the
   camera-clean pass as @Video1 (EEVEE clay), a high-contrast motion pass as @Video2
   (Workbench role colors), and the start frame; the prompt names what each reference
   contributes. **HARD LIMIT (kill-tested 2026-07-26, fal 422 "Combined video duration must
   not exceed 15.1s"): two full-length passes only fit shots ≤7.5s.** For 8-15s shots send
   ONE reference — the clay pass, roles described positionally in the prompt.
   **Outcome note (2026-07-26 A/B, 14s arena-flip, fast tier): clay-only ref scored
   PARITY-OR-WORSE vs the Workbench color ref — weaker exit-camera fidelity and emptier
   apex backdrop. Workbench color stays the default single reference for 8-15s shots;
   the EEVEE clay lane is for ≤7.5s split-ref shots and depth-pass export.**
2. **EEVEE blockout lane** — EEVEE renders headless on macOS Metal; 1k HDRI from the Poly
   Haven API (free, CC0, no key: `api.polyhaven.com/assets`), AO on, Depth pass exported via
   View Layer. Better conditioning signal than flat Workbench. Render passes renamed in 5.0
   (`'Z'` -> `'Depth'`, `'IndexMA'` -> `'Material Index'`).
3. **Camera-shot library** — Blender's bundled `add_camera_rigs` extension: enable in the
   startup template (`bpy.ops.preferences.addon_enable(module='add_camera_rigs')`), then
   drive dolly/crane/orbit rig bones procedurally. Moves stored as named templates keyed to
   SCENE camera phases. (Commercial alternative: Cinepack, 120+ pre-animated moves.)
4. **Procedural crowds** — `People Going Places` (free GN add-on): fill walk areas with
   animated walkers via plain modifier inputs, bake headless. Dependency-free alternative: a
   ~50-line boids loop baked to keyframes (deterministic beats both for support checks).
5. **Region edits for look-only revisions** — once a take's choreography is right, revise
   look/wardrobe with region-level edits instead of re-generating the shot.
6. **CC0 stand-ins** — Quaternius characters/vehicles (glTF) when a bare box's silhouette
   isn't readable enough; keep the color-role mapping either way.

## 9. Reference implementation

`~/Code/blockout-chase` — `scripts/blockout_v2.py` (parametric blockout: waypoints,
scatter-pedestrians, camera rig), `scripts/gen_video.py` (Seedance reference-to-video),
`scripts/qa_judge.py` (video-input judge), `scripts/master_audio.sh` (loudness master),
`docs/shot-spec.md` (the one-page spec pattern).
