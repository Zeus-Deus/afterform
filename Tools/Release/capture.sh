#!/usr/bin/env bash
# Recreate polished examples from an extracted Linux build. A full run writes thousands of PNGs.
set -euo pipefail
cd "$(dirname "$0")/../.."
export BUILD_ROOT=${BUILD_ROOT:-$PWD/Saved/Build/Linux}
export OUTPUT_ROOT=${OUTPUT_ROOT:-$PWD/Saved/ReleaseQA}
export AF_MOVIE_TAKES=$OUTPUT_ROOT/Saved/Takes
PY=${PY:-python3}
phase=${1:-all}
[[ $phase == all || $phase == takes || $phase == media || $phase == check || $phase == plan ]] || { echo "Choose all | takes | check | media | plan";exit 2; }
if [[ $phase == plan ]];then exec "$PY" Tools/Release/takes.py --plan;fi
if [[ $phase == all || $phase == takes ]];then
    [[ -f $BUILD_ROOT/Afterform.sh ]] || { printf 'Set BUILD_ROOT to your absolute extracted Afterform-Linux folder.\n';exit 2; }
    "$PY" -u Tools/Release/takes.py "${@:2}"
    if [[ $phase == takes ]];then exit 0;fi
fi
D=$AF_MOVIE_TAKES
if [[ $phase == all || $phase == check ]];then
    "$PY" Tests/test_run_index.py "$OUTPUT_ROOT" "$BUILD_ROOT"
    "$PY" Tests/test_all_takes.py "$D"
    "$PY" Tests/test_response_labels.py
    "$PY" Tests/test_version.py
    "$PY" Tests/test_glove_take.py "$D"
    "$PY" Tests/test_glove_colour.py "$D"
    "$PY" Tests/test_cap_views.py "$D"
    "$PY" Tests/test_wardrobe_frames.py "$D"
    "$PY" Tests/test_room_cut.py "$D/KitsCleanHDR" "$D/KitsCleanLumen" "$D/KitsWetLumen" "$D/Dressing" "$D/FramesHDR" "$D/FramesLumen"
    "$PY" Tests/test_crease.py "$D/Depth" "$D/Plain"
    "$PY" Tests/test_depth_take.py "$D/Depth"
    "$PY" Tests/test_forward.py "$D/Depth"
    "$PY" Tests/test_repeat_take.py "$D/Retest"
    "$PY" Tests/test_replay_cursor.py "$D/Retest"
    "$PY" Tests/test_relight_take.py "$D/Relight"
    "$PY" Tests/test_illumination.py "$D/FramesHDR" "$D/FramesLumen"
    for tag in mist_views pool_timing groom_views strand_pigment pupil_response portrait_aim expression_take eye_render brow_take light_looks rim_light return_hud all_finishes wet_gestures;do
        "$PY" "Tests/test_$tag.py" "$D"
    done
    "$PY" Tests/test_takes.py perf "$D/TimeLite"
    "$PY" Tests/test_sweep.py "$D/Sweep"
    "$PY" Tests/test_shadow.py "$D/Trials"
    for t in TouchTools ObserveHD Glove;do "$PY" Tests/test_observe.py "$D/$t"; done
    for n in SoloNeural SoloSpring; do "$PY" Tests/test_paired.py "$D/SoloBare" "$D/$n";done
    for pair in 'perf TimeHDR' 'perf TimeLumen' 'rooms Dressing' 'kits SoftLimits' 'walk Trials' 'walk Motion' 'off SoloBare' 'on SoloNeural' 'on SoloSpring';do
        read -r mode take <<<"$pair";"$PY" Tests/test_takes.py "$mode" "$D/$take"
    done
    if [[ $phase == check ]];then exit 0;fi
