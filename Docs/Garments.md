# Use your own rigged garment

Start with a **separate mesh already fitted to the wearer’s reference pose**. Keep the `.blend` as the editable source. Afterform follows the rig; it does not fit a pattern to a new body, transfer skin weights or import a skeleton.

## Fast path: open a closed garment

The plugin kit includes `Afterform-Blender.zip`. Keep this inner ZIP intact. In Blender 5.3, use **Edit → Preferences → Add-ons → Install from Disk**, choose it, and enable **Afterform Garment Tools**. In the 3D viewport press **N** and choose **Afterform**. To build the same ZIP from source, run `python3 Tools/Shore/make_addon.py Afterform-Blender.zip` with a new filename.

**Try it first:** open `Examples/Crew.blend` in the kit (`SourceArt/Shore/Crew.blend` in the project). It is the closed version of the cape, with shoulder pins and the 18 front edges already selected. In the **Afterform** sidebar choose **Make Opening on Copy**. The result is `Crew_AF` with 19 paired stitches. Choose **Export .afw**, name the file `Crew.afw` and keep `Crew.afu` with it. In the editable sample, put both under `Content/Motion/` and run `bash Tools/view.sh -AFShore=1 -AFPattern=Crew -AFClosure=1`. Press **Enter** to pull; press **J** or **U** to change the closure. The offline viewer’s **Blender seam** study uses that conversion. `TideCape.blend` is the already-split example used by the packaged player.

For your own mesh:

1. Select the **separate fitted mesh**. In Edit Mode select anchor vertices around the shoulders, waistband or other support. Click **Pin**. Use **Free** to remove a pin. These are ordinary `AF_Pin` weights, so you can also feather them in Weight Paint.
2. For a closed garment that should open, select **one unbranched path of interior edges** between two boundary vertices (e.g. collar to hem). Choose **Make Opening on Copy**. This creates a separate mesh, splits the shared edge, makes its paired sides movable, and orders the stitches from the higher end. Use **Adjust Last Operation → Reverse order** to start at the opposite end. The selected path must have consistent face winding, with no branches, interior ends, or extra selected edges. Apply mirrors and shape keys on a working copy first. If you have an opening already, do **not** make a second cut; use the manual groups below. Skip this step for uninterrupted cloth.
3. The copy keeps the rig, material slots, weights and UV islands. Only the copy’s new opening is unpinned; leave at least one other firm attachment. The original is hidden in this view layer, not deleted. The copy is excluded from Blender final renders to avoid drawing both. Select the working mesh in Object Mode, click **Export .afw**, and choose your project’s `Content/Motion/` folder. Use a short stem such as `Jacket`, not a path, in the Unreal component.
4. In Unreal, select the garment component’s **Closure** (Zipper / Tie / Tear), assign the surface and trim materials, and bind to the matching skeletal mesh. This exports geometry and the ordered path, not appearance or rig assets. Use your own Unreal materials.

## Manual setup in Blender

1. Bind the garment with an Armature modifier. Apply fitting shapes, mirrors and topology edits to the base mesh, **not** the armature deformation. Recalculate outside normals. The exporter reads the base mesh, not the modifier stack. Match the Unreal reference mesh’s origin, axes, proportions and bone names. Positions go from armature-local `(x, y, z)` to `(x, −y, z)` in centimetres using Scene Unit Scale.
2. Paint the vertex group **`AF_Pin`**: 1 on fixed attachments (at least one), feather down to 0 on loose fabric. Keep the opening movable. Every point also needs deform-bone weights; the four strongest are normalized. Use at most 65,535 vertices and 255 unique deform-group names (printable ASCII, up to 31 bytes).
3. For an opening, split **only the physical path**. If the front already has two free edges, skip the cut. Assign matching rows to `AF_SeamA` and `AF_SeamB` at weight 1 (membership > 0.5). Use equal counts, no shared vertices, no faces bridging the cut. Keep opposite points close in the closed shape. Omit both groups for unbroken cloth.

```text
          AF_SeamA   AF_SeamB
collar   ───────● ··· ●───────   first pair released
                │     │          solid = cloth edge
hem      ───────● ··· ●───────   dots  = runtime stitch, not geometry
```

Each side sorts independently from high Z to low Z. For a curved, horizontal or reversed path, add a **Float / Point** mesh attribute `AF_Order`. Give corresponding vertices the same increasing values (0, 1, 2, …); avoid ties within a side. There is one ordered path per pattern. Save in Object Mode with the intended UV map active. **Do not split vertices for texture islands.** The exporter preserves corner UVs; it does not weld pre-split geometry.

## Export and iterate

From the kit root (Linux examples, tested with Blender 5.3.1). Replace `Kit.blend` and `Jacket` with the source file and **mesh object** name. The destination directory must exist.

```sh
unset DISPLAY WAYLAND_DISPLAY XAUTHORITY PYTHONPATH
export PATH=/usr/bin:/bin
mkdir -p Saved/Shore/ArtistTest
blender -b --factory-startup --python-exit-code 1 Kit.blend \
  -P Tools/Shore/export_garment.py -- Jacket Saved/Shore/ArtistTest/Jacket.afw
```

