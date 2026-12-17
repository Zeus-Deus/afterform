#!/usr/bin/env bash
# Work on fresh copies only. Never edit user files or installed engine directories.
set -euo pipefail
cd "$(dirname "$0")/../.."
D=$PWD/Saved/Lab/PostProcess
L=$PWD/Saved/Lab/ReadyLinux
src=${BUILD_ROOT:-$PWD/Saved/Build/Linux}
if [[ -e $D || -e $L ]]; then
   printf 'Use a fresh extraction of the source project; existing staging trees are not replaced.\n' >&2
   exit 2
fi
[[ -x $src/Afterform/Binaries/Linux/Afterform-Linux-Shipping ]]
mkdir -p "$D/Plugins/AfterformDynamics" "$L"
cp -a --reflink=auto Config Content Source SourceArt Tools Afterform.uproject "$D/"
cp -a --reflink=auto Plugins/AfterformDynamics/{Source,AfterformDynamics.uplugin} "$D/Plugins/AfterformDynamics/"
cp -a --reflink=auto "$src"/{Afterform,Afterform.sh,Engine,NOTICES.txt} "$L/"
cp Tools/Release/AfterformArtTools.* Tools/Release/AfterformAxisCheck.* "$D/Source/Afterform/"
PATH=/usr/bin:/bin bash "$D/Tools/build.sh"
AF_ART_COPY="$D" bash "$D/Tools/ue.sh" Release/portable_art
bash "$D/Tools/ue.sh" Release/check_axes
cp "$D/Saved/Logs/Afterform.log" "$PWD/Saved/Lab/last-axes.log"
bash "$D/Tools/ue.sh" Release/check_textures
cp "$D/Saved/Logs/Afterform.log" "$PWD/Saved/Lab/last-textures.log"
python Tools/Release/portable_debug_paths.py "$L" "$D"
env PATH=/usr/bin:/bin blender -b --factory-startup --python-exit-code 1 --python Tools/Release/portable_blends.py -- "$D"
env PATH=/usr/bin:/bin blender -b --factory-startup --python-exit-code 1 --python "$D/Tools/Lab/check_strand_blends.py"
bash "$D/Tools/ue.sh" Lab/check_strands
cp "$D/Saved/Logs/Afterform.log" "$PWD/Saved/Lab/last-groom.log"
python Tests/test_distribution.py "$D"