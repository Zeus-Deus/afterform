# Keel · bring your own water

Open `Demo/Keel.html` in Chromium. Drag the orange crate, switch to **Swell** and paddle beside a float. Use **Step** for one 60 Hz tick. The two gauges report the upward force used during the last step; the deck shows the resulting pose. **How the ferry works** saves a CSV or either JavaScript module with no server.

## Use it without the ferry

Copy `Demo/AfterformKeel.mjs` into your game. Keep `AfterformKeel.d.mts` beside it for TypeScript. The module embeds the Wasm and runtime notices; there is no renderer, fetch or animation loop. Run this from an `.mjs` file in the same folder (Node 22+ or an ES-module browser, allowing WebAssembly):

```js
import { createKeel } from './AfterformKeel.mjs';

const source = (x, y, z, t) => x < -5 ? { kind: 'unknown' } :
  { kind: 'column', surfaceM: 0, depthM: 2, velocityMS: [.25, 0, 0] };
const sea = await createKeel({ source, wakes: 'rings' });
const pair = [-.9, .9].map(x => ({ armM: [x, 0, 0], radiusM: .38 }));
const load = sea.hull([0, 0, 0], pair, { wake: true });
if (load) {
  console.log(load.forceN, load.torqueNm);
  sea.step(); // once per world tick, after all bodies have read it
}
```

This returns a **load**, not a new body position. Your game owns gravity on the body, integration, constraints, bottom contact, input and rendering. `Demo/Tender.mjs` is one example: two non-overlapping spherical floats, vertical motion and rotation around the transverse Y axis, horizontal translation constrained, with a damped cargo rail. It uses water loads, gravity and damping, not a prescribed tilt. The paddle is a disturbance, not a second shove on the boat. These approximations are for games, not naval engineering.

## Replace one part

- **Surface.** Supply a synchronous, side-effect-free function of local X, Y, Z in metres and the water time in seconds. Z points up. Return `column` (surface altitude and positive surface-to-bed depth), `dry`, `volume` (a flooded volume with non-negative pressure head `headM`, no free surface) or `unknown` (data unavailable). Optional velocity is in metres per second; a column can include an upward unit normal and visual aeration from 0 to 1. `inside` means the point, not the entire sphere. Pressure is gauge pressure in Pa. No read moves the clock.
- **Probes.** `sample(x,y,z)` reports coverage. `sphere(x,y,z,radiusM)` and `hull(centreM,points)` return `null` on unknown coverage, or zero load on dry ground. A hull uses 1–32 already rotated, world-oriented offset arms from your chosen reference point. Provide its linear velocity and angular velocity in radians/s. Each pontoon sees `velocityMS + omegaRadS × armM`. Use net force and moment about the reference point, **or** the separate forces at their offsets, never both. Give each location locally consistent depth and slope. This approximates a shape with spheres; collisions and overlap are not solved.
- **Provider change.** `sea.replace(next, [[0,0,0], [1,0,0]])` preflights 1–32 points at the current clock. Unknown returns `false`; malformed data throws. The previous function, time and wake are retained on rejection. A pass cannot predict future coverage. If a later read returns `null`, stop the whole body update and retry when all probes are available. Callbacks cannot operate on this same world recursively.
- **Wake.** Default `off`; `rings` evaluates up to 16 impulse packets, `grid` advances an 81 × 81 local patch. These are different approximations, not identical waves or graphics settings. Reads exclude disturbance unless you pass `{wake:true}`. `splash(x,y,strength,radiusM)` is local to the origin within 4.8 m, requires a column at the input, accepts strength −2 to +2 and radius 0.12–1 m. Returns `false` if off, zero or rejected. A grid impulse starts as velocity; ring packets start displaced. Fields are not a shoreline solver and do not screen waves behind obstacles.
- **Switch.** `sea.setWakes('grid')` preserves a live wake by declining a different method (`false`). Wait, `clear()` or explicitly pass `{discard:true}`. This changes neither time, provider nor body state. No conversion of live wake data is implied. Changing providers keeps disturbances in the same coordinates; clear explicitly before moving to an unrelated place.
- **Time.** `step(1)` advances 1/60 s; 1–120 ticks per call. Optional second argument `[vx,vy]` advects only the wake. `makeTender(sea)` owns this clock; do not call `sea.step()` as well. If the demo stalls, its presenter caps catch-up at six ticks. The CSV retains the last 1,800 accepted ticks, starting after the first step. Each instance has its own fixed 1 MiB Wasm memory; JS and graphics are additional.

Designed for local coordinates, not global survey positions: rebase positions within ±10 km, depths 0.0001–10,000 m, probe radii 0.0001–100 m and arm components ±100 m. Density defaults to 1,000 kg/m³; range 1–5,000. Rebase before doing precision work. The native solver uses float centimetres internally. See `AfterformKeel.d.mts` for the type contract and [tests](Tests/README.md) for reproduction.

## No fork required

`Probe.cpp` binds stock **AfterformCore + AfterformEnvironment**. The host supplies the query, so changing the water in JavaScript does not require C++ compilation. Rebuild the companion against a new compatible kit when changing Afterform itself. Keep these files in your game, not inside a managed plugin. The stock installer does not install this companion. This WebAssembly example is not a port of Unreal, Chaos or Epic Water. It uses the same portable water functions as the native C++ example.
