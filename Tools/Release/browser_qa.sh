#!/usr/bin/env bash
# Local, offline Chromium. A real desktop CSV needs only measurements; example images are embedded.
set -euo pipefail
cd "$(dirname "$0")/../.."
site=${1:-$PWD/Docs/Start.html}; PY=${PY:-python3}
[[ -f $site ]]
mkdir -p Saved/Lab/GuideQA
for tag in '' _media _grip _depth _repeat _pair_timing _synchrony _handoff _glove _lights _looks _photos _detail _detail_zoom _variants _labels _zoom _advance _release _axes _split _inputs; do
 echo "Guide test: ${tag:-basic}"
 timeout 120 "$PY" "Tests/test_guide$tag.py" "$site"
done