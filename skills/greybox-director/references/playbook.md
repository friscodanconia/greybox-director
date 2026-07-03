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
7. **Strong silhouettes, plain sky, Workbench shading.** The model needs to *read* the motion.
   Studio light, object-color shading, night-dark background worked.
8. **Blender headless specifics (5.x):** `blender -b -P script.py`; Workbench engine renders
   fast with no GPU fuss; **video encoding was removed in 5.x** — render PNG sequence and
   assemble with ffmpeg (`-g 2*fps -keyint_min fps -sc_threshold 0 -movflags +faststart`);
   `Action.fcurves` is gone (layered actions) — bake procedural motion into keyframes.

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
| **Seedance 2.0** (`bytedance/seedance-2.0/reference-to-video` on fal) | Native multimodal reference: up to 9 images + 3 videos + 3 audio, `@Image1`/`@Video1` syntax, native audio gen | **Proven with this playbook.** Prototype on `/fast` (720p), final on full (1080p, `bitrate_mode: high`). 4–15s |
| **Gemini Omni Flash** (Google, API since Jun 30 2026) | Any-to-any on the new Interactions API (`POST /v1beta/interactions`, typed input blocks; `generateContent` is rejected) | **Kill-tested 2026-07-03: FAILS for motion transfer — confirmed model-side.** Google's own docs state video references are "accepted by the API schema but are not correctly processed by the model at this time" (≤3s schema cap besides). Reproduced: 8s AND 3s clips, with/without `video_config.task: reference_to_video`, across TWO different API keys/projects — video input silently dropped every time (zero video tokens in `usage.input_tokens_by_modality`), billed as plain i2v. Same video ingests fine when output is text, proving the request shape is right. Start-frame conditioning works well. Re-test on later releases; ALWAYS verify ingestion via usage modalities, not request success |
| Kling 3.0 | No reference-video input (i2v + first/last frame only) | Blockout helps indirectly: restyled frame-0 as first frame, blockout as *your* previz for timing/duration choices |
| Veo 3.1 | Reference images + first/last frame; no motion-reference video | Same as Kling: previz + start-frame conditioning |
| Runway (Gen-4/Act-Two family) | Video-to-video restyle / performance transfer | Blockout as the v2v *source* is the natural fit — untested here, worth a kill-test |
| Wan 2.x + VACE (open weights) | Depth/pose/flow conditioning from an input video | Render the blockout's depth pass from Blender (free) — strongest control path for self-hosted |

Bottom line: **native video-reference is Seedance's differentiator today.** For every other
model the blockout still pays for itself as deterministic previz + a spatially-true start frame;
for v2v and control-net-style models it slots in directly as the conditioning input.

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

## 8. Requirements

Knowledge in this doc is tool-agnostic; running the pipeline needs:

| Piece | Tool | Cost / key |
|---|---|---|
| Blockout authoring + render | Blender 4.x/5.x, headless (`blender -b -P`) | Free, no key |
| Clip assembly, audio master | ffmpeg | Free, no key |
| Motion-transfer generation | Seedance 2.0 via fal.ai | **fal.ai API key**, ~$2-3 (720p fast) to ~$8-12 (1080p, 14s) per generation |
| Start-frame restyle | Any top-tier image model (we use Gemini `gemini-3-pro-image`) | **API key for chosen provider** |
| Video QA judge (optional but recommended) | Gemini with video input | Gemini API key |

## Appendix — reference implementation (complete, runnable)

### A. blockout_example.py — scripted Blender greybox (14s chase)

