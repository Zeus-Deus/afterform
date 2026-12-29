# Cloth

`AfterformCloth.mjs` runs one portable Weave solver per `await createCloth(options)`. No renderer, game loop or asset loader is included. Work in a local Cartesian frame: **+X forward, +Y right, +Z up**, metres and seconds. Use flat XYZ triples and zero-based triangle and stitch indices. Each `step` runs **one** synchronous simulation tick. Use a fixed clock, normally 1/120 s; valid steps are 0.0001–0.05 s. Do not feed a long display stall directly to the solver.

```js
import { createCloth } from './AfterformCloth.mjs';

const cloth = await createCloth({
  positions: new Float32Array([0,0,1, 0,.2,1, 0,0,.8, 0,.2,.8]),
  indices: [0,2,1, 1,2,3],
  pins: [1,1,0,0],
  uv: [0,0, 1,0, 0,1, 1,1],
});
const frame = cloth.frame();
const input = { wind: [8,0,0] };
for (let i = 0; i < 32; ++i) cloth.step(1/120, input, frame);
// Third vertex moved forward about 0.0823 m. Upload frame.drawPositions
// and frame.drawNormals with cloth.drawIndices and cloth.drawUV.
console.log(frame.positions[6]);
```

## Mesh and buffers

Supply `positions` (rest guides, ±500 m per component) and `indices` (counterclockwise front). Use a nondegenerate triangular mesh: 3–65,535 vertices and at most 393,216 indices. Shared edges create bending links; open edges do not. Duplicate vertices across an actual cut, not just for texture boundaries. Each additional stream below has one entry per **physical** vertex. Numeric arrays and packed typed arrays work; prefer `Float32Array` for continuous data and `Uint32Array` for indices.

| Option | Meaning | Default |
| --- | --- | --- |
| `pins` | 0 free to 1 fixed; ≥0.999 follows the guide exactly | 0 |
| `leashes` | Maximum drift from each guide before contacts, 0–5 m | 0.18 |
| `normals` | Outward skin directions, XYZ, normalized on input. Supply for worn garments, pressure, ties and seam orientation. Zero disables that skin plane. | zero |
| `gaps` | Guide-to-skin distance along each normal, 0–1 m | 0.01 |
| `regions` | Body feedback slot 0–31, or −1 for none | −1 |
| `uv` | UV pairs, no automatic flip | zero |

`stretch` (0.89) and `bend` (0.14) are per-pass stiffness fractions. `follow` (88 s⁻²) draws nodes toward the moving guides and `drag` (4.8 s⁻¹) damps motion. `clearance` (0.0022 m) sets skin contact spacing and `thickness` (0.0058 m) controls self-separation and collider padding. Set `thickness: 0` to disable separation. This is a guided garment solver, not a free-falling rigid object.

Static data: `vertexCount`, `rest`, `indices`, `uv`, `stitches`. Dynamic `frame()` data: `positions`, area-weighted `normals`, `velocities` (m/s), `wetness`, `immersion`, `mass` (relative to dry), `reactions` and closure arrays. All dynamic arrays are `Float32Array`. `steps` counts integrations and `separations` counts self-contact corrections in the last one. `drawPositions`, `drawNormals`, `drawWetness` match the static `drawIndices` and `drawUV`. `owners[drawVertex]` maps to the simulation vertex. Without an AFU1 split the draw arrays reuse the original data.

`frame()`, `step(dt, input?, out?)`, `rebase(pose?, out?)` and `reset(out?)` return independent snapshots unless you pass an existing frame from this same cloth as `out`. Reuse it for stable upload buffers. Views within one snapshot share one JS-owned backing buffer with distinct offsets; upload the **views**, not the entire `.buffer`. Editing these copies never edits the simulation. Do not transfer/detach a buffer you want to reuse. If keeping history, omit `out` or rotate frames. Calls reject invalid inputs before integration.

## Motion, picking and pressure

- `gravity` (default `[0,0,-9.80665]`), `wind` and `inertia` are accelerations in m/s². `wind` is divided by wet mass; `inertia` is subtracted. Tick quality is `'hero'` (5 passes), `'balanced'` (3) or `'lite'` (2, no self-contact). The caller schedules ticks; quality never silently skips a call.
- Stream `guides`, `normals`, `skin` (absolute skin points), `pins`, `leashes` or `regions` in `step` or `rebase`. These fields persist. Moving a guide carries its skin; setting a normal rebuilds its plane using the bind gap; explicit skin points take precedence. Stream the full changed field, not a partial slice. Keep coordinates within ±1,000 m, preferably near the origin. `rebase` snaps to the current or supplied pose, zeroes velocities and clears grips/pressure, preserving closure state, damage and moisture. Use it after teleport or culling. `reset` restores the dry bind mesh and repairs the seam. Recreate for different topology or material.
- `pick(eye, direction)` intersects the current two-sided mesh. It normalizes the ray and returns `{ vertex, position, distance }` or `null`. Use the physical vertex for a grab. Supply up to two `grabs` per tick; `amount` is 0–1, default 1. Pinned nodes ignore grabs. Release by omitting the input.
- `contacts` accepts up to 32 capsules `{ a, b, radius }` with `b` omitted for spheres (radius 0.000001–10 m). `pressure` is a separate one-sided pad constraint. Provide `outward`, maximum `depth` (0–0.2 m), and either up to 32 `tips` in the same capsule format or a procedural five-tip `hand: { center, across, open }` (`open` 0–1). `pressureDepth` is the maximum requested travel after falloff. `reactions` contains 32 XYZ triples: summed opposing skin displacement in metres averaged over solver passes, **not force**. Read slot `r` at `3*r` for next-tick body feedback. Do not apply a second load for the same press.

