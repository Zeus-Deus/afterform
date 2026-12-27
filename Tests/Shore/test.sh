#!/usr/bin/env bash
# Portable solver and import checks; needs C++20, NumPy/SciPy and Blender 5.x.
set -euo pipefail
cd "$(dirname "$0")/../.."
unset PYTHONPATH DISPLAY WAYLAND_DISPLAY XAUTHORITY
export OPENBLAS_NUM_THREADS=1
PY=${PY:-python3}
BUILD=Saved/Shore/Tests
mkdir -p "$BUILD"
incs=()
for layer in Core Cloth Hair Interaction Environment Motion Face;do
    incs+=("-IPlugins/Afterform$layer/Source/Afterform$layer/Public")
done
for source in Tests/Shore/*.cpp;do
    name=$(basename "$source" .cpp)
    "${CXX:-clang++}" -std=c++20 -O2 -Wall -Wextra -Werror "${incs[@]}" "$source" -o "$BUILD/$name"
    "$BUILD/$name"
done
# Unreal treats shadowed names as errors, and nothing in the sample includes these headers.
for header in Plugins/Afterform{Motion,Face}/Source/Afterform*/Public/AF[A-Z]*.h;do
    "${CXX:-clang++}" -std=c++20 -Wall -Wextra -Wshadow -Werror -fsyntax-only "${incs[@]}" -include "$header" -x c++ /dev/null
done
for actor in Mira Theo;do "$BUILD/ClearCord" "Content/Motion/$actor.afw";done
for check in layers consumer_inputs install_layers update_layers counterflow pattern artist_uv transfer artist_cape blender_addon starter archive_scope kit capture_checks shoal_film add_shapes;do
    "$PY" -B "Tests/Shore/test_$check.py"
done
"$PY" -B Tools/Motion/embed.py --check
"$PY" -B Tools/Face/embed.py --check
env PATH=/usr/bin:/bin blender -b --factory-startup --python-exit-code 1 --python Tests/test_add_seat.py
"$PY" -B Tests/test_extensions.py
"$PY" -B Tests/test_ascent.py
printf 'PASS portable Afterform tests, both wearers and the imported garment\n'
