# Dynamics and Interaction

`AfterformDynamics.mjs` contains the tissue models and learned coefficients, point response and fingertip pressure. No renderer or inference service is required. Each factory creates a separate solver; keep it alive between frames. Inputs and outputs use **metres, seconds, +X forward, +Y right, +Z up**. Vectors are `[x,y,z]`; rotations are `[x,y,z,w]`. Both directions and rotations are normalized on input. Supply nonzero directions. Use a fixed `dt`, e.g. 1/120 s; the accepted interval is 0.000001–0.125 s. Split long frames yourself, resampling any tracked pose. Reset after a cut rather than simulating a long pause.

## Drive several patches on a character

```js
import {createDynamics, createInteraction} from './AfterformDynamics.mjs';

const body = await createDynamics({regions: [
    {region: 'belly', size: .7, span: .04},
    {region: 'arm', neural: false, span: .025}
]});
const touch = await createInteraction();
const dt = 1 / 120;
body.impulse(1, [0, 0, -.3]);                     // world delta velocity (m/s)
for (let frame = 0; frame < 60; ++frame) {
    const hit = touch.step(dt, frame < 24 ? {mode: 'press', normal: [1, 0, 0], force: .7} : {});
    body.hold(0, hit.drive);                      // world acceleration (m/s²), including release
    const [belly, arm] = body.step(dt);
    // Use belly.morph and arm.morph as signed [X,Y,Z] weights on the bind mesh.
    // hit.displacement is a separate, local surface response at the selected point.
}
```

`regions` is an ordered array of 1–128 bindings, default `[{}]`. Indices are zero-based. Repeat a region class for left/right or several patches. Set `region` to `chest` (default), `hip`, `leg`, `arm` or `belly`. Each has independent state. `neural` defaults to true; false uses the coupled spring model. The defaults for `size`, `firmness`, `damping`, `support` are .5, .5, .42, .22 (each 0–1). `heavy` (0–1.5, default 0) adds slow swing driven by motion, not gravity, with less upward travel. `limbShare` (0–1, default .35) controls joint carry. Override these controls in a sample for that step only. Switching `neural` clears the two tissue integrators; changing material retains their motion.

`body.step(dt, {regions: samples, weight})` returns one object per binding, in order. Supply one sample per binding or omit the array for all-default samples. Global `weight` (0–1.5) defaults to the factory setting, initially 1. Samples have two ways to drive the solver:

- **Direct:** `body.step(dt, {regions: [{acceleration: [0,0,-8]}, {}]})` applies a bind-space drive in m/s² immediately; absent acceleration means zero. This is also the default when driving through impulses or holds alone.
- **Tracked:** supply `position` every frame, the world point on the moving bone before tissue deformation. The first two samples build velocity history. From the third, midpoint velocity differences, acceleration limiting and smoothing drive the model; a jump over `max(.45, 21*dt)` metres resets motion on that binding. `acceleration` is optional extra bind-space drive, capped at 36 m/s² in this mode. Omitting position returns to direct mode and drops position history.

In both modes `restToWorld` maps **bind mesh axes** to the bone's current world orientation, not a local joint rotation. For a bone with a rotated bind pose, use current world rotation times inverse bind rotation. Default identity. The driver subtracts rest gravity. `impulse(index, deltaVelocity)` queues a decaying, integrated pulse. `hold(index, acceleration)` replaces a persistent world load; pass `[0,0,0]` to release. Queued loads wait through tracking warmup. `clearLoads(index?)` clears pulses and holds; `reset(index?)` also clears motion. Omit the index for all bindings.

`displacement` is the weighted, length-limited bind-space offset. `morph` divides it by `span` (default .04 m; range .0001–10). Author three targets moving the same painted patch by `span` along each positive bind axis, then assign signed weights to them. Use `max(0,w)` and `max(0,-w)` for paired positive and negative targets. `crease` and `stretch` are signed fold weights, including overshoot, not lengths. `anchorAcceleration` is the filtered world acceleration before gravity and loads. Results are snapshots, not borrowed WASM views.

## Seat and upper legs

