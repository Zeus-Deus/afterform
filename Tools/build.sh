#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")/.."
UE_ROOT=${UE_ROOT:-"$HOME/Applications/UE_5.9"}
if ! test -d "$UE_ROOT"; then UE_ROOT="$HOME/Downloads/UnrealEngine-5.9.0"; fi
exec bash "$UE_ROOT/Engine/Build/BatchFiles/Linux/Build.sh" "${1:-AfterformEditor}" Linux "${2:-Development}" -Project="$PWD/Afterform.uproject" -WaitMutex -NoHotReloadFromIDE -MaxParallelActions=6