The kit includes a ready-made `Examples/TideCape.blend` and matching `TideCape.afw` / `TideCape.afu`. In the full source, the editable file is under `SourceArt/Shore/` and its runtime streams are in `Content/Motion/`. This fitted two-joint example shares the `spine` and `chest` names with Mira. The game resolves these names rather than assuming an index order. Open **Mira → Fasteners → Cape** or run `bash Play.sh --cape` in the packaged player.

To regenerate the example, use a **fresh output folder**. It creates `TideCape.blend`, `.afw` and `.afu`: a two-bone cape with shoulder pins, an open front and two UV islands joined down the back. Try changing the pin gradient, then repeat the second command. The generator does not read the sample actors or require the game.

```sh
blender -b --factory-startup --python-exit-code 1 \
  -P Tools/Shore/example_garment.py -- Saved/Shore/ArtistTest/Cape
blender -b --factory-startup --python-exit-code 1 Saved/Shore/ArtistTest/Cape/TideCape.blend \
  -P Tools/Shore/export_garment.py -- TideCape Saved/Shore/ArtistTest/Cape/Again.afw
python3 -B Tests/Shore/test_artist_cape.py
```

Copy the `.afw` and matching `.afu` (if emitted) to your project’s `Content/Motion/`. Stage `Motion` as UFS for packaged builds. Replace the pair together, removing any older `.afu` if the new export has none. Add **Afterform Garment** to the wearer with AfterformCloth and AfterformCore enabled. Set **Pattern Name** to the filename stem (e.g. `Jacket`, letters/digits/`_`/`-`, max 64), assign one material and choose **Closure**. Auto Bind uses the owner’s first skeletal mesh; for another mesh call `Fit` with that component, stem and material. Reload with `Fit` or restart play after replacing files.

Reuse the same stitches with `ResetSeam`: **Zipper** → `SetZipOpen(0…1)`; **Tie** → `PullTie` in cm; **Tear** → `PullSeam` along a world axis from A toward B, then `ReleaseVertex`. Tearing needs sustained separation, not a single click. `ClosedStitches` reports progress. `SeamPoint` exposes anchors for custom visuals. A seam with no stitches cannot be opened, but its cloth can still move.

## Wire it to a game

- **Initialization:** let Auto Bind pick the owner's first skeletal component, or clear Auto Bind and call `Fit` explicitly at Begin Play. Check its Boolean result. Leave Manual Clock off unless you are advancing the solver in C++. For the packaged game, set **Project Settings → Packaging → Additional Non-Asset Directories to Package** to `Motion` (or `+DirectoriesToAlwaysStageAsUFS=(Path="Motion")` under `[/Script/UnrealEd.ProjectPackagingSettings]`). The fit is in the wearer's mesh-local bind coordinates. Do not feed world-space deformations back into the reference asset.
- **Trim:** assign **Fastener Material** for the procedural slider, eyelets and thread. Optional **Tape Material** and **Cord Material** select the edging and pull tab. The three batched sections follow the active garment. Use double-sided materials for thin trim. Without Fastener Material, only the garment is drawn, so you can attach your own hardware instead.
- **Grip:** deproject the cursor to `Eye` and `Ray` and call `PickFabric`. It returns the closest triangle's nearest vertex index or −1 on a miss. Keep that ID during the drag. Pass a world-space target to `HoldVertex`; it rejects full pins. Call `ReleaseVertex` on button up or lost focus. An artist-authored `OpeningAllowanceCm` supplies a soft outward restoring bias around a released edge. Set it to zero for plain drape. This is not a prescribed gap.
- **Zip:** `ZipLocation` gives the tab's world position. Drag the target along the garment using `MoveZipTo`; it projects onto the current ordered seam, including a curved path. `SetZipOpen` directly controls the fraction from 0 (closed) to 1 (open).
- **Drawcord:** choose `TieRow` (zero-based). `GetCordPoints` reads each tail from eyelet to tip. Pick one endpoint, call `HoldCordEnd(SideB, WorldTarget)` with its starting location, then pass subsequent world targets until `ReleaseCordEnd`. Hand travel is measured relative to the moving attachment. Beyond `ReleaseTravelCm` the closure unlatches; when the cord is taut, more pull loads the panel. `PullTie` is a scalar release input, not a spatial hand target. The bow is a latch with flexible tails, not a topological knot solver.
- **Pressure:** optional Blender **Point** attributes: `AF_Region` (integer, −1 for none, otherwise 0–31) groups the cloth's projection corrections for `RegionResponse`. `AF_Gap` (float, 0–100 cm, default 1.2) sets the rest gap to the local collision plane. `AF_Travel` (float, 0–500 cm, default 18) sets travel before pin attenuation. See [integration](Integration.md) for a one-step feedback loop. Add collision capsules for limbs; there is no automatic collision mesh extraction.
- **Water:** `SetWaterline` takes a world Z in cm. Each point wets or drains separately. `SetUniformMoisture(0…1)` disables the waterline and overrides the film. Cotton and shell differ in uptake, drag, mass and adhesion. In your own surface material, read **Vertex Color**: red = moisture, green = immersion, blue = normalized displacement from the guide. Connect these to tint, roughness or opacity yourself. The sample's wet look does not overwrite your shaders.

