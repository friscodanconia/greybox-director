"""Reusable Blender blockout primitives for greybox-director scene scripts.

Import from a scene script run inside Blender:
    import os, sys
    sys.path.insert(0, os.path.expanduser("~/.claude/skills/greybox-director/scripts"))
    from blockout_lib import *
Proven on blockout-chase (car chase) and falcon-dive (rooftop parkour).
Blender 5.x: no video encoder (render PNG seq -> ffmpeg), no Action.fcurves
(bake everything into per-frame keyframes — these helpers do exactly that).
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
