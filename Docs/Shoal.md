# Shoal · UE 5.9

Run `bash Play.sh --shoal` in the extracted Linux player, or press **F7** in the sample. Click the water. In **Impact**, press **Enter** to see a single drop. Try **Still water**, pause, click and step once to separate the disturbance from the incoming tide. A moored float can react to waves, but it does not push itself with its own wake.

| Control | Action |
| --- | --- |
| Left click / drag | Click for a single impact. Drag to push a bow wave ahead and leave a trough behind. Dry land and sky do nothing. |
| Right drag / wheel | Look around / zoom. Select the lens again to reset framing. |
| V or 1–6 | Shore, Float, Aerial, Drift, Impact, Wash. Drift and Wash move with the water clock. |
| Space / F5 | Play or pause / pause and advance exactly 1/60 s. |
| Enter / R | Drop / restart the current setup. |
| O | Cycle the drawing budget: linked → low → medium → high → linked. The water keeps running and a paused frame stays paused. |
| B / M | Restart with swell or still water / restart with or without the mooring and its wake. |
| F2 | Restart at low, medium or high detail. The depth and local wave grids both change. |
| L | Switch between daylight and dawn without resetting the simulation. |
| H / P | Hide or restore controls / save a clean PNG. `bash Play.sh --stills` opens the folder. |
| Esc / F7 | Return to the lab. |

By default **linked** follows F2. For the same simulation with cheaper rendering, press **O** once. It changes water tessellation, relief, reflection and splash geometry, not the sampled water, buoy, spray trajectories or clock. At launch `-AFQuality=1` through `3` select the solver budget; `-AFOptics=1` through `3` override the renderer. `-AFOptics=0` links them again.

**A lighter launch:** `bash Play.sh --shoal --lite --compact`. Start here on a slower Vulkan system. Direct Shoal launches defer the characters, wardrobes and movement clips until you first return to the lab. That first return can take a moment. If reported graphics headroom is tight, the room can use fitted hair and probe lighting for this session without changing your saved preferences. If even that estimate does not fit, Shoal stays open: free graphics memory, then press **F7** to retry, or **Esc** with the warning visible to quit. The estimate is not a GPU reservation. If a necessary rig, outfit or motion clip is unavailable, the coast stays playable. Restore the missing inputs and retry with **F7**. A photo confirmation briefly replaces the hint, but the **Retry** button stays visible. The solver runs on CPU; the Unreal player still requires a supported GPU. For a world with no viewport, use the separate plugin kit, not this player.

## Make a clean clip

In the Linux player folder, with Python 3.11+, FFmpeg with libx264 and ffprobe installed:

```sh
python3 Film.py dawn ../Dawn
python3 Film.py cove ../CoveVertical --portrait --seconds 8
python3 Film.py wash ../FirstLight --light dawn --seconds 5
python3 Film.py impact ../Drop --seconds 3 --fps 60 --keep-frames
```

Choose a **new folder** each time. On hybrid Linux, prefix a command with `prime-run` if that is how you select the GPU. Use `--plan` to inspect the exact settings without launching or writing. The source project provides the same tool as `Tools/Water/film.py`; pass `--player /path/to/Afterform-Linux` after cooking. This tool runs a local off-screen player. It does not publish or upload anything.

- Shots: `dawn`, `cove`, `impact`, `float`, `wash`, `overhead`. Only `float` keeps the buoy. `impact` is a close-up over still water. `overhead` also drops a disturbance, over a moving sea.
- `--light day` or `--light dawn` overrides the lighting without changing the lens or water. By default only `dawn` uses sunrise lighting.
- `--portrait` uses its own 9:16 lens, not a crop. `--size 720` selects the short side in pixels (default 1080; also 1440 or 2160). `--fps 24`, `30` or `60`; `--seconds 1` through `15`; optional `--start` is the initial simulation tick, 0 to 2400. `--detail low`, `medium` or `high`; optionally override drawing with `--optics low`, `medium` or `high`.
- For a comparison, keep the same build, device, camera, light, start tick and frame rate. The offline camera resets its temporal history during warm-up and uses the film cadence instead of the time spent saving each PNG. `film_views` in `report.json` must equal the frame count. It does not change live play or the simulation, and does not guarantee identical pixels across devices.
- Share `Shoal.mp4` or `Cover.png`. Keep `Take.json`, `report.json` and `water.csv` with your master. They describe the build, launch settings and simulation, not real-time game performance. `--keep-frames` preserves the lossless PNG sequence under `Frames/`. Its `frames_sha256` identifier is SHA-256 over the binary SHA-256 digests of all PNGs in frame order. The recording is silent. Allow space for intermediate frames even when not keeping them.

## How to change the scene

The game supplies the live station, bed, camera, inputs, colour, optics and delivery. The plugins do not load this map. The display reads a snapshot. Vertex displacement follows the water field; fine wind ripples, light patterns, the splash curtain and passive beads are visual detail, not extra water volume. The shore solves depth and horizontal transport, not breaking surf in 3D. A local perturbation patch is overlaid, not fed back into that mass balance.

`ShoalRunup.h` is a game-side example of a passive effect. It tracks the last crest along wettable cells facing rock and lets a dark, reflective tide mark drain down the exposed face. The display packs this history beside the wake in the same texture, but reads it on the **shore** grid. It cannot change the measured water level, push the float, or generate water. `-AFNoRunup` turns off this history for comparison; direct water contact still shades the rock.

`ShoalMooring.h` shows how a game can add behaviour without editing any plugin. The spherical buoy's heave still comes from `sphereLoad`. The game samples horizontal drag at each fixed step, models a small tilt against a weighted keel and passes the same axis to the painted mesh and its reflected and refracted images. The short bow ripples are optical detail driven by the current, not another impulse or a rigid-body boat simulation. `-AFNoTrim` holds the paint upright. `-AFNoCollar` removes only the extra contact detail; `-AFNoFloat` disables the body and its wake.

For a custom take, the player's native flags include `-AFShoal=3` (zero-based camera), `-AFDawn`, `-AFNoFloat`, `-AFCalm`, `-AFQuality=1` through `3`, `-AFNoSpray`, `-AFNoFoam`, `-AFOpenBed` (physical test without the rock survey) and `-AFPass=1` for reflected light, `2` for transmitted light, `3` for air / film / depth and `4` for a no-rock-reflection control. High detail also captures the two rock families from a mirrored camera; `-AFNoMirror` substitutes the survey approximation. Medium and low approximate reflections from the same surveyed rock boundaries, with up to seven and five probes respectively. Neither draws a second scene. These passes are inspection aids. Use the normal pass, `0`, for footage. Do not combine a numeric lens with `--shoal`, which already selects the first lens.

For engine authors: rebuild the contour and bed from the shipped survey with `python3 Tools/Water/make_shoal.py SourceArt/Shoal --only contour` and `python3 Tools/Water/bed.py` (NumPy, SciPy, Pillow and OpenCV). The two scans and lighting sources are credited in `Credits.md`. The archive contains the prepared artwork; the raw Poly Haven downloads used by the optional authoring tools are not required to run it. After changing material code, run `bash Tools/ue.sh Water/import_shoal` then `bash Tools/ue.sh Water/check_shoal` in a working copy. Set `AF_IMAGES=1` for an intentional texture reimport. A commandlet alone does not compile the live shaders: run the game and check the rendered result as well.