## Preview another export in the editable sample

With a garment fitted to Mira's neutral shape and a seam of at least two pairs, put `Jacket.afw` and any `Jacket.afu` under `Content/Motion/` and run `bash Tools/view.sh -AFShore=1 -AFPattern=Jacket -AFClosure=1`. This editor-game preview uses the cape material, the two edges in your pattern, and your subset of Mira's bone names. The file argument is a stem, never a path. Missing or incompatible inputs fall back to the vest with a log warning. Use **C** to switch. For another character or an unbroken item, use the component directly in your own project. The shipping demo is not a general file browser.

## Optional UV stream

`AFW1` stays unchanged, including its 68-byte vertex. One UV per point is sufficient for a continuous map. Without a UV map the exporter projects X/Z. When a point has different UVs on different faces, its last loop supplies the AFW fallback; the exporter also writes `<stem>.afu`. Re-exporting a continuous map to the same stem removes the old AFU1 file.

| Offset | Little-endian data |
| --- | --- |
| 0 | Four literal bytes `AFU1` |
| 4 | `uint32 m`, the **index count** in AFW1, not the triangle or vertex count |
| 8 | `m` pairs of finite `float32 u, v`, one per index in AFW triangle order |

Exactly `8 + 8*m` bytes. Corner `i` belongs to `AFW.indices[i]`. UVs are `(u, 1−v)` from Blender, not clamped; do not flip again. Split **draw vertices only** by `(point index, u, v)`. No materials, textures or additional UV channels are embedded. A reader without AFU support can still simulate the AFW but cannot reproduce all islands.

## Free-hanging cloth (experimental)

The garment component follows its rig: a spring returns each point to its skinned guide, and `AF_Pin` decides how hard. That is quick and predictable, but loose cloth sags away from the guide and pinned cloth cannot slide. Use **Afterform Drape** for a cape, a wide skirt or a cowl. Nothing pulls it to a guide. Tension, contact and friction hold it up.

### In Unreal

1. Export the garment as `.afw` as above. Paint `AF_Pin` only where it is sewn on, such as a waistband or shoulder seam.
2. Add **Afterform Drape** to the character and set `PatternName` and `Material`. The sample project has a working `M_Drape`. From C++, call `Fit(Wearer, Name, Material)`.
3. Choose the fabric with `WeightGsm`, `Stiffness`, `Damping` and `Billow`, and set `WindCmS` for wind.

- **Body:** contact uses the wearer's own mesh, thinned to `BodyTriangles`, and follows its morph targets.
- **Arms:** list arms that hang beside a skirt in `IgnoreBones` and again in `Limbs`. They then push the cloth from outside.
- **Folds:** `FoldDistanceCm` at zero picks a distance from the mesh. The `Lite` quality level turns this off, so folds may cross.
- **Cost:** `SolveMs` reports the last step. The sample skirt (3,120 points) and cape (3,696) take about 5 to 6 ms each on one gaming laptop, in an editor build. Budget for one or two such garments, not a crowd.
- **Try it:** in the Movement Lab press **9** to change garment, **0** for wind and **F1** for the cowl study. In the source project, `Source/Afterform/LabDrape.cpp` is the whole integration and `Tools/Shore/drapery.py` makes the sample garments. The plugin kit has neither.

### The solver on its own

`AFDrape.h` has no Unreal dependency.

```cpp
af::Skin skin;   skin.bind(bodyPoints, bodyTriangles);      // cm, any triangle mesh
af::Drape dress; dress.build(dressPoints, dressTriangles);  // start just outside the body
for (auto i : leftShoulder) dress.hold(i, dressPoints[i]);  // likewise the right
dress.tether(leftShoulder); dress.tether(rightShoulder);    // light cloth on thin straps needs this

// Each fixed step
skin.move(bodyPoints);
for (auto i : heldPoints) dress.hold(i, shoulderTarget(i));
dress.advance(af::DrapeStep{}, skin);                       // then read dress.p
```

- **Tailoring:** change `links[k].rest` before `tether`. Extra width along a neckline makes a cowl. A slightly short side edge keeps it on the body.
- **Contact:** `gap[i]` is the distance to the skin in cm and `load[i]` the force on it in dyn. Feed `load` to `AfterformModal.h` for tissue that yields where it is touched. Light clothing barely moves it.
- **Threads:** pass a dispatcher as the last argument of `advance`, as `AfterformThreads.h` does. The result is the same for any number of threads.
- **Limits:** no closures yet. Hard piles of cloth, such as a sheet dropped on the floor, can still cross themselves.
