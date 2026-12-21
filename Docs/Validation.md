# Verifying the lab

## Shoal and portable water · 0.9

The [water checks](Hydro.md) exercise the CPU library, browser module and isolated Unreal consumers. The [Shoal guide](Shoal.md) covers the playable sample and film commands. Run `python3 Tests/Shore/test_shoal_film.py --player /path/to/Afterform-Linux --take /path/to/Dawn` against the extracted player and a new take. This checks build identity, light, lens, timing, media and any retained frame sequence. It does not measure live frame rate.

For renderer changes, use matched physics and camera settings. On a completed **editor** take run `python3 Tests/Shore/test_render_log.py --shoal player.log` for material errors, startup, finish and shutdown. For an interactive Editor session use `--interactive-shoal` instead: every visit must close before a clean exit. This is not a recording check. Shipping builds may omit those logs; use their measured traces and decoded frames. `test_shoal_budget.py` compares three optics settings with identical simulation traces; `test_shoal_optics.py` compares shoreline foam with the clean and field views; `test_shoal_spray.py` compares the same drop with and without airborne detail. `test_shoal_runup.py wet bare --still-pair calm control` checks exposed rock, highlights and the absence of a false stripe in still water. Use the Float camera at high detail without the buoy, 1280×720, day, 30 Hz, start tick 92, 56 warm-up frames. Compare 32 swell frames with and without `-AFNoRunup`, then four frames per control with `-AFCalm`. See the tests in `Tests/Shore/` for the expected sizes and start ticks. These are sample-scene checks, not a physical validation of breaking surf.

To check the moving float, record the same Float shot at dawn, high detail, 1280×720 and 30 Hz, with a start tick of 90 and 56 warm-up frames. Compare 32 swell frames with `-AFNoCollar` and `-AFNoTrim` controls independently. For a negative control use four frames with `-AFCalm`, then add both switches. Repeat the active shot from a fresh process with 73 warm-up frames. Run `python3 Tests/Shore/test_shoal_mooring.py active bare --upright fixed --repeat second --still-pair calm control` on the six takes. The repeat must match the physics, resolve the same wavelets and include a film view for each frame. The local differences must fall away with the current. `CoveMooring.cpp` tests the underlying angular response separately.

For Linux input QA, `Tests/Desktop.py` creates a private X display. Use a fresh `AF_QA` for each case. With `AF_TEST=shoal`, set `AF_POINTER_TEST=1` for panel occlusion and crossing a mode switch with a button still down. With `AF_TEST=shoal_entry`, set `AF_ROOM_TEST=light`, `wait` or `lite` for a capped first return, a blocked retry or the player’s `--lite` path. These check policy branches, not physical GPU exhaustion. The non-rendering `python3 Tests/Shore/test_capture_exit.py --editor /path/to/UE/Engine/Binaries/Linux/UnrealEditor` requires a built editor target and bubblewrap. It masks a motion file inside a private mount namespace: water capture must still work, a capture needing that rig must fail promptly. With the same Editor build, Vulkan, Xvfb and the desktop test dependencies, `python3 Tests/Shore/test_shoal_recovery.py` exercises a disposable project with a broken motion clip. It checks two refused entries, a photo, Escape, and an in-session retry after the test restores the clip.

## Halter update · 0.6.1

