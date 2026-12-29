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
# Scanning the outer archive alone misses settings inside compressed engine packages.
python3 -IB Tests/test_shipping_config.py "$src"
mkdir -p "$D/Plugins" "$L"
cp -a --reflink=auto Config Content Source SourceArt Tools Afterform.uproject "$D/"
for module in Afterform{Core,Cloth,Hair,Environment,Interaction,Dynamics,Extensions,Motion,Face}; do
  mkdir -p "$D/Plugins/$module"
  cp -a --reflink=auto "Plugins/$module/Source" "Plugins/$module/$module.uplugin" "$D/Plugins/$module/"
done
# The repository may opt in to a local development adapter. Never distribute it.
python -B Tools/Release/archive.py descriptor
cp -a --reflink=auto "$src"/{Afterform,Afterform.sh,Engine,NOTICES.txt} "$L/"
cp Tools/Release/AfterformArtTools.* Tools/Release/AfterformAxisCheck.* "$D/Source/Afterform/"
PATH=/usr/bin:/bin bash "$D/Tools/build.sh"
AF_ART_COPY="$D" bash "$D/Tools/ue.sh" Release/portable_art
bash "$D/Tools/ue.sh" Water/check_shoal
cp "$D/Saved/Logs/Afterform.log" "$PWD/Saved/Lab/last-shoal.log"
bash "$D/Tools/ue.sh" Release/check_axes
cp "$D/Saved/Logs/Afterform.log" "$PWD/Saved/Lab/last-axes.log"
bash "$D/Tools/ue.sh" Release/check_textures
cp "$D/Saved/Logs/Afterform.log" "$PWD/Saved/Lab/last-textures.log"
python Tools/Release/portable_debug_paths.py "$L" "$D"
env PATH=/usr/bin:/bin blender -b --factory-startup --python-exit-code 1 --python Tools/Release/portable_blends.py -- "$D"
env PATH=/usr/bin:/bin blender -b --factory-startup --python-exit-code 1 --python "$D/Tools/Lab/check_strand_blends.py"
bash "$D/Tools/ue.sh" Lab/check_strands
cp "$D/Saved/Logs/Afterform.log" "$PWD/Saved/Lab/last-groom.log"
python - "$D" <<'PY'
import hashlib, json, sys
from pathlib import Path
root = Path(sys.argv[1])
files = {}
for path in [root / "Afterform.uproject", *sorted((root / "Content").rglob("*")), *sorted((root / "SourceArt").rglob("*"))]:
    if path.is_file() and not path.is_symlink():
        rel = path.relative_to(root)
        files[rel.as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
(root / ".afterform-stage-manifest.json").write_text(json.dumps({"version": 1, "files": files}, sort_keys=True) + "\n")
PY
python Tests/test_distribution.py "$D"