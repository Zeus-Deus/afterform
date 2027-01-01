# Afterform · User guide

**Unreal Engine 5.9 · Linux x86-64 · 0.12.0**

**Shoal.** Press **F7** or use `bash Play.sh --shoal` for the live [coastal simulation](Hydro.md). Click or drag over the water. Right-drag looks around, the wheel zooms, **V** changes lens, **Space** pauses, **F5** advances one water tick, **B** resets to still water or swell, **Enter** drops an impact and **F2** restarts at a different detail level. **M** restarts with or without the float. **L** changes the light. **H** hides the controls, **P** takes a clean photo. **Esc** returns to the lab. [Six lenses and film export](Shoal.md).

**[Waterline](Waterline.md)** is the character study. Run `bash Play.sh --waterline` or press **F10** from the lab. Try the [recorded comparisons](Waterline.html). The rest of this page describes the original Movement Lab; its guide and historical measurements are preserved.

**Movement Lab: Mira’s blue-and-white striped string halter.** Choose **Blue/white** in Outfit or press **L** once after Two-piece. The top uses two tapered triangle cups, a small center bridge, side landing strings and a white neck loop/ribbon. The low-rise bottom uses matching horizontal bands and white hip ties. It is an authored compatible material pattern on the existing rig, not a purchased or automatically reconstructed garment. Both pieces switch together. Use **6** for the back or **4** for the front. Try **Wardrobe → Halter** in the guide to compare dry and wet from either angle. The older example footage and benchmark tables are from the 0.6.0 base. For the new component interfaces see [integration](Integration.md). The original torso study remains available.