```python
"""v2 greybox blockout — 14s, reacting pedestrians, high-to-low 3/4 camera.
blender -b -P scripts/blockout_v2.py
Renders outputs/blockout/v2/{frame0.png, seq/} ; assemble with ffmpeg.
"""
import bpy
import math
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "outputs" / "blockout" / "v2"
OUT.mkdir(parents=True, exist_ok=True)

FPS = 24
DUR = 14.0
FRAMES = int(FPS * DUR)  # 336

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.fps = FPS
scene.frame_start = 1
scene.frame_end = FRAMES

# ---------- car path ----------
WAYPOINTS = [
    (-1.5, 0.0, -9.0),
    (0.0, 0.0, 0.0),
    (2.0, -0.4, 12.0),
    (3.5, -1.8, 22.0),   # dodge left
    (5.5, 1.8, 34.0),    # cut right, handcart near-miss at y=35
    (7.5, -1.4, 46.0),   # weave through scattering crowd at y~47
    (9.5, 0.2, 55.0),
    (11.5, 3.5, 63.0),   # begin hard right at the T
    (14.0, 16.0, 68.5),  # exit down the cross street
    (15.5, 26.0, 69.5),
]


def catmull(p0, p1, p2, p3, u):
    return 0.5 * ((2 * p1) + (-p0 + p2) * u + (2 * p0 - 5 * p1 + 4 * p2 - p3) * u * u
                  + (-p0 + 3 * p1 - 3 * p2 + p3) * u * u * u)


def path(t):
    t = max(0.0, min(DUR, t))
    for i in range(1, len(WAYPOINTS) - 2):
        t0, t1 = WAYPOINTS[i][0], WAYPOINTS[i + 1][0]
        if t0 <= t <= t1:
            u = (t - t0) / (t1 - t0)
            pts = [WAYPOINTS[i - 1], WAYPOINTS[i], WAYPOINTS[i + 1], WAYPOINTS[i + 2]]
            return (catmull(*[p[1] for p in pts], u), catmull(*[p[2] for p in pts], u))
    return WAYPOINTS[-2][1], WAYPOINTS[-2][2]


def heading(t):
    x0, y0 = path(t - 0.05)
    x1, y1 = path(t + 0.05)
    return math.atan2(x1 - x0, y1 - y0)


def smooth(u):
    u = max(0.0, min(1.0, u))
    return u * u * (3 - 2 * u)


def box(name, size, loc, color, rot_z=0.0):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    o = bpy.context.object
    o.name = name
    o.scale = (size[0] / 2, size[1] / 2, size[2] / 2)
    o.rotation_euler = (0, 0, rot_z)
    o.color = (*color, 1.0)
    return o


# ---------- environment ----------
box("ground", (60, 170, 0.2), (0, 40, -0.1), (0.18, 0.18, 0.19))
box("cross_ground", (75, 13, 0.21), (7.5, 68, -0.1), (0.18, 0.18, 0.19))

random.seed(11)
grey = lambda: (lambda v: (v, v, v))(random.uniform(0.35, 0.6))
for side in (-1, 1):
    y = 2.0
    while y < 58.0:
        d = random.uniform(1.8, 3.2)
        w = random.uniform(2.5, 4.0)
        h = random.uniform(2.2, 3.6)
        x = side * (4.5 + d / 2 + random.uniform(0, 1.0))
        box(f"stall_{side}_{int(y)}", (d, w, h), (x, y, h / 2), grey())
        if random.random() < 0.25:
            box(f"jut_{side}_{int(y)}", (random.uniform(0.8, 1.4), 1.5, 1.2),
                (side * 3.6, y, 0.6), grey())
        y += w + random.uniform(0.6, 1.6)
# overhead banners for depth
for by in (12, 28, 44):
    box(f"banner_{by}", (8.5, 0.25, 0.5), (0, by, 4.3), (0.55, 0.55, 0.55))
# T-intersection walls
box("t_wall", (90, 3, 7), (15, 76, 3.5), (0.4, 0.4, 0.42))
for bx in range(-16, 44, 5):
    if -11 < bx < 7:
        continue  # wide mouth: the trailing camera swings outside through the turn
    h = random.uniform(3.0, 5.5)
    box(f"cross_near_{bx}", (4, 3, h), (bx, 61.0, h / 2), grey())
for bx in range(8, 44, 4):
    h = random.uniform(2.0, 3.5)
    box(f"cross_far_{bx}", (3, 2.5, h), (bx, 73.0, h / 2), grey())

# ---------- hero car ----------
car = box("car", (1.8, 4.4, 1.2), (0, 0, 0.7), (0.85, 0.08, 0.06))
cabin = box("cabin", (1.6, 2.0, 0.7), (0, -0.3, 1.6), (0.65, 0.05, 0.05))
cabin.parent = car
cabin.location = (0, -0.1, 0.85)
cabin.scale = (0.8, 2.0 / 4.4, 0.7 / 1.2)

# ---------- handcart + pusher ----------
cart = box("cart", (1.0, 1.8, 1.5), (5.0, 35.0, 0.75), (0.95, 0.55, 0.05))
PED_SIZE = (0.55, 0.55, 1.75)
BLUE = (0.2, 0.4, 0.9)
pusher = box("pusher", PED_SIZE, (6.4, 35.0, 0.875), BLUE)

# ---------- pedestrians: (idle_x, idle_y, scatter_dir, dash) ----------
PEDS = [
    (-3.3, 10.0, -1, 1.6), (3.3, 16.0, 1, 1.6), (-3.4, 24.0, -1, 1.6),
    (3.4, 33.0, 1, 1.6), (-3.3, 41.0, -1, 1.6), (3.2, 50.0, 1, 1.6),
    (5.5, 61.5, 1, 2.0), (-5.0, 62.0, -1, 1.6),          # corner bystanders
    (-1.0, 47.0, -1, 2.6), (0.2, 47.5, 1, 2.6),          # crossing cluster
    (1.2, 46.5, 1, 2.6), (-0.4, 46.2, -1, 2.6),
]
ped_objs = [box(f"ped_{i}", PED_SIZE, (p[0], p[1], 0.875), BLUE) for i, p in enumerate(PEDS)]
panic_state = [0.0] * len(PEDS)

# ---------- camera ----------
bpy.ops.object.camera_add(location=(0, -11, 3.6))
cam = bpy.context.object
cam.data.lens = 26
scene.camera = cam
track = cam.constraints.new(type="TRACK_TO")
track.target = car
track.track_axis = "TRACK_NEGATIVE_Z"
track.up_axis = "UP_Y"

# ---------- animate ----------
for f in range(1, FRAMES + 1):
    t = (f - 1) / FPS
    cx_, cy_ = path(t)
    car.location = (cx_, cy_, 0.7)
    car.rotation_euler = (0, 0, -heading(t))
    car.keyframe_insert("location", frame=f)
    car.keyframe_insert("rotation_euler", frame=f)

    # handcart crosses right->left, t 4.2..6.9
    if t < 4.2:
        kx = 5.0
    elif t > 6.9:
        kx = -5.0
    else:
        kx = 5.0 - 10.0 * (t - 4.2) / 2.7
    cart.location = (kx, 35.0, 0.75)
    cart.keyframe_insert("location", frame=f)

    # pusher trails cart, recoils at the near-miss (t 5.2-5.8), then stays put
    if t < 5.2:
        pusher.location = (kx + 1.4, 35.0, 0.875)
    else:
        r = smooth((t - 5.2) / 0.6)
        pusher.location = (1.3, 35.0 + 1.3 * r, 0.875)
    pusher.keyframe_insert("location", frame=f)

    # pedestrians: idle sway, then ratcheting scatter as the car nears
    for i, (px, py, sdir, dash) in enumerate(PEDS):
        dist = math.hypot(cx_ - px, cy_ - py)
        approaching = (cy_ < py + 2.0) or dist < 8.0
        p_new = smooth((11.0 - dist) / 7.0) if approaching else 0.0
        panic_state[i] = max(panic_state[i], p_new)
        p = panic_state[i]
        sway = 0.06 * math.sin(1.5 * t + i * 1.3)
        o = ped_objs[i]
        o.location = (px + sdir * dash * p + sway, py + 0.4 * p, 0.875)
        o.rotation_euler = (0, 0, p * 0.35 * math.sin(11 * t + i))
        o.keyframe_insert("location", frame=f)
        o.keyframe_insert("rotation_euler", frame=f)

    # camera: trails 11m, 2m lateral offset (3/4 view), swoops 3.6 -> 2.0m
    td = t - 0.55
    hx, hy = path(td)
    hd = heading(td)
    shake = lambda ph: (0.10 * math.sin(2.1 * t + ph) + 0.06 * math.sin(5.3 * t + 2 * ph)
                        + 0.04 * math.sin(9.7 * t + 3 * ph))
    off = 2.0 * (1.0 - smooth((t - 9.5) / 2.5))  # tuck offset in through the turn
    ox = off * math.sin(hd - math.pi / 2)
    oy = off * math.cos(hd - math.pi / 2)
    cam.location = (hx - 11.0 * math.sin(hd) + ox + shake(0.0),
                    hy - 11.0 * math.cos(hd) + oy + shake(1.7),
                    3.6 - 1.6 * smooth(t / 4.0) + 0.6 * shake(3.9))
    cam.keyframe_insert("location", frame=f)

# ---------- render ----------
scene.render.engine = "BLENDER_WORKBENCH"
scene.display.shading.light = "STUDIO"
scene.display.shading.color_type = "OBJECT"
scene.display.shading.show_shadows = True
scene.display.render_aa = "8"
scene.render.resolution_x = 1280
scene.render.resolution_y = 720
scene.view_settings.view_transform = "Standard"
w = scene.world or bpy.data.worlds.new("World")
scene.world = w
w.use_nodes = False
w.color = (0.05, 0.05, 0.07)

scene.frame_set(1)
scene.render.image_settings.file_format = "PNG"
scene.render.filepath = str(OUT / "frame0.png")
bpy.ops.render.render(write_still=True)

seq = OUT / "seq"
seq.mkdir(exist_ok=True)
scene.render.filepath = str(seq / "f_")
bpy.ops.render.render(animation=True)
print("BLOCKOUT V2 DONE")
```

