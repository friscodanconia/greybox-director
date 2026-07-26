#!/usr/bin/env python3
"""Reference mode: public video URL (or local file) -> beat sheet JSON for a SCENE spec.

Usage:
  python3 analyze_reference.py <url-or-path> <out_dir>

Downloads with yt-dlp (<=720p, first 30s), uploads to Gemini Files API, extracts a
choreography beat sheet. Output: <out_dir>/reference.mp4 + <out_dir>/reference_beats.json.
Needs GEMINI_API_KEY in env or ./.env. Motion is reconstructed from what a vision model can
SEE (beats, spatial layout, camera grammar) — it is a director's read, not 3D tracking.
"""
import json
import os
import re
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

src, out_dir = sys.argv[1], Path(sys.argv[2])
out_dir.mkdir(parents=True, exist_ok=True)

env = Path(".env")
if env.exists():
    for l in env.read_text().splitlines():
        if "=" in l and not l.startswith("#"):
            k, v = l.split("=", 1)
            if v.strip():
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))
KEY = os.environ["GEMINI_API_KEY"]

clip = out_dir / "reference.mp4"
if re.match(r"https?://", src):
    if not clip.exists():
        # Preferred selector fails on dash-only sites (e.g. Instagram), where
        # separate bv+ba formats don't exist — fall back to plain `best`.
        for fmt in ("bv*[height<=720]+ba/b[height<=720]", "best"):
            r = subprocess.run(
                ["yt-dlp", "-f", fmt,
                 "--download-sections", "*0-30", "--force-keyframes-at-cuts",
                 "--merge-output-format", "mp4", "-o", str(clip), src])
            if r.returncode == 0 and clip.exists():
                break
        else:
            raise SystemExit(f"yt-dlp failed for {src}")
elif Path(src).resolve() != clip.resolve():
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", src, "-t", "30",
                    "-c", "copy", str(clip)], check=True)

req = urllib.request.Request(
    f"https://generativelanguage.googleapis.com/upload/v1beta/files?key={KEY}",
    data=clip.read_bytes(), method="POST",
    headers={"X-Goog-Upload-Protocol": "raw", "Content-Type": "video/mp4"})
finfo = json.loads(urllib.request.urlopen(req, timeout=300).read())["file"]
while finfo.get("state") == "PROCESSING":
    time.sleep(3)
    finfo = json.loads(urllib.request.urlopen(
        f"https://generativelanguage.googleapis.com/v1beta/{finfo['name']}?key={KEY}").read())

PROMPT = """You are a previz director reverse-engineering this shot for a 3D blockout.
Watch the ENTIRE clip. Emit JSON only:
{
 "duration_s": n,
 "one_line": "what happens, one sentence",
 "environment": {"setting": "...", "key_structures": ["ground planes, walls, gaps, props the action depends on"], "scale_cues": "..."},
 "subjects": [{"role": "hero|vehicle|crowd|prop", "description": "...", "suggested_box_color": "red|orange|blue|white|cyan"}],
 "beats": [{"t_start": s, "t_end": s, "action": "ONE readable action", "spatial": "where relative to structures, with rough distances", "is_airborne": true/false}],
 "reactions": [{"who": "...", "trigger_t": s, "what": "dash/scatter/recoil — displacement, not adjectives"}],
 "camera": [{"t_start": s, "t_end": s, "grammar": "push-in|pull-back|pan|tilt|track|arc-orbit|crane|zoom|dolly-zoom|whip-pan|handheld|static|trailing follow|lead|side track|dive", "angle": "eye|low|high|dutch|birds-eye|worms-eye", "height_and_distance": "...", "notes": "shake? speed? proximity to subject?"}],
 "impact_moments": [{"t": s, "why_it_thrills": "the comfort-violating element: near-miss at lens, speed change, whip, scale reveal"}],
 "sound": "one line describing the soundscape"
}
Distances/heights in meters, rough is fine. Every beat needs support geometry named in
"spatial" unless is_airborne. impact_moments are MANDATORY — find what makes this shot work."""

body = {"contents": [{"parts": [
    {"file_data": {"mime_type": "video/mp4", "file_uri": finfo["uri"]}},
    {"text": PROMPT}]}],
    "generationConfig": {"responseMimeType": "application/json"}}
req = urllib.request.Request(
    "https://generativelanguage.googleapis.com/v1beta/models/"
    f"gemini-3-flash-preview:generateContent?key={KEY}",
    data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
res = json.loads(urllib.request.urlopen(req, timeout=300).read())
beats = res["candidates"][0]["content"]["parts"][0]["text"]
(out_dir / "reference_beats.json").write_text(beats)
print(json.dumps(json.loads(beats), indent=1)[:2000])
print(f"\nsaved {out_dir}/reference_beats.json")