Move two fictional adult athletes, change their proportions and clothing, and test how a point on the moving surface responds to a hand gesture. The controls work on both a walking character and a stationary one. [Open the guide](Start.html) to replay recorded examples, [compare outfits and light](Start.html#studio) or [inspect a CSV](Start.html#inspect). The guide runs offline. The interactive 3D scene is in the Linux player and Unreal project.

## Play first

[Mouse and keyboard reference](Images/Afterform-Controls.jpg) · [Scrub the rebound](Rebound.html) · [Compare two recorded pushes](Start.html#repeat) · [Outfits and lighting](Start.html#studio)

For the packaged application extract all of `Afterform-0.12.0-Linux.zip`. In the extracted `Afterform-Linux` folder:

```bash
bash Play.sh                    # windowed
bash Play.sh --compact          # request 1280 × 720
bash Play.sh --fullscreen
bash Play.sh --lab-guide        # open the original offline guide
bash Play.sh --measurements     # open your CSV folder
bash Play.sh --stills           # open your clean PNGs
```

The playable package needs a Vulkan-capable graphics driver and compatible GPU, not the editor. On first launch, give the shaders a moment to settle. If the scene runs slowly, use **F4** for fitted hair, choose **HDR** instead of **Lumen** with **Y**, or start with `--compact`. The lighting choice is per location. No login, Python setup, model download or online inference is needed.

**A first experiment:** Grab and the 3D glove are on at first launch. Press **2** to walk and **G** to grab. Hover over the upper arm until the marker lights up. Hold the left mouse button and drag sideways. While holding the same point, roll the wheel up to pull out or down to press in. Right-drag to inspect the grip from the side. Release to see the rebound. **C** returns the athlete and camera to the starting spot.

**Watch a release:** Hold **Ctrl** to hide the hand without releasing the grip. Press **P** to pause while pulling, let go of the mouse, then press **F5** for each 1/30 s step. Each step integrates four 120 Hz samples, including in slow motion. Press **P** to resume. [See the rebound](Images/Afterform-Step.jpg).

**Compare two settings:** Press **K**, hold a point briefly, then release. Wait for **Below 1 mm** in the Contact panel. Raise **Firmness** and press **Enter**. You get the two peak distances and return times together. The second pass uses the same point and input, not a recording of the old deformation. For the clearest comparison keep the pose, camera, Force and other material settings unchanged. [See the measured comparison](Images/Afterform-Repeat.jpg). In the [motion inspector](Start.html#inspect), choose **Repeat → Compare both pushes** for a [synchronized replay](Start.html#repeat). Step with **← / →** or drag the shared slider. In the graph, **Release** and **Below 1 mm** jump to the underlying samples.

| Action | Controls |
|---|---|
| Orbit, zoom, adjust height | Right-drag, scroll, middle-drag. **O** also enables left-drag orbit. **Page Up / Down** adjusts height. |
| View | **4 / 5 / 6** front, side, back. **X** focus / return, **F** chase, **C** recenter. |
| Move | **WASD**, **ZQSD** or arrows. **Shift** to run, **Space** to jump. **1 / 2 / 3** preview idle, walk or run in place. |
| Contact | **J** tap, **K** push and hold, **G** grab and drag, **U** slap with a click or quick swipe, **I** punch with a click. During a grab, wheel up / **=** pulls outward, wheel down / **−** pushes inward. Let go to release. Use **Force** to scale the input. |
| Hand display and repeat | **F3** switches between the 3D glove and compact cursor. Hold either **Ctrl** to see past the hand. **Enter** repeats the last gesture for this athlete with the current settings. An amber marker identifies the replay. Keep a hold under 20 seconds to repeat it. |
| Light and frame | **F2** opens the lighting controls. **F6** cycles Room, Window, Dusk and Rim; each remembers its own settings per room. Pause with **P** to adjust the light on a fixed pose. **F8** toggles the eye-focused portrait view in solo mode. **F9** writes a PNG without the controls or hand. |
| Compare | **V** shows animation only on the left and dynamics on the right. Interact with **B**, the copy on the right. **N** toggles neural / spring. The **B key** switches simulation off or on. |
| Change athlete, kit or room | **Tab**, **L**, **M** respectively. **Y** changes lighting for this room. In swim kits **7** toggles the fitted cap. **8** switches wet / dry for this outfit. **F4** changes hair detail. |
| Loose cloth | **9** cycles none, skirt and cape (cape only on Theo). **0** turns the wind on or off. **F1** opens the cowl study: arrows lean the mannequin, drag to pull the skirt, **B** compares both cloth solvers, **Esc** returns. |
| Playback and saving | **P** pause / resume, **F5** step 1/30 s, **T** slow motion, **H** hide controls, **R** reset the current profile, **E** export the last 20 simulated seconds or less, **Esc** save and exit. |

**See the shape change without the glove in the way.** Open [Grip and rebound](Rebound.html), also distributed as `Afterform-Rebound.html`. Try **Resting outline**, **Zoom in**, then **Pull → Press → Rebound → At rest**. Drag across the image or use the arrow keys to step. The picture, signed offset and graph cursor move together. This is a separate offline recording, not the interactive player.

**Inspect the uncut desktop example.** Open [the inspector](Start.html#inspect) and drop in [Live.csv](Examples/Live.csv). It is the same export as `Afterform-Live.csv`, which goes with the short `Afterform-Live.mp4` video. Select **Grab · Repeat** for the dashed original and solid repeat. This is a different test from the built-in **Repeat** example, which uses a push. The recording includes a pause, so video time and simulation time do not advance together.

Use the visible controls if a shortcut differs on your keyboard. With `Play.sh`, profiles, `Measurements/` and `Stills/` live under `${XDG_DATA_HOME:-$HOME/.local/share}/Afterform/Saved/`. `AF_USER_DIR` can override the Afterform directory. In editor play, use the project's `Saved/` directory. **Save profiles** stores both sets of sliders, outfits, swim caps, wet / dry settings, the location, per-room lighting, the tool, hair and glove preferences and selected character. The last gesture, camera position and transient graph are session-only. Contacts resume paused previews. If the hand is inactive, check that dynamics are enabled.

## Bodies, clothing and light

In the offline guide, choose **Wardrobe → Shorts → Finish**, then drag across either picture to switch from dry fabric to wet. Try **Faces → Pupils** to see how the eyes respond to a change in key power. Use the expand arrow on a picture for a larger comparison. Under **Inspect motion**, click a frame and use **← / →** to step through the source capture.

![Mira and Theo in the four athletic kits](Images/Afterform-Wardrobe.jpg)

- Six shape sliders drive different morphs: chest, abdomen, hips, arms, legs and shoulders. The size of each mobile region influences its response. **Firmness**, **Damping**, **Support** and **Response** remain separate controls. Lean, Power and Soft are editable starting points, not anatomical classifications.
- Pick Training (leggings), Shorts (shorts and a cropped top on Mira), One-piece / Jammers or Two-piece / Briefs. Mira also has Halter, with the same initial support as Two-piece. Theo wears a fitted swim vest with his swim bottoms. Race kits start with a silicone cap; the practice suits start without one. Halter also starts without a cap. The cap setting is saved separately per athlete and swim kit. Swim kits switch the shoes off and use barefoot ground contact. Changing kit sets starting Support to 24, 32, 54 or 16 respectively; adjust it afterwards for a controlled comparison. Clothing is a fitted surface with elastic trim, fabric relief, material, shape and footwear changes. The silicone swim caps are separate head-tracked meshes. The skirt and cape on **9** are separate, simulated cloth. See [free-hanging cloth](Garments.md#free-hanging-cloth-experimental).
- [Compare dry and wet](Images/Afterform-Water.jpg). **8** changes the highlights on the skin, the sheen of the fabric and the way water beads catch the light. The finish stays with the current athlete and outfit. It never changes coverage, geometry or the simulation.
- [Compare the lighting modes](Images/Afterform-Lighting.jpg). Track, Daylight, Pool deck and Portrait use movable lights, environment probes, cast shadows and near-ground contact shading. Daylight and Pool deck combine 3D foreground geometry with a panoramic background. Lumen adds dynamic indirect light and reflections. Each athlete has a separate skin scattering profile, with different fine detail on the cheeks and forehead. The iris shader adjusts the viewing ray over a recessed iris. Eye glints follow light direction and the animated head. The models are authored CG characters, not scans or live actors.
- [Four lighting setups](Images/Afterform-Photo.jpg). For a close-up, choose **Portrait**, press **F8**, then **F6** for **Window**. Pause with **P**. Compare **Dusk** and **Rim** on that fixed pose. In the guide, **Wardrobe → F6 lights** lets you drag a divider across either face. This compares real captures of the same HDR room, not a change to the grading of one photo.
- [Relight a pose](Images/Afterform-Relight.jpg). Adjust direction, height, key, fill, rim, warmth and exposure. [Inspect the portraits](Images/Afterform-Portraits.jpg) to see the real-time skin and eye detail. [The pupils respond to the light](Images/Afterform-Eyes.jpg), not camera exposure. The eyelids, brows, gaze and lower face move with the pose and effort. [Compare strand hair and fitted hair](Images/Afterform-Strands.jpg). **F4** switches detail on compatible hardware. Strands follow the head; fitted geometry and cards remain underneath. The cap hides the strands. These are authored expressions and a styled groom, not facial capture or simulated individual hairs.
- [The glove and compact cursor](Images/Afterform-Hand.jpg) share the same picking and solver path. The compact view leaves more of the contact exposed. The default articulated glove is a lit, posed display mesh, not a collision hand or a full first-person arm. The tool raycasts a deformed torso-and-limb proxy, stores one triangle and a point within it, and follows it as the character moves. The local offset and a wider response settle after release. Animated knit highlights follow the solved offset and fade at rest. The readout is travel of the animation control, not a measurement of actual tissue. Face, fingers and feet are not contact targets. A small balance response is shared with the left comparison figure so you can separate pose from secondary motion.

## Open and build the source

From the root of your checkout, use a licensed Unreal **5.9** Linux installation and its matching C++ SDK. The project already contains the meshes, materials, map, motion data, plugin and trained parameters; it doesn't need Blender, external motion data or retraining to build. The scripts look in `~/Applications/UE_5.9` and `~/Downloads/UnrealEngine-5.9.0`. For another installation, set the paths explicitly:

```bash
# Only when using a nonstandard engine path:
export UE_ROOT=/path/to/UE_5.9
export UE="$UE_ROOT/Engine/Binaries/Linux/UnrealEditor"

bash Tools/build.sh              # editor target
bash Tools/view.sh               # open directly in the lab using that editor
# Or open Afterform.uproject, then Play on /Game/Hall/L_Gallery.
bash Tools/package.sh            # Shipping archive in Saved/Build/Linux
```

For Unreal Python commandlets, set `UE` to the `UnrealEditor-Cmd` executable if needed. Run `bash Tools/ue.sh Lab/inspect_assets` and `bash Tools/ue.sh Lab/inspect_dynamics` to check the imported assets and Blueprint functions. Keep the `Content/Motion` files staged as UFS: `.afm` contains the clip library, `.afg` contains foot support and stride corrections, `.afc` contains the skinned picking proxy. The game expects their rig and morph names to match.

- **Add hand interaction to your own project:** [Contact pipeline and CSV field guide](Contact.md). Start with a Blueprint event and a prepared mesh, then add a surface proxy if you need precise, persistent picking.
- **Reusable code:** [AfterformDynamics](../Plugins/AfterformDynamics/README.md) is a source-only plugin with a Blueprint-spawnable actor component and a small native inference path. Install the plugin alone in a C++ project if you don't need the example characters. A new mesh requires region bindings and painted morphs. The hand UI, wardrobe and precise picking live in the example project, not the plugin.
- **Fitting copy:** Open `SourceArt/Lab/Mira-Halter.blend` with the adjacent `Maps/` folder. Add clothing in `Your outerwear` or change the `Halter tint` node in `Mira_Base`. This affects the Blender study only.
- **Artist files:** `SourceArt/Lab/SK_Mira.blend` and `SK_Theo.blend` include editable rigs, shape keys, lights and materials; keep the adjacent `Maps/` folder. Select the armature, then **Object Properties → Custom Properties → Outfit** (0–4 for Mira, 0–3 for Theo; 4 is Halter). Use rendered view or F12. The caps and water-film maps are in `SourceArt/Pool`. The fitted strand groom is in `SourceArt/Groom` as editable curves and Alembic imports. `SourceArt/Touch/SK_StudioGlove.blend` contains the rest pose, Point, Spread, Clasp and Fist plus the wrist binding and texture maps. The FBX files are the import sources. Runtime dynamics are in Unreal, not the Blender files.
- **Original study:** [Torso study notes](Torso.md). It remains a separate static sculpture on `/Game/Studio/L_Torso`, not a third playable character.
- **Evidence and limits:** [Verification, raw reports and test commands](Validation.md). The learned dynamics approximate synthetic finite-element patches. The simulation does not infer a person’s body composition, accurately predict an impact, or implement another developer's proprietary model.
- **Asset licensing:** [Credits and third-party terms](Credits.md). Read before redistributing.

### Recreating the captures and release

`Tools/Release/capture.sh` runs selected camera, motion, wardrobe and lighting takes on a cooked build. It creates many PNGs; use a new output directory with adequate free space. `Tools/Release/tour.py`, `boards.py` and `build_guide.py` assemble documentation from actual game frames. `Tools/Release/stage.sh` only operates on temporary build copies, removing local workstation paths from texture import graphs, Blender file-browser state, FBX provenance and the Linux build's debug prefix map before distribution. `python Tools/Release/archive.py` assembles the three ZIPs. These are optional production tools, not prerequisites for playing, editing or building the game.

The original authoring scripts in `Tools/Lab` document the mesh-fitting, asset preparation and material workflow. Some require external MPFB asset packs, original CMU motion downloads, HDRIs or intermediate authoring files not included here. Run generators only in a disposable copy. Rebuilding the shipped C++ and content and rerunning the included verification fixtures do not use those external asset downloads.