### B. gen_video.py — Seedance 2.0 reference-to-video via fal

```python
#!/usr/bin/env python3
"""Seedance 2.0 reference-to-video: start frame (@Image1) + blockout (@Video1).

Requires FAL_KEY (exported, or in ./.env) and `pip install fal-client`.
Edit PROMPT, IMG, and VID for your own shot.

Usage:
  python3 scripts/gen_video.py --fast   # prototype, 720p
  python3 scripts/gen_video.py --final  # full tier, 1080p
"""
import os
import sys
import urllib.request
from pathlib import Path

# Load ./.env if present; otherwise rely on exported environment variables.
if Path(".env").exists():
    for _l in Path(".env").read_text().splitlines():
        if "=" in _l and not _l.strip().startswith("#"):
            _k, _v = _l.split("=", 1)
            os.environ.setdefault(_k.strip(), _v.strip().strip('"').strip("'"))
if not os.environ.get("FAL_KEY"):
    sys.exit("FAL_KEY not set — export it or put it in ./.env")

import fal_client  # noqa: E402

FAST = "bytedance/seedance-2.0/fast/reference-to-video"
FULL = "bytedance/seedance-2.0/reference-to-video"

ROOT = Path(__file__).resolve().parent.parent
IMG = ROOT / "outputs" / "stills" / "start_frame.png"      # your restyled frame 0
VID = ROOT / "outputs" / "blockout" / "blockout.mp4"       # your greybox clip
DUR = "14"                                                 # 4-15 (seconds)

# Pattern: motion from @Video1, look from @Image1, color-role mapping, beats,
# one camera line, explicit soundscape, 2-3 style words. No negative prompts.
PROMPT = (
    "Follow the camera movement, speed, timing, and spatial choreography of @Video1 exactly. "
    "The look, scene, and car come from @Image1: a weathered red 1970s rally coupe, white stripe, "
    "door number 42, tearing through a narrow Indian night market. In @Video1: the red box is the "
    "coupe; the orange box is a vendor's wooden handcart that crosses the street for a near-miss; "
    "the small blue boxes are pedestrians and vendors — they panic, flinch, scatter and leap aside "
    "as the car roars past. The car takes the hard right turn at the T-intersection and speeds "
    "away. Handheld pursuit camera from @Video1, starting elevated and swooping low. Sound: dense "
    "market crowd chatter and shouts, distant horns, thundering engine echoing off buildings, tire "
    "screech on the turn. Respect motion from reference: reinterpret texture and color. Gritty, "
    "cinematic, neon night."
)

mode = sys.argv[1] if len(sys.argv) > 1 else "--fast"
model = FAST if mode == "--fast" else FULL
tier = "fast" if mode == "--fast" else "full"
res = "720p" if mode == "--fast" else "1080p"
out = ROOT / "outputs" / "motion" / f"chase_{tier}.mp4"
out.parent.mkdir(parents=True, exist_ok=True)
if out.exists():
    sys.exit(f"{out.name} exists — delete to re-roll (max 2 takes, then re-design)")

print(f"[{tier}] uploading refs ...")
img = fal_client.upload_file(str(IMG))
vid = fal_client.upload_file(str(VID))

print(f"[{tier}] {model} {res} {DUR}s ...")
res_json = fal_client.subscribe(model, arguments={
    "prompt": PROMPT,
    "image_urls": [img],
    "video_urls": [vid],
    "resolution": res,
    "duration": DUR,
    "aspect_ratio": "16:9",
    "generate_audio": True,
    "bitrate_mode": "high",
}, with_logs=True)
vurl = (res_json.get("video") or {}).get("url")
urllib.request.urlretrieve(vurl, out)
print(f"saved {out} ({out.stat().st_size // 1024} KB)")
```

