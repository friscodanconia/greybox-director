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
