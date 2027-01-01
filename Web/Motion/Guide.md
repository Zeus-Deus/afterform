# Motion — a biped and two independent hands

Import `AfterformMotion.mjs`. It contains the WebAssembly and both learned networks. Keep `AfterformMotion.d.mts` beside it for TypeScript. No renderer, animation player, skeleton loader or additional model download is needed. Your game owns travel, collisions, mesh binding and drawing.

## Drive a character

```js
import { createMotion, defaultMotionRig, motionWalks, motionDances } from './AfterformMotion.mjs';

const rig = defaultMotionRig();
const terrain = (x, y) => 0.15 * Math.max(0, x - 1);  // world height
const actor = await createMotion({ rig, terrain, seed: 17 });
const speed = actor.naturalSpeed('Proud');
let x = 0;
function update(dt) {
    x += speed * dt;
    return actor.step(dt, { position: [x, 0, terrain(x, 0)], yaw: 0, walk: 'Proud' });
}
const pose = update(1 / 60);
console.log(pose.joints.leftKnee, pose.feet.left.grounded, motionWalks, motionDances);
```

Each factory creates an isolated solver. `step` is synchronous and returns an owned snapshot. Use metres, seconds, radians, +X forward, +Y right, +Z up. Positive yaw turns towards +Y. Vectors are `[x,y,z]`, rotations are quaternions `[x,y,z,w]`. Inputs can also be floating-point typed arrays. Use a fixed 1/60 s clock if possible. Each call accepts 0.000001–0.125 s and subdivides to at most 1/60 s, interpolating the target and shortest heading change. Pause by skipping updates. A solver is not reentrant.

- `position` is the world point on the floor **under** the character, not the pelvis. Supply its height even when using `terrain(x,y)`: the callback is for the feet and their path ahead, not for moving the character. It must return a finite world height synchronously and may be called many times. Without it the floor is level at the target height. To try stairs, use `x => 0.12 * Math.max(0, Math.floor(x / 0.32))` for both. The solver handles longitudinal slopes and ordinary steps; no wall, overhang, side-roll or moving-platform detection. A thrown or invalid sample cancels that frame.
- `position` and `yaw` persist if omitted, initially zero unless provided to the factory. `shift` adds a world translation to the previous targets and plants before the new absolute target is applied. Use it for a lift; move your terrain too. Coordinates are bounded to ±1,000,000 m, with automatic local rebasing. Jumps over 1.5 leg lengths replant immediately. `actor.reset(position?, yaw?)` starts a fresh stance and random sequence on the next step, defaulting to the original spawn.
- Everything else is per frame. `nod` is `[roll,pitch,yaw]` in radians. `reach.left` and `reach.right` each take `{position, rotation, weight}`. Target the wrist, not the fingertips. Rotation defaults to identity, weight to 1 (0 disables). Blend into a reach over several frames. Check `pose.handError.right` or `.left` in metres rather than assuming the arm can reach. The legs report their own `legError`.
- `pose.body` and `pose.velocity` describe the smoothed floor point, not the animated pelvis. `yaw` and `spin` are the solved heading and angular velocity. `amount` is locomotion intensity; `phase` and `dancePhase` are separate cycle fractions. `weight` is the current learned upper-body contribution.
- Query `pose.feet.left` and `.right` every step. `ankle`, `heel` and `toe` are actual world points including lift and toe bend. `grounded` comes from the walk or dance contact solver. `contact` is the heel or toe closest to its own ground when planted and `null` in the air. Use it for footprints and splashes. A terrain sampling error rejects the entire step, so retry after the floor is available. `plant` is the floor reference for the flat shoe's turning pivot, meaningful when planted, not a pressure centre. `tilt` is the planted walking slope pitch, negative uphill. Trigger footfalls on a false → true transition.

## Use your own bind pose

`defaultMotionRig(scale = 1)` returns a fresh example. Replace the points with **world bind positions in the character's own frame**, facing +X with the sole at Z=0, centred on the floor origin. Supply `pelvis`, `spine`, `chest`, `head` and these keys for both `left` and `right`:

| Example key | Meaning |
| --- | --- |
| `leftHip`, `leftKnee`, `leftAnkle` | Upper leg, lower leg and foot pivots |
| `leftShoulder`, `leftElbow`, `leftHand` | Upper arm, forearm and wrist pivots |
| `leftHeel`, `leftToe` | Back and front sole contact points, not bones |
| `leftBall` | Optional toe hinge; omit on both sides for rigid shoes |

Set `rig.girth` to how far the body reaches around each hip joint, in metres, and the arms swing around wide hips instead of through them. Try 0.12 to 0.16 for an adult. Default 0, off.
| `leftPalm` | Optional direction out of the palm; `hand.palm` for a matching hand |

Bind coordinates are limited to ±10 m. Use distinct joints, at least 2 cm per limb segment, separated hips, forward shoes and realistic human proportions. Left is negative Y. `actor.rig` is a copy of the input; editing it does not rebind. Create a new actor to change rigs.

`pose.joints` has the same keys except the sole samples and palm directions. Each entry has a world `position` and a **world rotation delta from bind**, not a parent-local rotation. For joint `j` and bind point `p`, the transformed point is `j.position + rotate(j.rotation, p - bindJoint)`. For a skinned mesh, set the world orientation to `j.rotation * bindWorldRotation` (quaternion product), then convert to parent-local transforms in hierarchy order. Do not apply a second root transform. Keep helper bones in their parent frames or interpolate them separately. Apply your engine's basis conversion consistently to bind and posed transforms.