### C. qa_judge.py — video-input QA judge (Gemini)

```python
#!/usr/bin/env python3
"""Video-input QA judge (Gemini, actual mp4 — frame strips are blind to temporal defects).

Requires GEMINI_API_KEY (exported, or in ./.env). Edit PROMPT's choreography
description to match your shot.

Usage: python3 scripts/qa_judge.py outputs/motion/chase_fast.mp4 [--pro]
"""
import json
import os
import sys
import time
import urllib.request
from pathlib import Path

# Load ./.env if present; otherwise rely on exported environment variables.
if Path(".env").exists():
    for _l in Path(".env").read_text().splitlines():
        if "=" in _l and not _l.strip().startswith("#"):
            _k, _v = _l.split("=", 1)
            os.environ.setdefault(_k.strip(), _v.strip().strip('"').strip("'"))
if not os.environ.get("GEMINI_API_KEY"):
    sys.exit("GEMINI_API_KEY not set — export it or put it in ./.env")

KEY = os.environ["GEMINI_API_KEY"]
MODEL = "gemini-3-pro-preview" if "--pro" in sys.argv else "gemini-3-flash-preview"

video = Path(sys.argv[1])
data = video.read_bytes()

# Files API upload
req = urllib.request.Request(
    f"https://generativelanguage.googleapis.com/upload/v1beta/files?key={KEY}",
    data=data, method="POST",
    headers={"X-Goog-Upload-Protocol": "raw", "Content-Type": "video/mp4"})
finfo = json.loads(urllib.request.urlopen(req, timeout=300).read())["file"]
while finfo.get("state") == "PROCESSING":
    time.sleep(3)
    finfo = json.loads(urllib.request.urlopen(
        f"https://generativelanguage.googleapis.com/v1beta/{finfo['name']}?key={KEY}").read())

# EDIT the choreography description below to match your blockout's beats.
PROMPT = """You are a ruthless film QA judge. This clip was generated by an AI video model from (a) a photoreal start frame and (b) a greybox motion-reference video with this choreography: [DESCRIBE YOUR BEATS WITH TIMESTAMPS, e.g. "car dodges LEFT (~1-2.5s), near-miss with crossing handcart (~3-4.5s), HARD RIGHT turn at a T-intersection (~6.5-8s), trailing handheld pursuit camera"].

Score strictly, JSON only:
{
 "choreography": {"score_10": n, "notes": "did each beat happen at roughly the right time? did the camera follow the reference?"},
 "look_match": {"score_10": n, "notes": "hero identity consistent? environment matches the start frame? cinematic grade?"},
 "temporal_defects": {"score_10": n, "notes": "morphing, warping, melting geometry, identity drift, background freeze, physics breaks — score 10 = clean"},
 "audio": {"score_10": n, "notes": "soundscape present and plausible?"},
 "overall_10": n,
 "ship": true/false,
 "must_fix": ["..."]
}

CAVEAT for the operator, not the model: judges hallucinate in both directions — verify
must-fix claims against actual frames before re-rolling (extract frames with ffmpeg -ss)."""

body = {"contents": [{"parts": [
    {"file_data": {"mime_type": "video/mp4", "file_uri": finfo["uri"]}},
    {"text": PROMPT}]}]}
req = urllib.request.Request(
    f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent?key={KEY}",
    data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
res = json.loads(urllib.request.urlopen(req, timeout=300).read())
print(res["candidates"][0]["content"]["parts"][0]["text"])
```

