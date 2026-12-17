#!/usr/bin/env bash
# Launch the cooked game from any directory. Keep settings out of the installation folder.
set -euo pipefail
here=$(cd -- "$(dirname -- "$0")" && pwd -P)
cd -- "$here"
exe="$here/Afterform/Binaries/Linux/Afterform-Linux-Shipping"
if [[ ! -f $exe || ! -f "$here/Afterform/Content/Paks/Afterform-Linux.ucas" ]]; then
  printf '%s\n' 'Extract the whole Afterform-Linux folder first, not just this script.' >&2
  exit 1
fi
[[ -x $exe ]] || chmod u+x -- "$exe"
options=(-windowed -ResX=1600 -ResY=900 -nosplash -nocrashreports)
userdir=${AF_USER_DIR:-"${XDG_DATA_HOME:-$HOME/.local/share}/Afterform"}
for arg in "$@"; do
  if [[ $arg == -UserDir=* ]]; then userdir=${arg#-UserDir=};fi
  if [[ $arg == -ResX=* || $arg == -fullscreen || $arg == -Fullscreen ]]; then options=(-nosplash -nocrashreports);fi
done
mkdir -p -- "$userdir"
if [[ ${1:-} == --guide ]]; then exec xdg-open "$here/Start.html";fi
if [[ ${1:-} == --stills ]]; then mkdir -p -- "$userdir/Saved/Stills";exec xdg-open "$userdir/Saved/Stills";fi
if [[ ${1:-} == --measurements ]]; then mkdir -p -- "$userdir/Saved/Measurements";exec xdg-open "$userdir/Saved/Measurements";fi
if [[ ${1:-} == --compact ]]; then options=(-windowed -ResX=1280 -ResY=720 -nosplash -nocrashreports);shift;fi
if [[ ${1:-} == --fullscreen ]]; then options=(-fullscreen -nosplash -nocrashreports);shift;fi
exec "$exe" Afterform "${options[@]}" "-UserDir=$userdir" "$@"
