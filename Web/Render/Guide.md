# Keep your renderer

`AfterformRender.mjs` has no Three.js dependency. It maps the default Y-up game space (+X right, −Z forward) to local Afterform metres (+X forward, +Y right, +Z up). `origin` is a game-space position. Set `unitsPerMetre` to the size of one real metre in that scene. Keep a separate frame and simulation for spaces at different scales. Reset motion and trails after a portal or teleport; never interpret a scale jump as physical velocity.

```js
import {createFrame, createWaterTexture} from './AfterformRender.mjs';
import {createEnvironment} from './AfterformEnvironment.mjs';
const frame = createFrame({origin:[0,0,0], unitsPerMetre:1});
const water = await createEnvironment({wakes:'grid'});
const view = createWaterTexture(gl, water); // a WebGL 2 context owned by your engine
function tick(dt, id, player, stepLanded) {
    const p = frame.toSimulation([player.x, player.groundY, player.z]);
    const impacts = stepLanded ? [{point:p, radius:.14, strength:.5}] : [];
    if (!water.step(dt, {id, follow:p, impacts})) return false;
    return true;
}
function draw(player) {
    const [x,y] = frame.toSimulation([player.x, player.groundY, player.z]);
    const texture = view.update([x,y]); // centre of the requested snapshot, not its lower corner
    // Bind texture in your own draw pass. This does not advance physics.
}
// On teardown: view.dispose();
```

Only emit impacts at a valid water surface. The default 81×81 texture spans 4.8 m. For an existing ocean material, keep distant ripples, reflections and lighting. Add the **local** perturbation from this texture near the player. Use your free sampler unit. Coordinate mapping for metres `(x,y)` in simulation space:

```glsl
vec2 uv = 0.5 + (positionXY - centreXY) / (vec2(textureSize(patchMap, 0)) * cellM);
vec4 field = texture(patchMap, uv);
float lift = field.r;
vec3 n = vec3(field.gb, sqrt(max(0., 1. - dot(field.gb, field.gb))));
vec3 normalYUp = vec3(n.y, n.z, -n.x);
```

Use a highp sampler. Blue is the second horizontal normal component. Alpha is aeration (negative for no free surface); ignore invalid samples and fade out at the patch boundary. The texture is RGBA32F with nearest sampling: no float filtering or render-target extension needed. Bilinearly blend four taps yourself if desired. `update` restores texture binding, unpack buffer and pixel-store settings. After loss, wait for the renderer's context-restored event before the next update. For **WebGPU**, import `createWebGPUWaterTexture` from the same module. Pass your `GPUDevice` instead of `gl` and use `view.update([x,y]).createView()` with `textureLoad` and an `unfilterable-float` binding. Reuse that view across updates; `dispose()` destroys the texture. Handle device loss in your renderer and build a new adapter for the new device. Both render paths display the same CPU simulation and use the same channel order; neither requires GPU compute.

`frame.toWorld` and `frame.toSimulation` transform points. `direction` and `inverseDirection` omit the origin and scale. `heading` negates a Y-up yaw in radians. Use `toWorldRotation` for an xyzw **rotation**, not for a direction. `positions(src, dst?, owners?)` writes packed xyz triples; optional render-vertex owner indices preserve UV splits. The handedness change reverses triangle winding: swap the last two indices of each triangle when required. For dynamic meshes, refresh normals and bounds after updating the position attribute.