The new Mira outfit is kit 4: a non-default blue-and-white striped string halter inspired by the generated concept. The plugin and the other eight outfits retain their existing content. Use `python Tests/test_halter.py` to check the four material maps and the authored triangle/string pattern. In a built editor run `bash Tools/ue.sh Lab/check_mist` to check all nine optical controls and `bash Tools/Lab/blender.sh check_blends` to check the five Mira wardrobe drivers and four Theo drivers. The additional front/back plates in [the wardrobe](Start.html#studio) show this release. The other comparison examples and benchmark data below are the original **0.6.0 baseline**, not measurements of a new 83-take run. Its byte-exact guide is retained at [Base060/Start.html](Base060/Start.html).

The add-on records are in `Halter/`: `Index.json` ties the material maps, new guide and pool images to the tested player files. The matching live CSV contains a grip and release in the new kit. To test the guide, run `python Tests/test_guide_halter.py Docs/Start.html Docs/Halter/Grab.csv` with Chromium and the test dependencies installed. To repeat the private input checks use fresh `AF_QA` storage and `AF_TEST=halter`, then `AF_TEST=halter_restore` with that same storage, as in `Tests/Desktop.py`.

## Base release · 0.6.0

The reports below came from the packaged Linux game. The two sides of the comparison are not different takes from different art assets. The game used identical animation and profile inputs, and the camera and illumination were held fixed. This is a visual animation study. The numbers are **not** predictions about impacts on a real person.

## Release checks

The [capture plan](Validation/Capture.json) identifies the shipping executable, game script and all five Unreal packs by SHA-256. The 83 takes include 18,865 rendered frames, of which 9,685 were saved as PNGs. The timing runs and broad contact sweep deliberately omit image readback. [Evidence.json](Validation/Evidence.json) ties those reports, CSV files, illustrations and three edited videos to the same player, plus the guide and a separate continuous window recording. `LegacyMotion.csv` is intentionally an old compatibility sample. No personal profiles or original camera footage are included.

| Check | Result | Recorded evidence |
|---|---|---|
| Projected hand gestures | 180/180 contacts reached their intended region with nonzero response. Two athletes × two body presets × nine regions × five tools. Clothing rotated across the cases. | [Sweep](Validation/Sweep.json) |
| Contact readout | Five tools; peak distance in the HUD agrees with the exported samples within 0.001 mm in the scripted check. | [Report](Validation/TouchTools.json) · [CSV](Examples/Contact.csv) |
| Glove / compact cursor | Identical simulation CSV in both views: 1,307 samples and 475 real frames per view. The cooked glove has a distinguishable silhouette and textile colour in every gesture. | [Two views](Images/Afterform-Hand.jpg) · [Glove](Validation/Glove.json) |
| First hover and pause | A new player sees the 3D glove. Both Ctrl keys clear the hand without breaking the grip. Frozen exports matched byte for byte. F5 and the Step button advanced four solver samples at normal speed and in slow motion. | [Frame step](Images/Afterform-Step.jpg) · [Input summary](Validation/Desktop.json) |
| Water and fabric | Matching dry and wet passes for all eight outfits and all five gestures. Opacity, edge masks and position have no wetness input. Only colour, normal, roughness and specular response change. | [Pool](Images/Afterform-Water.jpg) · [Dry](Validation/KitsCleanLumen.json) · [Wet](Validation/KitsWetLumen.json) · [Glove](Validation/GloveWet.json) · [Graph check](../Tools/Lab/check_mist.py) |
| Hair | Matched fitted / strand portraits from both sides, front and studio. The cap suppresses the overlaid strands. The styled curves follow the head; they do not simulate independent motion. | [Pair](Images/Afterform-Strands.jpg) · [Angles](../Tests/test_groom_views.py) · [Ear clearance](../Tests/test_groom_margin.py) |
| Eyes and expression | Shade and bright portraits differ in key power, not exposure or head pose. Matched fixed-pupil control renders isolate the change to both eyes. A separate pair tests facial motion under effort. | [Mira](Validation/MiraBright.json) · [Theo](Validation/TheoShade.json) · [Pupil check](../Tests/test_pupil_response.py) · [Expression check](../Tests/test_expression_take.py) |
| Time back below 1 mm | For five tools, signed grip and same-input repeats, each completed return is measured at 120 Hz. The live readout is compared against the captured samples, including the first and repeated presses. | [HUD test](../Tests/test_return_hud.py) · [Threshold](../Source/Afterform/ReturnWindow.h) |
| Photo lights | Matched camera and pose, four live light setups on both athletes. The preset button and F6 work when paused. Both walking previews keep the same contact triangle while cycling through all four lights without moving the mouse. On-screen labels, saved dials, room changes, reload, reset, export and clean PNGs are checked in the installed app. | [All eight views](Images/Afterform-Photo.jpg) · [Window](Validation/MiraWindow.json) · [Rim](Validation/TheoRim.json) · [Setup test](../Tests/test_looks_live.py) · [Held contact](../Tests/test_moving_lights.py) |
| Facial detail | Each athlete has a fitted scattering profile and moving brows. A second render holds the brows still and a third disables the iris correction. The tests compare the matching traces, eyes and face, rather than judging by material flags alone. | [Brows](../Tests/test_brow_take.py) · [Iris](../Tests/test_eye_render.py) · [Skin](../Tools/Lab/check_complexion.py) |
| Cold room changes | Tested the first rendered frame in each room, not just settled frames. Project settings request the actual mesh on the first frame even if the driver is still preparing a rendering pipeline. This favours a possible first-use hitch over a blank frame. | [Cut test](../Tests/test_room_cut.py) · [Project setting](../Config/DefaultEngine.ini) |
| Signed grip | Wheel input reversed the same held point from +31.3 mm to −30.5 mm in a fixed side view. The interactive test also held position and depth while orbiting. | [Grab sequence](Images/Afterform-Depth.jpg) · [Side view](Examples/DepthSide.csv) · [Pointer export](Examples/Depth.csv) · [Held orbit](Examples/Orbit.csv) |
| Local fabric relief | Two runs had equal pose and control measurements. Extra shading appeared locally while the fabric was loaded and faded on release. This is a material normal, not simulated cloth geometry. | [Enabled](Validation/Depth.json) · [Control](Validation/Plain.json) · [Test](../Tests/test_crease.py) |
| Repeat | A 104-step push was replayed on the same triangle. Firmness 9 vs 91 gave 27.4 vs 17.6 mm peak animated travel. Additional mouse recordings cover the other tools. | [Trace overlay](Images/Afterform-Repeat.jpg) · [Scripted](Examples/Repeat.csv) · [Grab](Examples/GripRepeat.csv) · [Short gestures](Examples/Impulses.csv) |
| Relighting and portraits | Rotating the key, changing power and warmth, and resetting the room changed the rendered face with constant camera exposure. Clean stills were tested both from F9 and the UI. [Projection checks](../Tests/lighting_alignment.py) track the paused subject independently of translucent controls. [Negative controls](../Tests/test_relight_guard.py) must reject a shifted frame and a changed room. | [Light sweep](Images/Afterform-Relight.jpg) · [Dial data](Examples/Light.csv) · [Eye-focus camera](Images/Afterform-Portraits.jpg) |
| Desktop input | The extracted Linux build was launched on an isolated X display with real X11 pointer and keyboard events. All five tools appeared in the exported trace. Independent profile and wardrobe values returned after closing and reopening the application. | [Run summary](Validation/Desktop.json) · [Screenshots](Images/Input-checks.jpg) · [Desktop CSV](Examples/MouseInput.csv) |
| Controls and movement | Both actors walked, ran, jumped and changed world position. Both were exercised in all four outfits. | [Motion](Validation/Motion.json) · [Wardrobe](Validation/Dressing.json) |
| Foot contact | Support samples account for shoes vs. bare feet, motion height and airborne phases. Shadow strength falls away during flight. | [Run and jump](Validation/Trials.json) |
| Geometry | 192 simultaneous endpoint / clothing-geometry combinations per athlete. No checked triangle reversed its rest orientation. This is not a continuous self-intersection proof. | [Test](../Tests/test_corners.py) |
| Lighting | HDR and Lumen passes across both athletes, all four rooms, all eight outfits, per-frame measured differences in the scene, stable UI. | [HDR](Validation/FramesHDR.json) · [Lumen](Validation/FramesLumen.json) |
| Neural vs. animation only | At 1,440 identical head-position, gait-phase and time samples, all 27 regional components were zero when switched off. Every region moved when enabled. The image check sampled 120 frame pairs. | [Measurements](Validation/SoloNeural-paired.json) |
| Spring vs. animation only | Same comparison with the separate coupled spring reference. | [Measurements](Validation/SoloSpring-paired.json) |

The reports use bit masks for coverage: `athletes=3` means both actors, `kits=255` means all eight actor/kit combinations and `regions=511` means all nine regions. `peak_cm` is the maximum regional displacement, while `max_local_cm` and `local_peaks` describe local hand response (cm and mm respectively). The five values in `local_peaks` are Tap, Push, Grab, Slap, Punch. `jump_cm` is a root-motion diagnostic, not measured jump height.

Identical pose and light settings do not imply identical pixels: Lumen can vary across launches, especially on the Track walls after a cut. The [finish check](../Tests/finish_signal.py) compares fine detail and the fraction of strongly changed pixels on the athlete with background samples on **both** sides. A [negative control](../Tests/test_finish_control.py) uses a second dry run to distinguish that variation from an actual change in finish. The separate pool comparisons also check the movement and synchronization of the water. For the [iris control](../Tests/test_eye_control.py), compare an independent, unchanged lens-on run with the lens-on / lens-off pair. The comparison checks the same gaze, eyelids, brow, lighting, pose and simulation and must exceed repeat-render drift around **both** eyes.

The [control reference](Images/Afterform-Controls.jpg) shows five unretouched details from the gloved take. The [plate check](../Tests/test_controls_card.py) verifies the crops, shortcuts and caption boundaries.

The app and guide also ran from an extracted installation path containing a space. There were 18 input checks and three launcher modes over 28 launches; eight clean PNGs were verified. The extracted files still matched the ZIP after play. The launcher was exercised in standard, compact and fullscreen modes, with the XDG data folder separate from the install. The desktop CSV is from a different sequence than the five examples embedded in the guide, so the peaks differ. It was loaded back into the extracted HTML inspector. The inspector rendered without external requests and showed all five peaks rounded to a tenth of a millimetre.

## A clear view of the rebound

[Open the side study](Rebound.html) and turn on **Resting outline**. Drag across the image or use **← / →**. **Pull** shows the last outward frame before the wheel direction changed; **Press** shows the last held frame before letting go. **Rebound** shows the first saved frame past neutral, and **At rest** shows the final frame. The white dashes trace the edge of the shirt in that final frame. They are an image reference, not a reconstruction of the surface underneath the garment.

This is one additional private-display session, not an extra pass in the 83-take plan or in the 28-launch suite. The [driver](../Tests/SideProfile.py) selects Grab, focuses the camera and orbits while holding a point on Mira's training top. While paused it reverses the requested depth, advances 12 frames, releases and advances another 12. It saves **F9** and **E** at every stop. Each of the 25 images is a lossless crop of a separate saved PNG. [The study index](Side/Side.json) records the exact player hashes, the zero-based trace row for each image, the original PNG hash and each paused export hash. [The final export](Side/Trace.csv) contains the lead-in as well as the 97 solver samples spanning the images. Every earlier CSV is an exact prefix of it.

The clock starts at the **first unheld sample**, not the preceding image. The marked last held image is one 120 Hz tick before release. The first free image is three ticks after release. Arrow steps move four solver ticks, or 1/30 s. The signed value is the simulated displacement along the surface normal. The time to settle uses the full travel, not the first crossing of zero. [The verification](../Tests/test_side_profile.py) also tracks the visible shirt edge in the original PNGs; screen pixels are not converted to millimetres. [The offline browser check](../Tests/test_side_viewer.py) compares every decoded crop to its source, tests the time and graph cursor, and downloads the unchanged CSV.

## The uninterrupted grab

`Afterform-Live.mp4` is a separate application-window test. [X11 events](../Tests/LiveProof.py) move the mouse and press keys in the installed game. The camera moves **while the point is held**. The video keeps every recorded frame in order; captions occupy an added strip below the window. It is an automated input test, not a person operating the controls. [Live.json](Validation/Live.json) identifies the capture, film, player and [matching CSV](Examples/Live.csv). The measurement file is the game's rolling clock, not a video timecode. Pausing and stepping intentionally separate the two.

In this test, only Firmness changed between the two input sequences. Both used the same anchor and 776 held samples. Moving the camera did not add sideways drag. The results describe animation, not real tissue properties:

| Trial | Firmness on the slider | Peak local travel | Below 1 mm after release |
|---|---:|---:|---:|
| Original | 5 | 38.8 mm | 183 ms |
| Enter repeat | 95 | 23.9 mm | 125 ms |

Drop the CSV into [Inspect motion](Start.html#inspect), select either **Grab** and use **Release** and **Below 1 mm**. The second button uses total travel and skips earlier zero crossings. See [the threshold definition](Contact.md). If a new contact interrupts the trace or the export ends before the surface settles, the inspector omits that estimate.

## Rendering performance

Linux x86-64, NVIDIA RTX 4060 Laptop GPU, driver 620.85.02. Shipping, Vulkan, 1920×1080, the Track scene with two copies in Compare mode. Each run warmed up for 144 frames and timed 1,440 frames without screenshot readback. The app integrates in 1/120 s simulation steps independently of render rate.

| Lighting | Mean frame rate | Median frame | 95th percentile | 99th percentile |
|---|---:|---:|---:|---:|
| [HDR](Validation/TimeHDR.json) | 93.79 fps | 10.65 ms | 11.77 ms | 12.48 ms |
| [Lumen](Validation/TimeLumen.json) | 74.35 fps | 13.42 ms | 14.94 ms | 15.95 ms |
| [Lite](Validation/TimeLite.json) | 120.80 fps | 8.26 ms | 8.96 ms | 9.42 ms |

HDR and Lumen use the strand layer on the test GPU. Lite uses HDR with fitted hair only. **F4** controls hair detail separately from the lighting mode.

These are warm, offscreen engine timing samples on the build machine, not a promise of displayed frame rate, first-launch performance or a benchmark of your hardware. Capture mode that writes PNGs is much slower and advances at fixed simulated time. Changing lighting or environments may incur a first-use hitch.

## What was trained

The [teacher](../Tools/Training/fem.py) solves small-strain synthetic elastic patches, with a constrained attachment and different deep/outer properties. The [training code](../Tools/Training/train.py) distills the responses into a 2,738-parameter network. It takes region, size, firmness and support, and predicts coefficients for three stable modes on each of three axes. Damping changes the integrator directly. State carries displacement and velocity between frames.

4,096 training profiles, 256 validation profiles, 768 held-out profiles. The native implementation was checked against the exported weights, a time-domain pulse and separate multi-axis waveforms. The [multi-axis test](../Tools/Training/waveforms.json) reports median relative L2 error 0.00441 and 95th percentile 0.01314 on the synthetic reference. The [pulse test](../Tools/Training/impulse.json) uses the same restricted regime. These small-signal results are neither a validation of hand contacts nor a fidelity score against humans or another artist’s demo. The local point response, joint balance, rendering, garment masks and large-amplitude limits are separate authored mechanisms.

## Repeat the checks

Run in the root of a fresh source extraction. The packaged game itself needs none of these Python tools.

```bash
# C++20 standalone tests, no editor or Python dependency
bash Tests/test.sh

# Optional analysis environment; install the test dependencies in a dedicated venv.
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r Tests/requirements.txt
python Tests/verify_art.py
python Tests/test_docs.py
python Tests/test_evidence.py
python Tests/test_side_profile.py Docs/Side Docs/Validation/Capture.json
python Tests/test_side_viewer.py Docs/Rebound.html Docs/Side
python Tests/test_live_evidence.py
bash Tools/Release/browser_qa.sh           # needs a local Chromium executable
python Tests/test_guide_inputs.py          # drag-and-drop and measured peaks
python Tests/test_distribution.py .       # needs zstd

# Optional: recheck the learned coefficients and synthetic teacher.
python -m pip install torch --index-url https://download.pytorch.org/whl/cpu
PY="$VIRTUAL_ENV/bin/python" bash Tools/Training/reproduce.sh --validate
```

`Tests/verify_art.py` uses a compact fixture extracted into a temporary verification directory, checks input hashes against the delivered assets, and runs all geometry, motion, support, hairline and face-map checks. It does not write into the packaged game. The fit tests include interpolated hairline clearance and alpha-filtered eyebrow samples. The original, unprocessed CMU motion files are not included. `--validate` re-creates the synthetic data and reports in the source checkout. `--retrain` also replaces the learned constants, so run that only in a disposable copy and then rebuild.

To drive an extracted game in a private X display, install Xvfb, xauth, the Python test requirements and a working Vulkan driver. Point `app` to the absolute extracted `Play.sh` file. Choose a new run name. `XVFB` may be set to the absolute Xvfb binary if it is not on PATH. The test refuses to overwrite a run, uses a private X authority file and launches the player with an isolated home for the settings.

```bash
app=/path/to/Afterform-Linux/Play.sh
PY="$VIRTUAL_ENV/bin/python" bash Tools/Release/desktop_qa.sh "$app" NewRun

# Optional uncut window proof: also needs FFmpeg with x11grab and libx264rgb.
# This uses only the fresh authenticated Xvfb window, not a desktop session.
AF_QA=NewGrip AF_TEST=live_proof python Tests/Desktop.py "$app"
python Tests/test_live_proof.py Saved/Lab/NewGrip
python Tools/Release/live_film.py Saved/Lab/NewGrip Saved/Lab/Grip.mp4

# Optional stepped profile: 25 clean stills plus paused CSV snapshots, in a new directory.
AF_QA=NewProfile AF_TEST=side_profile python Tests/Desktop.py "$app"
# Use the matching player's Run.json instead of Capture.json for a new build.
python Tools/Release/side_study.py Saved/Lab/NewProfile/Study Docs/Validation/Capture.json Saved/Lab/Profile.html
python Tests/test_side_viewer.py Saved/Lab/Profile.html Saved/Lab/NewProfile/Study
```

Recreate the broad contact sweep, without saving screenshots:

```bash
export BUILD_ROOT=/path/to/Afterform-Linux
export OUTPUT_ROOT="$PWD/Saved/Check"
WARM=60 WIDTH=960 HEIGHT=540 RATE=30 bash Tools/ship_take.sh Sweep 4860 -AFProbe -AFStage=3
python Tests/test_sweep.py "$OUTPUT_ROOT/Saved/Takes/Sweep"
```

For time comparisons, open [the inspector](Start.html) locally and choose a file from `Docs/Examples`: [no dynamics](Examples/SoloBare.csv), [neural](Examples/SoloNeural.csv), [spring](Examples/SoloSpring.csv). Use the same channel and time for each. The 120 Hz data describes motion in simulation time, even when the visible game is in slow motion. Old motion-only recordings without local travel and shear remain usable; missing contact signals are not reconstructed.

## Capture and release audit

In a clean extraction set `BUILD_ROOT` to the absolute `Afterform-Linux` directory and `OUTPUT_ROOT` to a new writable directory. `bash Tools/Release/capture.sh plan` prints the expected number of images before any capture. The `takes` phase records and hashes each finished shot. `takes --resume` accepts only certified shots from the same executable and camera recipe. Move any partial take aside first. The `check` phase runs the image and measurement checks. `media` also needs FFmpeg, FFprobe, Chromium for separate browser tests and the optional Python environment. It writes the updated guide and media to the current source checkout; use a disposable copy if you want to keep the original examples.

```bash
export PY="$VIRTUAL_ENV/bin/python"
bash Tools/Release/capture.sh plan
bash Tools/Release/capture.sh takes
bash Tools/Release/capture.sh check   # also verifies every file against the capture hashes
# Optional independent controls: two unchanged portraits and the dry wardrobe.
# Write them outside the main run. These are not part of the 83 release takes.
python Tools/Release/control_takes.py "$BUILD_ROOT" "$OUTPUT_ROOT" "$PWD/Saved/VerifyOptics"
# For a new evidence index, first run the three private desktop checks above:
# export AF_INPUT_RUN="$PWD/Saved/Lab/NewRun"
# export AF_LIVE_RUN="$PWD/Saved/Lab/NewGrip"
# export AF_SIDE_RUN="$PWD/Saved/Lab/NewProfile/Study"
bash Tools/Release/capture.sh media
# Optional, make the smaller version with the same chapters:
bash Tools/Release/compact.sh
```

The [subtitle test](../Tests/test_tour_ink.py) samples every chapter before encoding. The 1080p and compact decoders also check the explanation text or channel labels on every frame, separately from image comparisons.

[Chapter ranges](Validation/Chapters.json) give inclusive start and exclusive end frame numbers at 30 fps. The walkthrough has 14 chapters and runs for 84.1 seconds. It uses in-game frames with captions, selected crops and side-by-side views. The guide stores two visual versions of the five gestures, a side-on grab and a repeated push. Intermediate 120 Hz samples get the nearest captured image; no interpolated pictures are presented as actual gameplay. In the enlarged view, the arrow buttons advance through captured images, not equally spaced solver samples. [Compare both pushes](Start.html#repeat) shows 48 frame pairs aligned at contact onset. The readout comes from the fourth solver sample in each frame, not the nearest peak. Contact and Release advance to the first recorded frame that includes that event. A peak or the start of the final settling interval may occur between those frames. Imported CSVs do not contain images. [Frame and measurement checks](../Tests/test_guide_synchrony.py) also cover touch, keyboard and scrubbing.
