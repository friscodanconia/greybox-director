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