### D. master_audio.sh — loudness-normalize deliverable to -14 LUFS

```bash
#!/bin/bash
# Master the final: loudness-normalize audio to web standard (-14 LUFS), copy video.
# Usage: scripts/master_audio.sh outputs/motion/chase_v2_full.mp4 outputs/motion/chase_v2_master.mp4
set -euo pipefail
IN="$1"; OUT="$2"
STATS=$(ffmpeg -i "$IN" -af loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json -vn -f null - 2>&1 | sed -n '/^{/,/^}/p')
I=$(echo "$STATS" | python3 -c "import json,sys; print(json.load(sys.stdin)['input_i'])")
TP=$(echo "$STATS" | python3 -c "import json,sys; print(json.load(sys.stdin)['input_tp'])")
LRA=$(echo "$STATS" | python3 -c "import json,sys; print(json.load(sys.stdin)['input_lra'])")
TH=$(echo "$STATS" | python3 -c "import json,sys; print(json.load(sys.stdin)['input_thresh'])")
ffmpeg -y -v error -i "$IN" \
  -af "loudnorm=I=-14:TP=-1.5:LRA=11:measured_I=$I:measured_TP=$TP:measured_LRA=$LRA:measured_thresh=$TH:linear=true" \
  -c:v copy -c:a aac -b:a 192k -movflags +faststart "$OUT"
echo "mastered: $OUT (input was $I LUFS)"
ffmpeg -i "$OUT" -af loudnorm=print_format=summary -vn -f null - 2>&1 | grep "Input Integrated"
```
