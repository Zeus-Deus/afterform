#!/usr/bin/env bash
# Offline CPU training and reference checks. Regenerates model weights in this source tree.
set -euo pipefail
cd "$(dirname "$0")/../.."
if [[ ${1:-} != --retrain && ${1:-} != --validate ]]; then
  printf '%s\n' 'Use --retrain in a disposable copy to replace learned weights, or --validate for the bundled weights.' >&2
  exit 2
fi
unset PYTHONPATH
PY=${PY:-"$PWD/Saved/Lab/venv/bin/python"}
CXX=${CXX:-clang++}
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
mkdir -p Saved/Lab/{Cache,Previews}
cp SourceArt/Interface/Inter.ttf Saved/Lab/Cache/Inter.ttf
if [[ ! -s Saved/Lab/Cache/tissue.npz || $1 == --retrain ]]; then "$PY" Tools/Training/fem.py; fi
"$PY" Tools/Training/check_fem.py
if [[ $1 == --retrain ]]; then
  "$PY" Tools/Training/train.py 7600
else
  "$PY" Tools/Training/checkpoint.py
fi
bash Tests/test.sh
for test in Impulse Waveforms; do
  "$CXX" -std=c++20 -O3 -Wall -Wextra -Werror -IPlugins/AfterformDynamics/Source/AfterformDynamics/Public "Tests/$test.cpp" -o "Saved/Lab/Cache/$test"
done
"$PY" Tools/Training/impulse.py
"$PY" Tools/Training/waveforms.py
