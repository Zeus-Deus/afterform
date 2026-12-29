# Frame budget and water on a surface

```js
import { createCore, features } from './AfterformCore.mjs';
const core = await createCore();
const actors = [{distance: 2, priority: 1, mask: features.hair | features.cloth}, {distance: 19}];
const {tiers, used} = core.assign(actors, 200);
let coat = core.film(1/60, {material: 'cotton', inside: true});
coat = core.film(1/60, {...coat, material: 'cotton', airSpeed: 2});
```

Distances are metres. `quality(distance, ceiling='hero', mask=31)` returns the permitted tier, its cost in work units, tick stride at 120 Hz, iterations, strands and self-collision preference. `assign` spends a fixed number of units by priority (higher first), then distance, then input order. `plan(actors, targetMs, lastCpuMs)` adapts to the last frame's measured CPU cost for this group instead. Use zero for the first measurement. Both return tiers **in input order**, not sorted. Use at most 4,096 requests. Apply the result yourself: reduce actual work, not just visibility. `reset()` clears the planner feedback. These estimates are not frame times.

Keep a separate state per point. `film` is pure: pass in the last moisture and surface values, the material each time, inside-water flag, optional spray (0–1) and airSpeed (m/s). It returns absorbed moisture, surface coating, mass scale, adhesion and transmission signals. Don't dry an unloaded tile by treating an unknown water sample as a dry one. Use 0.0000001–0.125 seconds per call.
