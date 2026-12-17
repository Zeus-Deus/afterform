#!/usr/bin/env bash
# A shareable 720p copy of the exact 1080p walkthrough, retaining its chapters and timing.
set -euo pipefail
cd "$(dirname "$0")/../.."
PY=${PY:-python3}
v=${1:-"$PWD/Dist/Afterform-Walkthrough.mp4"};src=${2:-"$PWD/Dist/Afterform-Gameplay.mp4"}
[[ -f $src && $v != "$src" && $v == *.mp4 ]]
partial="${v%.mp4}.part.mp4"
ffmpeg -v error -nostdin -y -i "$src" -map 0:v:0 -map_chapters 0 -map_metadata 0 -vf 'scale=1280:720:flags=lanczos:out_color_matrix=bt709,format=yuv420p' -c:v libx264 -preset slow -threads 6 -crf 20 -maxrate 1380k -bufsize 2600k -color_primaries bt709 -colorspace bt709 -color_trc bt709 -movflags +faststart "$partial"
ffmpeg -v error -xerror -nostdin -i "$partial" -map 0:v:0 -f null -
"$PY" Tests/test_walkthrough.py "$partial" "$src"
mv -f -- "$partial" "$v"
