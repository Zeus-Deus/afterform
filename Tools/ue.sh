#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")/.."
UE=${UE:-$HOME/Applications/UE_5.9/Engine/Binaries/Linux/UnrealEditor-Cmd}
if ! test -x "$UE"; then UE="$HOME/Downloads/UnrealEngine-5.9.0/Engine/Binaries/Linux/UnrealEditor-Cmd"; fi
exec "$UE" "$PWD/Afterform.uproject" -Run=pythonscript -script="$PWD/Tools/$1.py" -nullrhi -nocrashreports -unattended -nosound -NoSplash -stdout -NoP4 -NoLogTimes -ini:Engine:[ConsoleVariables]:Interchange.FeatureFlags.Import.FBX=False
