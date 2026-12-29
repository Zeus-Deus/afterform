# Three.js and glTF

Copy `AfterformThree.mjs` **and** `AfterformRender.mjs` or use the kit entry point. The adapter works with the game's own Three.js objects. No second renderer, animation loop, model server or bundled Three dependency.

1. Load a dressed, skinned biped (for instance with GLTFLoader) in a Y-up scene. Give the **group containing one skeleton** to `bindSkeleton` in its upright bind pose, before `AnimationMixer` runs. Keep a positive uniform scale, and keep the group's origin on the floor or specify `floorY` in game coordinates. A `SkinnedMesh` alone might not have its bones as children: pass the common parent.
2. The adapter finds pelvis, spine, chest, head, legs, optional toes and arms, including common Mixamo and Unreal names. If names differ, supply `bones: {pelvis:'Hips', 'left.hip':'Thigh.L', 'right.knee':'Shin.R'}`. Side keys are `hip`, `knee`, `ankle`, `ball`, `shoulder`, `elbow`, `hand`. A bone reference resolves duplicate names. Set `heelLength` or `toeLength` in metres for unusual shoes.
3. Build the motion solver from the returned `rig`. Move the character with the game, then apply one solved **world** pose per fresh animation pose. `binding.apply(pose, weight)` solves each local transform against its fully posed parent, preserving the bind rotation and leaving unmapped joints in their animated local pose. Weight `0` leaves the rig alone, `1` (default) applies the solution, and `.5` blends local positions and rotations halfway from the current animation. Evaluate your mixer first each frame so partial blends don't accumulate. `restore()` returns the mapped bones to their initial transforms. Rebind after replacing or scaling a skeleton.
4. Use `bindMorphs` with `required` to check a head or tissue mesh up front. It updates **all** matching meshes (including fitted clothing) and ignores missing, optional channels. Map source names to target names with `names`. Only supplied channels are written, and `restore()` resets only channels this binding touched. Don't run two writers on the same shape.

```js
import {bindMorphs, updateGeometry} from './AfterformThree.mjs';
const mouth = bindMorphs(character, {names: {jawOpen: 'Jaw'}, required: ['jawOpen']});
mouth.apply({jawOpen:.25});
// With unit transform on the output mesh and one position per simulated point:
updateGeometry(geometry, positions);
```

`updateGeometry` expects an ordinary packed float xyz position attribute, not interleaved data. Supply `owners` for a render mesh with UV duplicates. By default it updates normals and bounds. `frame` is shared with the world setup in `Render.md`. A position buffer in local space under a moving parent needs a matching local frame; do not apply that parent's motion twice. Model preparation (skinning, expression shapes, collision proxies, guide roots and garment patterns) remains an asset task.
