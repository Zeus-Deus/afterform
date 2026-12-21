# Afterform water for the web

Open **Ballast.html** or **Station.html** directly. Each works offline, even if you copy it out of this folder.

- **Ballast:** drag the buoy under, then release. Press **F** to see buoyancy and weight. Try 450 kg/m³, then 1,250: the first floats, the second sinks. **Esc** cancels a drag and pauses.
- **Station:** tap or drag on the water. Use **D** to see the field and **.** for one tick. Open `Station.html#canvas` for the CPU plot instead of WebGL.

## Bring the physics into a game

For the smallest working example, run `node Example.mjs` with Node 22+. It puts two spheres over your own seabed. After seven simulated seconds you should see about 45% and 72.5% immersion. Both bodies share the same water clock.

Copy **AfterformWater.mjs** into your game. It embeds WebAssembly and notices; it needs no renderer, engine, package manager or external request. In a browser, serve it as a JavaScript module and allow WebAssembly in your content security policy. Keep `AfterformWater.d.mts` beside the module for type checking and editor hints. Import `createShoal` from `./AfterformWater.mjs` in either JavaScript or TypeScript. The separate `station.wasm` is for testing or custom hosts.

```js
import { createShoal } from './AfterformWater.mjs';
const sea = await createShoal({ detail: 'low', sea: 'calm', bed: (x, y) => y > 3 ? null : -1 });
const surface = sea.sample(0, 0);
if (surface.kind === 'column') sea.splash(0, 0);
sea.step();  // one tick at 60 Hz
```

Coordinates are local metres, Z up. Input velocities are m/s. `bed` returns elevation in metres or `null` for a wall. It runs only when creating the world. The patch covers −4.8 ≤ x < 14.4 and −4.8 ≤ y < 4.8. Probe results distinguish `unknown`, `dry` and `column`. A sphere reports `forceN` in newtons, `immersed` as a fraction and `displacedM3` in cubic metres. The caller integrates the body, handles contacts and draws the scene.

Use `drag(x,y)` to move a paddle and `lift()` to release it. Disturbances are local to the central 9.6 m square. `sample` and `sphere` are read-only and exclude wakes by default. Request `{wake: true}` to inspect the disturbed water. `step(n)` takes 1–120 ticks. Create a second instance for a separate world.

These are portable water examples, not the Unreal player. Keep `WaterRuntime.txt` when redistributing. `SHA256SUMS` checks the extracted files, not the identity of the publisher.
