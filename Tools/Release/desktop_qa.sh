#!/usr/bin/env bash
# Real Linux input test on a fresh isolated X server per launch. No current-display fallback.
set -euo pipefail
cd "$(dirname "$0")/../.."
app=${1:?Absolute path to extracted Afterform-Linux/Play.sh}
suite=${2:?New name under Saved/Lab}
PY=${PY:-python3}
[[ $app == /* && -x $app && $suite =~ ^[A-Za-z0-9_]+$ ]]
base="$PWD/Saved/Lab/$suite"
[[ ! -e $base ]] || { printf 'Choose a new test folder; existing input profiles must not be reused.\n';exit 2; }
mkdir -p "$base"
unset PYTHONPATH DISPLAY WAYLAND_DISPLAY
run(){
 local case=$1 action=$2 layout=${3:-forced}
 echo "Input: $case / $action / $layout"
 AF_QA="$suite/$case" AF_TEST="$action" AF_TEST_LAUNCH="$layout" timeout 200 "$PY" -u Tests/Desktop.py "$app" 2>&1 | tee "$base/$case-$action.log" | python3 -c 'import sys;s=sys.stdin.read();print(s[-142:]);assert "Return 0" in s'
}
check(){
 local script=$1 folder=$2;shift 2
 "$PY" "Tests/test_$script.py" "$base/$folder" "$@" 2>&1 | tee "$base/check-$script.log" | python3 -c 'import sys;s=sys.stdin.read();print(s[-235:]);assert "PASS" in s'
}
# Keep related save/reload runs together; all other cases get separate writable roots.
run Full all
run Full save
run Full restore
check desktop Full --full
check pointer Full
run Depth depth
check grip Depth
run Orbit orbit_grip
check orbit_grip Orbit
run Repeat repeat
check repeat Repeat
run Impulses impulses
check repeats_short Impulses
run Glove glove
run Glove glove_restore
check glove_live Glove
run Sight sight
check default_hand Sight
check sight Sight
run Freeze step
check step Freeze
run Pool wet
run Pool wet_restore
check mist_live Pool
run Hair strands
run Hair strands_restore
check strands_live Hair
run First first_touch
run First first_restore
check first_touch First --resume
run Caps caps
run Caps caps_restore
check pool_gear Caps
run Lights light_stills
run Lights light_restore
check relight Lights --restore
run Setups looks
run Setups looks_restore
check looks_live Setups
run Walking moving_lights
check moving_lights Walking
run Face headshot
check headshot Face
for mode in standard compact fullscreen; do run "$mode" launcher "$mode"; done
printf 'PASS: input, reload, lighting, stills, garment changes and all three launcher modes.\n'