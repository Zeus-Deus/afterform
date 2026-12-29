# Water for your world

```js
import {createEnvironment} from './AfterformEnvironment.mjs';
const sea = await createEnvironment({
    depth: 8, current: [.04, 0, 0], wakes: 'grid',
    waves: [{direction:[1, .2, 0], amplitude:.06, length:4}]
});
const splash = {point:[0,0,0], strength:1, radius:.18};
if (!sea.step(1/60, {impacts:[splash]})) throw Error('Missing water data');
const lift = sea.sphere(0,0,0,.2); // add the body's weight and integrate in your game
const pixels = sea.field({origin:[-2.4,-2.4],width:81,height:81,cellM:.06,wake:true});
```

**Rendering.** `field` samples the first point at `origin` and writes rows in increasing Y: four floats per point (height in metres, normal X, normal Y, aeration). A negative last component means dry bank (−1) or missing/no free surface (−2). Reuse a `Float32Array` as second argument; upload once with WebGL 2 `texSubImage2D` into an RGBA32F texture, or use your own material. Don't mistake the grid data for a finished water shader. Keep the patch near the player. `sample` reads one point. `sphere` gives immersion, force and torque for a spherical pontoon; it returns null for missing tiles. Supply its centre velocity **including rotation**, and its arm from the centre of mass if you need torque. Apply either force at that point or force plus torque, not both. Don't feed a body's own wake back into its base load.

**World.** The default is still water. Choose a sea (up to 24 non-overturning waves; `origin` sets mean level, `length` is wavelength), a `river` between two surveyed cross-sections with signed discharge in m³/s, or a synchronous `source(x,y,z,seconds)` in local metres. Return `{kind:'unknown'}` for missing data, `{kind:'dry'}` for a bank, `{kind:'volume',headM:1}` for a flooded space or `{kind:'column',surfaceM:0,depthM:3}` for an actual surface. Supply `velocityMS` and a unit `normal` if known. Read only; don't call the same instance inside its callback. The returned `sea.source` can also drive `createKeel({source:sea.source})` in `AfterformKeel.mjs` for a multi-point boat. That evaluates the base surface at Keel's clock, not the environment's wake. Choose a single owner of the disturbance.

**Motion.** `step(dt, batch)` takes 0.0000001–0.125 seconds. The source receives the original input coordinates and simulation timestamps before conversion to the native float solver. `id` is optional and strictly increasing. Up to 64 impacts and 64 motions (`from`, `to`, `radii` in metres) per call. A rejected preflight returns false, with no change to clock or wake. Correct the inputs and retry. A dry bank is a valid sample. The moving window follows `follow`; `drift` transports the wake. `teleport` filters jumps (default 0.96 m). Choose `wakes:'rings'` for sparse probes, `'grid'` for dense pictures, `'off'` for read-only worlds. Keep grid `side` odd, 17–257. Far outside the window, stamps can be clipped. `reset()` clears time and disturbances. `crossing` finds a chain's first free-surface crossing and `contact` measures a moving section over the next interval. `sheet` evaluates a waterfall from launch to landing; `spray` evaluates a parcel at an age. Your renderer owns droplets, highlights and sound.

**Shallow water on arbitrary terrain.** `createShallows({width:64,height:32,cellM:.25,terrain:(x,y)=>({bed:-1,height:0})})` starts at the lower corner (0,0), maximum 512×512. The callback runs at cell centres. Return null for a wall. Supply bed and surface elevations, not depth. `setCell` replaces state, so it can add or remove water. Omit a boundary for a closed wall or use `step(dt,{xMin:{height:.2,vx:.1}})` for an open reservoir. This solver accepts any positive interval up to 0.125 seconds, including the small remainder of a partial step. Check `complete`: **only `advancedS` was consumed**; finish the remainder if needed. `boundaryM3` reports net exchange. `field(out?)` returns surface height, depth, recent wetness and foam per cell. `emit(i,j,amount)` adds passive foam, not water. `source` reads the last completed state at any time, without rewinding it.

**Other entry points.** `createWake` exposes the original 4.8 m local patch (`splash`, `disturb`, `step`, `sample`, `reset`). `AfterformWater.mjs` keeps the standalone Shoal coastline and its existing 60 Hz API. See `Water.md` and `Keel.md`. The clocks share no implicit state. No renderer, Unreal project, GPU compute or network service is required by these modules.
