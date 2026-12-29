# First-person steps in a Y-up world

Keep your controller, collision tests, mouse look, shaders and input. `createFootsteps` runs an invisible Motion biped under the camera. No player mesh, Three.js or skeleton is required. This is a walking model, not physics for flight, swimming or vehicles.

```js
import {createFootsteps, createFrame, createEnvironment, createWaterTexture} from 'afterform';
const frame = createFrame({origin:[0,0,0], unitsPerMetre:1});
const feet = await createFootsteps({frame});
const sea = await createEnvironment({wakes:'grid', origin:[0,0,.06], depth:.08});
const waterMap = createWaterTexture(gl, sea); // optional, raw WebGL 2
let centre = [0,0];
function afterControllerTick(dt, player) {
    const event = feet.step(dt, {floor:[player.x, player.floorY, player.z], yaw:player.yaw});
    const impacts = event.impacts(sea); // a separate read: dry = [], missing = null
    if (impacts === null) return; // sample policy here: skip missing water, never repeat a committed actor tick
    centre = event.follow.slice(0,2);
    if (!sea.step(dt, {follow:event.follow, impacts})) throw Error('Unexpected missing water');
    for (const contact of event.landings) {
        // Place your own footprint or sound at contact.world (game coordinates).
    }
}
function beforeWaterDraw() {
    return waterMap.update(centre); // bind this texture in your water shader, see Render.md
}
```

If the controller already runs at 90 Hz, call `afterControllerTick(1/90, player)` once after each simulation step and `beforeWaterDraw()` once per displayed frame. Do not start a second clock or pass render time to both. Use `1 / scale` as `unitsPerMetre` when the game divides world-space travel by `scale` to enter a miniature.

A positive game yaw about Y turns left from −Z. `floorY` is the floor under the shoes, **not** the bobbing eye height. Supply the actual height here even with `floorAt(x,z)` for slopes and stairs. A landing uses the heel or toe closest to the floor at its own position, so a toe-first step places both the footprint and the water sample at the toe. Keep `floorAt` synchronous and available under both ends of each shoe; without it the floor is level at `floorY`. A first step, a reset or a long jump plants the feet without a false impact. The optional `walk`, `rig`, `style` and `seed` match Motion. Foot contacts at 0–38 cm below a free surface, within the column and allowing a 6 mm tolerance, produce shallow-water impacts. Otherwise use `event.landings` and your own wetness rules. `point` and `follow` are local simulation metres. Multiple actors share one sea step: combine their impacts before advancing that world. The dense patch is local to the chosen `follow` point; assign separate patches for distant players.

For a portal, call `feet.reset()` and clear or switch the water state. If scale or coordinate origin changes, use a separate frame and feet instance for the new space. Never advance on a paused or unloaded frame. The example uses a fully resident sea; for streaming, preflight the controller's destination and nearby water tiles before moving. Without a bundler use `./Afterform.mjs` as the import path or copy Steps, Render and Motion alongside each other and import their individual factories. Add Environment for water.
