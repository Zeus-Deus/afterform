#!/usr/bin/env bash
# Use the same camera, motion time and map for the old and new captures.
set -euo pipefail
cd "$(dirname "$0")/../.."
label="${1:?label}"; [[ "$label" =~ ^[a-zA-Z0-9_]+$ ]] || exit 2
for look in Mira Theo; do
  arg=; if [[ $look == Theo ]]; then arg=-AFTheo; fi
  for view in Feet Brow; do
    args='-AFZoom=.3 -AFPan=-114 -AFOrbit=23 -AFKit=1'
    if [[ $view == Brow ]];then args='-AFZoom=.3 -AFPan=22 -AFOrbit=2'; fi
    for flag in On Off; do
      extra=; take="${look}${view}${label}"
      if [[ $flag == Off ]];then
        take="${take}Control"
        if [[ $view == Brow ]];then extra='-AFNoGlint';else extra='-AFNoOcclusion'; fi
      fi
      WARM=83 WIDTH=1664 HEIGHT=1024 RATE=30 timeout 220 bash Tools/take.sh "$take" 4 -AFClean -AFStage=1 $args $arg $extra 2>&1 | python -c 'import sys;s=sys.stdin.read();print(s[-98:])'
    done
  done
done
for v in Feet Brow; do
  magick montage Saved/Takes/{Mira,Theo}${v}{Old,"$label"}/frame00003.png -crop 724x932+470+20 +repage -tile 2x2 -geometry 548x705+1+1 Saved/Lab/Previews/"${v}-${label}".jpg
done
for look in Mira Theo; do
  env -u PYTHONPATH Saved/Lab/venv/bin/python Tests/test_shadow.py Saved/Takes/"${look}Feet${label}" Saved/Takes/"${look}Feet${label}Control"
done