## Choose motion

`motionWalks` lists exact, case-sensitive names. `Natural` is the procedural default. `Neutral` and the other 24 names are trained styles. `naturalSpeed(name)` returns a suggested m/s scaled by `legLength`, not an instruction to move. The model learns posture and step habits; gait still places the feet. Walk posture fades out when stationary.

```js
// Pass the desired mixture each frame. Move position with your own controller.
const moving = actor.step(1 / 60, {
    position: [x, 0, terrain(x, 0)],
    walk: { name: 'Drunk', to: 'Zombie', blend: 0.5, strength: 0.8, restless: 0.7 }
});
// Or stand in place and dance. Do not pass walk and dance together.
const dancing = actor.step(1 / 60, {
    dance: { name: 'House', to: 'Salsa', blend: 0.4, tempoBpm: 120, beats: 2, mirror: true }
});
```

Pass a string for a single style or dance. For mixtures, `blend` interpolates network codes from `name` to `to` (0–1, default 0). Use `strength` (0–1, default 1) to mix with procedural posture, not `Natural` as a code. Walk `restless` and dance `freedom` control variation (0–2, default 1); factory `seed` is an unsigned 32-bit integer, default 1. Dance `energy` scales travel (0–2, default 1); `tempoBpm` is beats per minute (0 for learned timing, otherwise 1–300), `beats` is beats per cycle (0.25–32, default 2). The native minimum cycle is 0.2 s. Positive dance strength activates footwork; omit dance to bring feet home. Ramp `blend` yourself for smooth transitions. A stopped dance resumes its clock when requested again. These examples are learned movement, not clips or music. Fast running, jumping, climbing and full-body collisions are not modelled.

Optional factory `style` settings (default; range) modify gait: `swagger`, `armSwing`, `bounce`, `energy`, `lift` (1; 0–3), `stepLength` (1; 0.3–2), `width` (0.72 hip spacings; 0.2–2), `toeOut` (0.1 rad; −0.8 to 0.8), `patience` (1.22 s; 0.75–4). Trained step habits also affect length, timing, width and lift.

## Put a prop in a hand

```js
import { createMotion, createHand } from './AfterformMotion.mjs';

const person = await createMotion();
const hand = await createHand({ side: 'right' });
const grip = hand.hold({ radius: 0.016, half: [0.07, 0, 0] });
const rotation = hand.facing([1, 0, 0], [0, 0, 1]);
const position = hand.wristFor([0.36, 0.24, 1.17], grip.position, rotation);
function holdFrame(dt) {
    const body = person.step(dt, { reach: { right: { position, rotation } } });
    const fingers = hand.step(dt, { wrist: body.joints.rightHand });
    return { body, fingers };
}
const { fingers } = holdFrame(1 / 60);
console.log(fingers.joints.index1, fingers.tips.index, fingers.prop);
```

Create one hand per side. `defaultHandRig('left' | 'right', scale = 1)` hangs down from a zero wrist. For a character, pass `{side, rig}` with `wrist`, `thumb`, `index`, `middle`, `ring`, `little` in the same bind axes as the body. Each digit is four positions: three joints then tip. `thickness` is **half** finger thickness (default 0.0075 m). The wrist may be the origin or the mesh bind wrist; all points including props must share that frame. Each step outputs 15 transforms (`thumb1` … `little3`) with the same delta convention as the body. The wrist defaults to world origin and identity rotation.

- Call `hold` once when acquiring a prop. The rounded box has core `half` extents in axes `side`, `up`, `face` plus `radius` on all sides. Axes default to the knuckle line and wrist-to-knuckle direction; `face` is their cross product. Set one extent to zero for a phone, two for a handle. By default the solver places the centre by the knuckles and seats it along the palm normal. Supply `position` to choose another bind-space centre, `seat: false` to keep it fixed. `hold` returns the seated **bind** prop; `fingers.prop` is its **world** pose. No rigid-body simulation is implied.
- `facing(fingers, knuckles)` aligns finger and little-to-index directions. `along(bar, forearm, held?)` rolls around a world bar to keep the wrist straighter; `held` is its bind direction, default `hand.across`. `wristFor(world, inHand, rotation)` places any point from hand bind space at a world target. Use the actual solved wrist for the fingers.
- Finger closing takes time. `clearance` reports the smallest sampled signed gap in metres for each digit (excluding the soft thumb base); a negative value means penetration. Check after settling. An arbitrary prop or hand may not fit. `release()` relaxes and detaches; `reset()` also clears dynamics. `setGoal('open')` or `setGoal({curl, swing, tuck, gather})` sets a non-prop target. `curl` is 15 radians values ordered thumb to little, base to tip. `swing` moves the thumb across the palm; `tuck` and `gather` are fractions. Reuse an output `shape` as a goal.
- Optional hand step inputs: `swing` arm speed (±100 rad/s), `life` loose motion (0–3), `grip` suppression of loose motion (0–1; defaults to 1 for a prop or explicit pose, 0 at rest). `grip` alone does not close fingers.

Keep the embedded data credits when redistributing. Most learned walks use modified 100STYLE data by Ian Mason, Sebastian Starke and Taku Komura ([CC BY 4.0](https://zenodo.org/records/8127870)). Casual, House and Salsa are examples learned from short generated clips, not additional motion-capture recordings.
