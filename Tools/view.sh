#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")/.."
UE=${UE:-$HOME/Applications/UE_5.9/Engine/Binaries/Linux/UnrealEditor}
if ! test -x "$UE"; then UE="$HOME/Downloads/UnrealEngine-5.9.0/Engine/Binaries/Linux/UnrealEditor"; fi
exec "$UE" "$PWD/Afterform.uproject" "${AF_MAP:-/Game/Hall/L_Gallery}" -game -windowed -ResX=${WIDTH:-1440} -ResY=${HEIGHT:-810} -nosplash -nocrashreports -NoP4 "$@"
