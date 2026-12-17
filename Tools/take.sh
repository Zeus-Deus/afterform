#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")/.."
name="${1:?supply take name}"; frames=${2:-2}; shift 2
exec bash Tools/view.sh -RenderOffScreen -unattended -nosound -NoSplash -stdout -NoLogTimes -log="Take_${name}.log" -AFTake="$name" -AFFrames="$frames" -AFRate=${RATE:-30} -AFWarm=${WARM:-100} -ExecCmds='DisableAllScreenMessages' "$@"
