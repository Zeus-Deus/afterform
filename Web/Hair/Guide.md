# Moving guides

```js
import { createHair } from './AfterformHair.mjs';
const rest = [0, 0, 1.7, 0, 0, 1.6, 0, 0, 1.5];
const hair = await createHair({rest, pointsPerGuide: 3});
const buffer = new Float32Array(rest.length);
const {positions} = hair.step(1/60, {rest, wind: [5, 0, 0], wet: .25}, buffer);
const tip = hair.sample(0, 1);
```

Provide the animated rest curves as flat xyz triples in metres, root first, 3–128 points per guide, at most 65,536 points in total. Segment lengths bind once. Choose guides sparingly: a dense mass of intersecting strands is expensive. Sample smooth curves with `sample(guideIndex, fraction)` from 0 to 1 and interpolate for your renderer. This is not a Groom importer.

Each step takes 0.0000001–0.125 seconds. The last rest pose is retained if omitted. The solver integrates at 120/60/30 Hz for `hero`/`balanced`/`lite`; `dormant` rebases without simulation. Roots always follow input and jumps over 0.45 m snap that chain. `reset(rest?)` clears the time bank and velocity. After a scale or topology change, bind a new instance. Output is a copy unless you supply the optional reusable Float32Array.

Set `wind`, `gravity` and `inertia` in m/s². `wet` and `immersed` are caller-supplied fractions for this step, both defaulting to zero. To show gradual drying, decay `wet` in your game and pass it each tick; hair does not retain moisture like cloth. `group` is the number of neighbouring guides per clump (0 groups all). `stiffness`, `viscosity` and strand `radius` in metres control spring, damping and collision response. Supply at most 32 `{a, b, radius}` capsules in metres; omit `b` for a sphere. Read `steps`, `contacts` (projection count) and `collisions` (inter-guide corrections) for the call.