```js
import {createDynamics, seatBindings, seatSamples} from './AfterformDynamics.mjs';

const actor = await createDynamics({regions: seatBindings({size: .85, heavy: .7})});
const q = [0, 0, 0, 1];
const joints = {
    pelvis: {rotation: q},
    leftHip: {position: [0, -.1, .9], rotation: q},
    rightHip: {position: [0, .1, .9], rotation: q}
};
// Replace joints each step with current transforms, e.g. a Motion pose's joints.
const [seatL, legL, seatR, legR] = actor.step(1 / 120, {regions: seatSamples(joints, .1)});
```

`seatBindings()` defaults to size .7 and heavy .6. The four patches use firmness .3, damping .25 and support .08, with 30% of the heavy swing on the legs. `seatSamples(joints, halfWidth)` assumes symmetric hip joints, a rigid pelvis and downward thighs at rest. `halfWidth` is the rest distance from the midline to either hip joint in metres (default .1). Supply world hip joint positions and pelvis/thigh **rest-to-world** rotations. Use the same signed weights on matching clothing targets.

For other rigs, supply `limbPosition` alongside `position`: sample the *same patch* from the moving second bone. The driver blends them using `limbShare`. Set `limb` to the thigh direction in the pelvis bind axes: `[0,0,-1]` standing, `[1,0,0]` sitting. Omission leaves the current fold unchanged. A raised thigh opens the crease and stretches the patch; a backward thigh deepens the crease. This is not a chair or self-collision solver.

## Point contacts and fingers

`createInteraction({contacts: 2})` reserves independent slots (1–128, default 1). Each `step(dt, input)` advances **only** `input.index` (default 0). Pick the hit in your game. Use a consistent frame, usually world space. `normal` points out of the surface (default +X), `screenRight` steers a slap (default +Y), `gesture` is a drag vector in metres, not velocity. `grip` is a signed grab depth in metres, clamped to ±.069; positive pulls outward. `force` and `mobility` default to 1. `firmness`, `damping`, `support` default to .5, .42, .22. All five controls are unitless 0–1.

- `mode: 'tap'`, `'slap'` or `'punch'` starts a short pulse. Call `step(dt)` to continue. Supply `restart: true` to retrigger the same tool. Use a small step: pulses sample the envelope at the end of each step, so a long step can miss a pulse. `age` in seconds overrides elapsed time for deterministic playback.
- `mode: 'press'` (alias `'push'`) or `'grab'` holds while supplied. Omit mode or set `held: false` to release and follow the rebound. Without a mode, the last hit parameters are reused unless overridden. With a mode, send the full current hit each frame. A mode change or restart starts fresh; `'orbit'` is idle. `reset(index?)` clears one slot or all.
- Outputs: `displacement` (m), `velocity` (m/s), regional `drive` (m/s²), `duration` (pulse seconds or zero), `age` (s). `drive` can feed `body.hold` if the hit is in world axes. Use a local mask to apply point displacement; do not treat it as another full-region translation.

```js
import {createInteraction} from './AfterformDynamics.mjs';

const hand = await createInteraction();
const tips = hand.fingers({centre: [0,0,1], outward: [0,0,1], across: [1,0,0], spread: .68});
const dent = hand.pressure(tips, tips[0].a, [0,0,1], .016);
const offsets = hand.pressureField(tips, new Float32Array(tips.flatMap(t => t.a)), [0,0,1], .016);
```

`fingers` returns five capsules `{a,b,radius,region}`; `spread` ranges from 0 to 1. Replace them with up to 32 tracked capsules; omit `b` for a sphere. Inputs and depth are in metres. `pressure` gives a single offset along the supplied surface normal. `pressureField` accepts packed XYZ `Float32Array` positions (up to 262144 points) and a single normal or matching packed normals, returning new packed offsets. Work near a local origin for float precision. Positive depth indents the centre and raises a compensating skirt. `pressureKernel(distance, radius)` exposes the normalized radial profile; the hand uses 2.85 times each capsule radius. No mesh picking, skinning, retargeting or rendering is performed. These are animation controls, not measured physical forces or an anatomical model.
