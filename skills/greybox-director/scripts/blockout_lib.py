"""Reusable Blender blockout primitives for greybox-director scene scripts.

Import from a scene script run inside Blender:
    import os, sys
    sys.path.insert(0, os.path.expanduser("~/.claude/skills/greybox-director/scripts"))
    from blockout_lib import *
Proven on blockout-chase (car chase) and falcon-dive (rooftop parkour).
Blender 5.x: no Action.fcurves (bake everything into per-frame keyframes — these
helpers do exactly that). FFmpeg output exists but PNG seq -> ffmpeg stays safest.
2026-07 upgrades: eevee clay lane (eevee_setup/clay_override/render_lane),
stand_crowd() parametric spectator helper, enable_camera_rigs() for the bundled
dolly/crane/orbit rigs.
"""
import math

import bpy


def smooth(u):
    u = max(0.0, min(1.0, u))
    return u * u * (3 - 2 * u)


def lerp(a, b, u):
    return a + (b - a) * u


def scene_setup(fps=24, dur=14.0, res=(1280, 720)):
    """Fresh scene, Workbench object-color shading, dark sky. Returns (scene, frames)."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.fps = fps
    sc.frame_start = 1
    frames = int(fps * dur)
    sc.frame_end = frames
    sc.render.engine = "BLENDER_WORKBENCH"
    sc.display.shading.light = "STUDIO"
    sc.display.shading.color_type = "OBJECT"
    sc.display.shading.show_shadows = True
    sc.display.render_aa = "8"
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.view_settings.view_transform = "Standard"
    w = sc.world or bpy.data.worlds.new("World")
    sc.world = w
    w.use_nodes = False
    w.color = (0.05, 0.05, 0.07)
    return sc, frames


def box(name, size, loc, color, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    o = bpy.context.object
    o.name = name
    o.scale = (size[0] / 2, size[1] / 2, size[2] / 2)
    o.rotation_euler = rot
    o.color = (*color, 1.0)
    return o


def key(obj, frame, loc=None, rot=None):
    if loc is not None:
        obj.location = loc
        obj.keyframe_insert("location", frame=frame)
    if rot is not None:
        obj.rotation_euler = rot
        obj.keyframe_insert("rotation_euler", frame=frame)


class Path:
    """Catmull-Rom path through (t, x, y[, z]) waypoints; query pos/heading at any t."""

    def __init__(self, waypoints):
        self.wp = waypoints
        self.dims = len(waypoints[0]) - 1

    @staticmethod
    def _cat(p0, p1, p2, p3, u):
        return 0.5 * ((2 * p1) + (-p0 + p2) * u + (2 * p0 - 5 * p1 + 4 * p2 - p3) * u * u
                      + (-p0 + 3 * p1 - 3 * p2 + p3) * u ** 3)

    def pos(self, t):
        wp = self.wp
        t = max(wp[1][0], min(wp[-2][0], t))
        for i in range(1, len(wp) - 2):
            if wp[i][0] <= t <= wp[i + 1][0]:
                u = (t - wp[i][0]) / (wp[i + 1][0] - wp[i][0])
                pts = [wp[i - 1], wp[i], wp[i + 1], wp[i + 2]]
                return tuple(self._cat(*[p[d + 1] for p in pts], u) for d in range(self.dims))
        return tuple(wp[-2][1:])

    def heading(self, t):
        a, b = self.pos(t - 0.05), self.pos(t + 0.05)
        return math.atan2(b[0] - a[0], b[1] - a[1])


def shake(t, amp, ph=0.0):
    """Baked handheld shake (sum of sines) — Blender 5.x has no NOISE modifiers on actions."""
    return amp * (0.7 * math.sin(2.1 * t + ph) + 0.4 * math.sin(5.3 * t + 2 * ph)
                  + 0.25 * math.sin(9.7 * t + 3 * ph))


def blend_rigs(rigs, weights_at, t):
    """Blend an ordered list of rig position fns [(fn(t)->(x,y,z)), ...] with
    weights_at(t) -> list of blend windows [(t_start, t_len), ...] (len = len(rigs)-1).
    Returns blended (x, y, z)."""
    p = rigs[0](t)
    for i, (t0, tl) in enumerate(weights_at):
        w = smooth((t - t0) / tl)
        q = rigs[i + 1](t)
        p = tuple(lerp(p[d], q[d], w) for d in range(3))
    return p


class Ratchet:
    """Reactions are choreography: once triggered, never un-trigger (no un-flinch)."""

    def __init__(self, n):
        self.state = [None] * n

    def trigger(self, i, t, delay=0.0):
        if self.state[i] is None:
            self.state[i] = t + delay

    def progress(self, i, t, dur):
        if self.state[i] is None or t < self.state[i]:
            return 0.0
        return smooth((t - self.state[i]) / dur)


# ---------------------------------------------------------------------------
# Camera-move vocabulary (the 12 standard moves, as parametric rig factories).
# Each factory returns pos_fn(t) -> (x, y, z); aim factories return aim_fn(t).
# Pan/tilt/whip are AIM moves (fixed position, moving aim). Zoom/dolly-zoom are
# LENS moves — animate cam.data.lens with key_lens(). Dutch/low/high angles are
# placement choices, not motion. Transfer notes: trailing follow, swoops, side
# tracks and orbits are PROVEN to transfer to Seedance R2V; flat rear-follow
# reads cheap; lens-driven moves (zoom, vertigo) are UNTESTED in motion
# reference — prototype one cheap take before committing a shot to them.
# ---------------------------------------------------------------------------

def key_lens(cam, frame, mm):
    cam.data.lens = mm
    cam.data.keyframe_insert("lens", frame=frame)


def rig_push_in(target_fn, off0, off1, t0, t1):
    """Dolly-in (off1 closer) or pull-back (off1 farther). offs are (dx,dy,dz)
    relative to the target; eased over [t0,t1]."""
    def fn(t):
        u = smooth((t - t0) / (t1 - t0))
        tx, ty, tz = target_fn(t)
        return (tx + lerp(off0[0], off1[0], u), ty + lerp(off0[1], off1[1], u),
                tz + lerp(off0[2], off1[2], u))
    return fn


def rig_track(target_fn, lateral, height, trail=0.0):
    """Tracking/truck: lateral parallel move alongside the subject."""
    def fn(t):
        tx, ty, tz = target_fn(t)
        return (tx + lateral, ty - trail, tz + height)
    return fn


def rig_orbit_arc(target_fn, r0, r1, deg0, deg1, z0, z1, t0, t1):
    """Arc/orbit around the subject (deg sweep; 360 = bullet-time)."""
    def fn(t):
        u = smooth((t - t0) / (t1 - t0))
        ang = math.radians(lerp(deg0, deg1, u))
        r = lerp(r0, r1, u)
        tx, ty, tz = target_fn(t)
        return (tx + r * math.sin(ang), ty + r * math.cos(ang), lerp(z0, z1, u))
    return fn


def rig_crane(base_x, base_y, z0, z1, t0, t1, drift=(0.0, 0.0)):
    """Crane/jib: vertical (plus optional lateral drift) from a fixed base."""
    def fn(t):
        u = smooth((t - t0) / (t1 - t0))
        return (base_x + drift[0] * u, base_y + drift[1] * u, lerp(z0, z1, u))
    return fn


def aim_sweep(a0, a1, t0, t1):
    """Pan/tilt from a FIXED camera: aim moves a0 -> a1 (horizontal = pan,
    vertical = tilt). For a whip pan use a short window (~0.2-0.3s)."""
    def fn(t):
        u = smooth((t - t0) / (t1 - t0))
        return tuple(lerp(a0[d], a1[d], u) for d in range(3))
    return fn


def lens_ramp(mm0, mm1, t0, t1):
    """Zoom: focal-length envelope for a static camera. Apply with key_lens."""
    def fn(t):
        return lerp(mm0, mm1, smooth((t - t0) / (t1 - t0)))
    return fn


def dolly_zoom(target_fn, off0, off1, mm0, t0, t1):
    """Vertigo/zolly: dolly while counter-zooming so the subject stays the same
    size (focal length scales with distance). Returns (pos_fn, lens_fn)."""
    pos = rig_push_in(target_fn, off0, off1, t0, t1)
    d0 = math.sqrt(sum(c * c for c in off0))

    def lens_fn(t):
        x, y, z = pos(t)
        tx, ty, tz = target_fn(t)
        d = math.dist((x, y, z), (tx, ty, tz))
        return mm0 * d / d0
    return pos, lens_fn


def check_support(get_pos, supports, airborne, dur, fps=24, max_gap=0.35):
    """Deterministic air-walk gate (Falcon Dive scar: the model copies reference defects).
    get_pos(t) -> (x, y, z_feet). supports: [{'xmin','xmax','ymin','ymax','ztop'}, ...].
    airborne: [(t0, t1), ...] declared flight windows (leaps, drops).
    Returns list of violation times where the subject stands >max_gap above any support
    outside a declared airborne window. Call BEFORE rendering; refuse to render on hits."""
    bad = []
    f = 1
    while f <= int(dur * fps):
        t = (f - 1) / fps
        if not any(a <= t <= b for a, b in airborne):
            x, y, z = get_pos(t)
            ok = any(s["xmin"] <= x <= s["xmax"] and s["ymin"] <= y <= s["ymax"]
                     and 0 <= z - s["ztop"] <= max_gap for s in supports)
            if not ok:
                bad.append(round(t, 2))
        f += 1
    return bad


def render(scene, out_dir):
    """frame0.png + PNG sequence into out_dir (assemble with ffmpeg uniform-GOP)."""
    from pathlib import Path as P
    out = P(out_dir)
    (out / "seq").mkdir(parents=True, exist_ok=True)
    scene.frame_set(1)
    scene.render.image_settings.file_format = "PNG"
    scene.render.filepath = str(out / "frame0.png")
    bpy.ops.render.render(write_still=True)
    scene.render.filepath = str(out / "seq" / "f_")
    bpy.ops.render.render(animation=True)


# ---------------------------------------------------------------------------
# 2026-07 tooling upgrades (research sweep: EEVEE clay lane, camera rigs, crowds)
# ---------------------------------------------------------------------------

def eevee_setup(sc, hdri_path=None, hdri_strength=0.25, samples=16,
                transparent_bg=True):
    """Switch the scene to the EEVEE clay lane: neutral lit look that gives the
    video model real depth/occlusion cues instead of flat Workbench shading.
    Headless-safe on macOS (Metal). hdri_path: a low-res (1k) night HDRI from the
    Poly Haven API (CC0) — used for LIGHTING only by default (transparent_bg=True
    keeps the backdrop plain so the reference isn't contaminated by an unrelated
    photographic sky). Returns the scene."""
    sc.render.engine = "BLENDER_EEVEE"  # 5.x id (was BLENDER_EEVEE_NEXT in 4.2-4.x)
    sc.render.film_transparent = transparent_bg
    try:
        sc.world = sc.world or bpy.data.worlds.new("World")
        sc.world.use_nodes = True
        nt = sc.world.node_tree
        bg = nt.nodes.get("Background")
        if hdri_path:
            env = nt.nodes.new("ShaderNodeTexEnvironment")
            env.image = bpy.data.images.load(hdri_path)
            nt.links.new(env.outputs["Color"], bg.inputs["Color"])
        bg.inputs["Strength"].default_value = hdri_strength
    except Exception as e:
        print(f"eevee_setup: HDRI skipped ({e})")
    # soft key light so boxes get form shadows even without an HDRI
    key_data = bpy.data.lights.new("Key", type="SUN")
    key_data.energy = 2.5
    key_obj = bpy.data.objects.new("Key", key_data)
    key_obj.rotation_euler = (math.radians(50), 0, math.radians(30))
    sc.collection.objects.link(key_obj)
    return sc


def clay_override(sc, color=(0.7, 0.7, 0.75, 1.0)):
    """Neutral clay material on every mesh — the 'camera-clean' pass for the
    split-reference protocol (geometry + camera readable, no color clutter).
    Pair with the Workbench color pass as the 'motion/roles' reference."""
    mat = bpy.data.materials.get("Clay") or bpy.data.materials.new("Clay")
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = color
    bsdf.inputs["Roughness"].default_value = 0.8
    for o in sc.objects:
        if o.type == "MESH":
            o.data.materials.clear()
            o.data.materials.append(mat)


def emissive(obj, strength=6.0):
    """Make a box glow (floodlight lamps, screens) in the EEVEE lane."""
    mat = bpy.data.materials.new(f"Emit_{obj.name}")
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Emission Color"].default_value = (*obj.color[:3], 1.0)
    bsdf.inputs["Emission Strength"].default_value = strength
    obj.data.materials.append(mat)


def render_lane(sc, out_dir, name):
    """Render the current scene state to <out_dir>/<name>/{frame0,seq} (PNG)."""
    from pathlib import Path as P
    out = P(out_dir) / name
    render(sc, out)


def enable_camera_rigs():
    """Enable the Add Camera Rigs extension headlessly, then create rigs via
    bpy.ops.object.armature_add_camera_rigs_*(...) and drive their bones
    procedurally. Returns True if available. NOTE: not bundled in Blender 5.1 —
    install once from the extensions platform (GUI: Edit > Preferences > Get
    Extensions, or `blender --background --python-expr
    "import bpy; bpy.ops.extensions.package_install(pkg_id='add_camera_rigs')"`)."""
    try:
        bpy.ops.preferences.addon_enable(module="add_camera_rigs")
        return True
    except Exception as e:
        print(f"enable_camera_rigs: {e}")
        return False


def stand_crowd(prefix, tiers, per_row, size, color, rng_seed=7, jitter=0.5):
    """Parametric spectator block: rows of seated boxes on tier tops.
    tiers: [(y, tier_top_z), ...]. Returns (crowd, ratchet) — animate with:
        up = ratchet.progress(i, t, 0.5) * 0.45
        sway = 0.06 * sin(2.2*t + c['ph'])
        key(c, f, loc=(c.location.x, c.location.y, c['base_z'] + up + sway))
    Replaces the hand-rolled crowd loops in older scene scripts."""
    rng = __import__("random").Random(rng_seed)
    crowd = []
    for ti, (ty, tz) in enumerate(tiers):
        for k in range(per_row):
            x = -4.5 + k * 2.2 + rng.uniform(-jitter, jitter)
            c = box(f"{prefix}{ti}_{k}", size,
                    (x, ty + rng.uniform(-0.6, 0.6), tz + size[2] / 2), color)
            c["base_z"] = tz + size[2] / 2
            c["ph"] = rng.uniform(0, 6.28)
            crowd.append(c)
    return crowd, Ratchet(len(crowd))
