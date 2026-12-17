#!/usr/bin/env bash
# Invoke the cooked executable, independent of the editor and its loose game content.
set -euo pipefail
cd "$(dirname "$0")/.."
name="${1:?supply a unique take name}"; frames=${2:?frame count}; shift 2
[[ "$name" =~ ^[a-zA-Z0-9_]+$ ]] || exit 2
output=${OUTPUT_ROOT:-"$PWD/Saved/ShipTest"}; game=${BUILD_ROOT:-"$PWD/Saved/Build/Linux"}
mkdir -p "$output"
if [[ -d "$output/Saved/Takes/$name" ]]; then printf '%s\n' "Use a fresh name; refusing to reuse $name"; exit 2; fi
cd "$game"
exec bash ./Afterform.sh -UserDir="$output" -windowed -ForceRes -ResX="${WIDTH:-1600}" -ResY="${HEIGHT:-900}" -RenderOffScreen -nocrashreports -nosound -nosplash -unattended -AFTake="$name" -AFFrames="$frames" -AFRate="${RATE:-30}" -AFWarm="${WARM:-84}" "$@"
