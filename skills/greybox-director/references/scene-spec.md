# SCENE spec — the contract between a brief (or reference clip) and a blockout script

Compile EVERY scene into this spec BEFORE writing Blender code. The spec is the deliverable
the user approves; the script is its mechanical translation. Write it to the project as
`SCENE.md`.

## The spec

```markdown
# SCENE: <name>
World: <one line — the restyle look>          Duration: <4-15s>   Orientation: <16:9|9:16|both>
Promise: <the user's adjective — "thrilling", "tense", "graceful". QA gates against THIS.>

## Roles (color -> meaning; unmapped colors are just boxes)
| color | box | maps to |
|---|---|---|
| red | hero | ... |
| blue | crowd | ... (reactions = displacement, never adjectives) |
| orange | destructible/prop | ... |
| white | burst element (birds/debris/splash) | ... |

## Course geometry (supports the hero touches; name EVERY surface + height)
- <structure>: x[a,b] y[c,d] top=z  — plus what populates the EXIT (voids render as voids)

## Beats (one readable action each; airborne windows declared)
| # | t | action | support/airborne | reaction triggered |
|---|---|---|---|---|

## Impact beats (MANDATORY if Promise is thrill-class — Falcon Dive scar)
At least ONE comfort violation: object crossing the lens / whip / real speed change /
near-miss AT the camera / scale reveal. "All beats on time" with none of these = flat.

## Camera phases (grammar + height + distance + blend windows)
| phase | t | rig | notes |
|---|---|---|---|

## Sound: <explicit full soundscape — or the model delivers a thin bed>
```

## Compile checklist (brief -> spec)

1. Extract the **Promise adjective** verbatim from the brief. It defines the impact beats.
2. Pick 3-6 beats max; one readable idea each; two actions in one clip window = jump cut.
3. Give every ground-contact beat a named support surface with a real height. Then declare
   airborne windows. This feeds `check_support()` — the air-walk gate is deterministic.
4. Reactions: write the displacement ("dashes 1.6m left, stays"), wire to a Ratchet.
5. Camera: pick grammar per phase from the 12-move vocabulary in `blockout_lib`
   (rig_push_in / rig_track / rig_orbit_arc / rig_crane / aim_sweep for pan-tilt-whip /
   lens_ramp for zoom / dolly_zoom for vertigo / baked `shake` for handheld) plus the
   proven composites: dive, trailing follow, lead, side track. Emotional lookup —
   push-in: intimacy/tension · pull-back: scale/isolation reveal · pan/tilt: reveal,
   anticipation · track: momentum · orbit: dimension, bullet-time at 360 · crane: grand
   reveal · zoom: isolate · dolly-zoom: disorientation · whip: staccato transition ·
   handheld: urgency · low angle: power, high: vulnerability, dutch: unease.
   PROVEN transfers: trailing follow, swoops/dive, side track, orbit. Flat rear-follow
   reads cheap. Lens moves (zoom/vertigo) are UNTESTED in motion reference — prototype
   one cheap take first. Blend phases with `blend_rigs`. Rules:
   silhouette line — flanking structures sit BELOW the action line so the hero reads against
   sky; side rigs sit ABOVE the surface line looking slightly down or the subject floats.
6. Populate the exit; collision-check the camera path against geometry on paper first.
7. Present SCENE.md to the user for approval BEFORE writing the Blender script.

## Reference mode (URL -> spec)

Run `scripts/analyze_reference.py <url> <outdir>` -> `reference_beats.json`, then map fields
1:1 into the spec (beats->Beats, camera->Camera phases, impact_moments->Impact beats,
subjects->Roles, environment.key_structures->Course geometry). The analysis is a director's
READ of the clip, not 3D tracking: keep the beat timing and camera grammar, re-derive
geometry heights yourself, and tell the user which parts are reconstruction.

## Script skeleton (scene script imports the lib; do not re-derive these)

```python
import os, sys
sys.path.insert(0, os.path.expanduser("~/.claude/skills/greybox-director/scripts"))
from blockout_lib import *
sc, frames = scene_setup(fps=24, dur=DUR)
# geometry: box(...) per Course geometry row; hero via Path or a hero_state(t) beat machine
bad = check_support(hero_pos, SUPPORTS, AIRBORNE, DUR)
assert not bad, f"air-walk at {bad}"     # refuse to render on violations
for f in range(1, frames + 1):
    t = (f - 1) / 24
    ...  # key() subjects; Ratchet reactions; cam = blend_rigs([...]) + shake()
render(sc, "outputs/blockout")
```

Assemble: `ffmpeg -framerate 24 -i seq/f_%04d.png -c:v libx264 -pix_fmt yuv420p -crf 18
-g 48 -keyint_min 24 -sc_threshold 0 -movflags +faststart greybox.mp4`

## QA gates in spec terms

- Eyeball frames at every beat t BEFORE any paid call (readability + camera collisions).
- After generation: beat-presence check AND the Promise check — ask the judge
  "is this <Promise adjective> to a phone viewer?" and which impact beat delivers it.
- Fast-tier Seedance renders humans CG-ish: say so when showing a prototype.
```