fi
mkdir -p Saved/Lab/{Cache,Previews} Dist
"$PY" -m fontTools.subset SourceArt/Interface/Inter.ttf --unicodes='U+0020-007E,U+00B0-00BB,U+00D7,U+2010-202F,U+2190-2199,U+2212' --layout-features='kern,tnum,liga' --name-IDs='0,1,2,4,5,6,13,14' --flavor=woff2 --output-file='Saved/Lab/Cache/InterLab.woff2'
"$PY" Tools/Release/capture_tiles.py "$AF_MOVIE_TAKES/TouchTools"
"$PY" Tools/Release/build_guide.py "$AF_MOVIE_TAKES/TouchTools"
"$PY" Tests/test_guide_detail.py Docs/Start.html "$D"
"$PY" Tests/test_guide_photos.py Docs/Start.html "$D"
"$PY" Tests/test_guide_variants.py Docs/Start.html "$D"
"$PY" Tests/test_guide_looks.py Docs/Start.html "$D"
"$PY" Tests/test_guide_detail_zoom.py Docs/Start.html
"$PY" Tests/test_guide_labels.py Docs/Start.html
"$PY" Tests/test_guide_advance.py Docs/Start.html
"$PY" Tests/test_guide_release.py Docs/Start.html
"$PY" Tests/test_guide_pair_timing.py Docs/Start.html
"$PY" Tests/test_guide_synchrony.py Docs/Start.html
"$PY" Tests/test_guide_handoff.py Docs/Start.html
"$PY" Tests/test_quickstart.py
cp Docs/Start.html Dist/Afterform-Guide.html
"$PY" Tools/Release/boards.py
"$PY" Tests/test_hand_reference.py "$D" Dist/Afterform-Hand.jpg
"$PY" Tools/Release/controls_card.py "$D" Dist/Afterform-Controls.jpg
"$PY" Tests/test_controls_card.py "$D" Dist/Afterform-Controls.jpg
"$PY" Tools/Release/depth_board.py "$D/Depth" Dist/Afterform-Depth.jpg
"$PY" Tools/Release/relight_board.py "$D/Relight" Dist/Afterform-Relight.jpg
"$PY" Tools/Release/repeat_board.py "$D/Retest" Dist/Afterform-Repeat.jpg
"$PY" Tests/test_comparison_labels.py "$D/Retest"
"$PY" Tools/Release/pool_board.py "$D" Dist/Afterform-Water.jpg
"$PY" Tools/Release/strand_board.py "$D" Dist/Afterform-Strands.jpg
"$PY" Tools/Release/eye_board.py "$D" Dist/Afterform-Eyes.jpg
"$PY" Tests/test_closeup_boards.py "$D" Dist
"$PY" Tools/Release/photo_board.py "$D" Dist/Afterform-Photo.jpg
"$PY" Tests/test_photo_board.py "$D" Dist/Afterform-Photo.jpg
"$PY" Tools/Release/hand_compare.py "$D" Dist/Afterform-Hands.mp4
"$PY" Tests/test_hand_film.py "$D" Dist/Afterform-Hands.mp4
"$PY" Tools/Release/tour.py --stills
"$PY" Tests/test_tour_coverage.py
"$PY" Tests/test_tour_guidance.py "$D"
"$PY" Tests/test_tour_ink.py "$D"
"$PY" Tests/test_tour_photos.py "$D"
"$PY" Tools/Release/tour.py
"$PY" Tests/test_tour.py
"$PY" Tools/Lab/pair_film.py "$AF_MOVIE_TAKES/SoloBare" "$AF_MOVIE_TAKES/SoloNeural" Dist/Afterform-Comparison.mp4
"$PY" Tests/test_matched_film.py "$D" Dist/Afterform-Comparison.mp4
if [[ -n ${AF_INPUT_RUN:-} ]];then
    : "${AF_LIVE_RUN:?Set AF_LIVE_RUN to the separate live_proof input directory for the release audit.}"
    "$PY" Tests/test_relight_guard.py "$AF_INPUT_RUN/Lights"
    "$PY" Tools/Release/desktop_record.py "$AF_INPUT_RUN"
    "$PY" Tools/Release/step_board.py "$AF_INPUT_RUN" Dist/Afterform-Step.jpg
    "$PY" Tools/Release/input_board.py "$AF_INPUT_RUN" Docs/Images/Input-checks.jpg
    "$PY" Tools/Release/live_film.py "$AF_LIVE_RUN" Dist/Afterform-Live.mp4
    "$PY" Tools/Release/live_evidence.py "$AF_LIVE_RUN" Dist/Afterform-Live.mp4 "$OUTPUT_ROOT"
    "$PY" Tools/Release/evidence.py "$D" "$AF_INPUT_RUN"
    "$PY" Tests/test_doc_metrics.py
    "$PY" Tests/test_evidence.py
fi
