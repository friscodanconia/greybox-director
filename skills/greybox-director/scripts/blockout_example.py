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
