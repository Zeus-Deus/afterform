#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")/../.."
export PATH=/usr/bin:/bin
export BLENDER_USER_RESOURCES=${MPFB_PROFILE:-$PWD/Saved/Lab/MPFB}
exec blender -b --python-exit-code 1 --python "Tools/Lab/$1.py" -- "${@:2}"
