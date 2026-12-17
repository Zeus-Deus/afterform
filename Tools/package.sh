#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")/.."
UE_ROOT=${UE_ROOT:-"$HOME/Applications/UE_5.9"}
if ! test -d "$UE_ROOT"; then UE_ROOT="$HOME/Downloads/UnrealEngine-5.9.0"; fi
archive=${AF_ARCHIVE_ROOT:-"$PWD/Saved/Build"}
mkdir -p "$archive"
# Force executable coreutils over a possible non-executable ~/.local/bin/env shell fragment.
export PATH=/usr/bin:/bin
export UE_ROOT
bash Tools/build.sh
exec bash "$UE_ROOT/Engine/Build/BatchFiles/RunUAT.sh" BuildCookRun -project="$PWD/Afterform.uproject" -noP4 -platform=Linux -clientconfig=Shipping -build -cook -map=/Game/Hall/L_Gallery -stage -pak -iostore -compressed -archive -archivedirectory="$archive" -unattended -nocompileeditor -utf8output -nodebuginfo "$@"