```js
const hit = cloth.pick([1,.01,.82], [-1,0,0]);
if (hit) {
  cloth.step(1/120, { grabs: [{ vertex: hit.vertex, target: [.1,0,.8] }] }, frame);
}
```

## Ordered seams

Author `stitches: [a0,b0,a1,b1,...]` from the start to the end of one opening, each vertex appearing at most once. `closure` is fixed at creation. `opening` (0–0.3 m, default 0) adds soft tailoring tension and curl around released rows. `frame.closed[i]` is 0 or 1, `engaged` is the count, `aperture` is the slider/tie opening fraction and `damage[i]` is the accumulated tear fraction. No action rewrites triangle indices. `seamFrame(i)` gives the moving `{ center, normal, across, along }`; `fastener()` gives the current slider or knot attachment, or `null`. Choose at most one actuator per tick:

- `'zipper'` (default): `zipper: 0.5` opens the first half, rounded to the nearest stitch. `zipper: [x,y,z]` projects a hand onto the current seam polyline (requires two rows). `zipFraction(hand)` previews this fraction without moving the slider. Reversible.
- `'tear'`: `tear: { row: 0, axis: [0,1,0], span: .09, lift: .01 }` pulls apart the next closed pair, positive axis from A to B. Span is the total target separation (up to 1 m). With two movable sides, optional lift translates their midpoint along the shared normal. With one pinned side, the pin stays fixed and the other target moves the full span. Uses both grab slots. Repeat the input for sustained load; failure depends on time above `breakDistance` (default 0.045 m), not a direct cut command. `tearRow` is the targeted row or −1. A fully pinned pair cannot be pulled. Broken stitches stay open until reset.
- `'tie'`: `cordRow` selects the eyelets (default 0). `cords` stores two consecutive chains of 12 XYZ triples, 0.21 m each. Grab one with `cord: { side: 0, target: [x,y,z] }`; send each tick while held. Start at its current tip (float offset 33 or 69). `held` is −1, 0 or 1. `travel` is measured relative to the moving eyelet; `tension` is excess reach capped at 0.12 m, not newtons. Alternatively supply scalar `pull` in metres. Reaching `releaseTravel` (default 0.12 m) releases the knot until reset.

## Water

`material` is `'cotton'` (default) or `'shell'`. Supply `waterline` as one surface Z in metres or one height per physical vertex each tick, for example from your own wave sampler. Immersion affects buoyancy and drag; retained moisture changes mass and adhesion. `soaked: true` wets every node irrespective of height. Without water the cloth dries; `airSpeed` in m/s accelerates evaporation. For direct control, supply `wetness` as a fraction or one fraction per vertex instead of waterline/soaking. `meanWetness` is the arithmetic mean. This is a visual response model, not a calibrated fluid or textile model.

## Imported garments

Instead of raw mesh fields, pass `createCloth({ pattern: afwBytes, corners: afuBytes, closure: 'tie' })`. The game supplies `Uint8Array` bytes: little-endian AFW1 (up to 7 MiB), optionally matching AFU1 triangle-corner UVs. The parser checks topology, bone names, joint weights, seams and sizes. Native AFW1 lengths in the file are centimetres; **all JS data remains SI**. AFW1 keeps its clockwise front convention. UV islands split draw vertices only. `bones` is the binding order; `joints` and `weights` have four entries per physical vertex. These arrays are empty on raw meshes.

Pass `palette` to `rebase` for the first pose and `step` thereafter. It is a flat array of column-major 4×4 affine **rest-to-current** transforms in `bones` order (current joint matrix times inverse bind, translations in slots 12–14 in metres). Use orthogonal, unscaled axes. Do not mix with explicit guides, normals or skin in the same call. The game supplies the skeleton, matrices, water samples, collision proxies, render materials and trim. Cost depends on topology and contact density; keep meshes spaced and use a lower solver resolution than render detail when needed.
### Connect the example cape to Motion

The Blender exporter writes `(x, −y, z)`. A garment authored facing Blender −Y, like the included cape, therefore faces **+Y** in the file. `createPalette` maps this to Motion's +X. Use `forward:'x'` (the default) for assets already facing +X. Supply `names: {ChestBone: 'chest'}` for renamed anchors. The body and garment **must already fit**: this helper changes coordinates and poses, not sizing or tailoring.

```js
import {createPalette} from './AfterformRender.mjs';
// cape = await createCloth({pattern, corners}); actor = await createMotion({rig});
const paletteFor = createPalette(cape.bones, actor.rig, {forward:'y'});
const palette = paletteFor(actor.step(1/60));
const clothFrame = cape.rebase({palette});
function simulate(dt, pose) {
    paletteFor(pose, palette);
    cape.step(dt, {palette, wind:[-4,2,0]}, clothFrame);
    return clothFrame.drawPositions;
}
```

Call `cape.rebase({palette}, clothFrame)` instead of `step` after a portal jump. If a garment has joints that Motion does not drive, supply your game's own joint positions and bind-relative rotations in the same format, or build the palette in your renderer.
