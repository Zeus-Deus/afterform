# Afterform water · 0.11.0

The game supplies the surface or uses a built-in model. A reader asks **where is the water, how deep is it, and how is it moving?** Gameplay, wetness, buoyancy and your renderer can all read that answer without advancing it. The sample art is not a dependency. The earlier `UAfterformWaterComponent` and `af::Wake` are still available.

## Unreal: first contact

From the kit, preview with `python3 Tools/Shore/install.py /path/to/Game.uproject environment`, then repeat with `--apply` and rebuild the Editor target. This selects **AfterformCore + AfterformEnvironment**. Already installed? See [Updates](Updates.md), especially for early providers with a boolean advance callback. Add both module names to your calling module's `Build.cs` for C++.

1. Add **Afterform Flow** to your actor. Call **Initialize Flow** with an origin near the action, depth in cm, a gravity vector in cm/s², density in kg/m³ and, optionally, a current in cm/s. Leave **Source** empty for the built-in sea. Use **Add Swell** to add a travelling wave (e.g. direction +X, amplitude 6 cm, wavelength 500 cm, phase 0 radians).
2. Call **Advance Flow** once per fixed step, not once per body or camera. Supply an increasing integer ID, a duration such as `1/60`, the patch centre, and arrays of world-space motions or impacts. An impact point is a surface coordinate, not an arbitrary submerged collision. IDs may start at zero. A duplicate, invalid batch or unavailable sampled tile returns false without advancing. Retry a rejected step with corrected inputs. **Clear Flow** clears the clock, ID history and wake, not the source's own state.
3. **Read Water** returns the surface point, normal, velocity, signed immersion, bed depth and aeration. Turn off **Include Wakes** when feeding a body's own source. **Pontoon** returns a spherical displacement estimate, relative drag and gauge pressure, without applying forces. Supply velocity at the probe, including angular motion. In standard UE units multiply N by 100 for `AddForceAtLocation`; if applying a separate torque, multiply N·m by 10,000 for `AddTorqueInRadians`. Do not add a moment a second time after applying force at an offset.

**Own your model, not a fork.** Implement `IAfterformWaterSource::ReadAfterformWater` on a separate Blueprint or C++ object. Pass it to Initialize Flow. The interface reads world centimetres and seconds synchronously on the game thread. The flow rebases UE double coordinates against the chosen origin before narrowing to floats. Return `Unknown` if data are missing, `Dry` for a known bank, `Column` for a water surface (even when the point is above it) or `Volume` for a flooded space with no free surface. A Column's positive signed immersion is measured down from the surface, **not** from the bed; a point below the bed is outside. A Volume needs a nonnegative pressure head and velocity. Do not query or advance this component recursively from the callback. A source must answer consistently throughout a batch; synchronize history yourself for moving tiles. The setup current transports local wake history and is not added to an external source's velocity.

The [extension registry](Extensions.md) is optional. Its `water` label describes capabilities, not a solver or loader. Give a body or provider exactly one owner; do not also tick it in the registry. A game can replace a source, a wake algorithm or a material independently. Retain the extension in your project's own module when updating the official kit.

### Reuse Epic Water (optional)

Enable the engine **Water** plugin in *your* project and add `Water` to your game's `Build.cs`. Copy both `Examples/Water/EngineWater/CoveWaterBridge` files to that module. Set `Body` to your registered `UWaterBodyComponent` and specify a positive coverage rectangle **inside** that body; pass the bridge as Source. For irregular banks replace the rectangle test with your actual mask. Epic's closest-spline query is not proof of containment. The adapter checks failed queries and exclusion volumes, uses UE's current wave snapshot and expects UE +Z up. It cannot rewind the engine to an arbitrary sample time. In UE 5.9, the Water plugin narrows the absolute water-plane Z to a float before computing immersion (`WaterBodyComponent.cpp`). Keep the lake near local Z zero when centimetre precision matters: rebasing in Afterform cannot recover height already lost upstream. Use one buoyancy implementation per body. No engine Water, experimental WaterAdvanced, Niagara or PlayRelay dependency is added to the runtime modules.

## Portable C++20

Include the `Public` directories of the selected modules. Use ordinary IEEE floating-point semantics (no finite-only/fast-math assumptions). `AFHydro.h` and `AFWaterFilm.h` need Core alone. The following provider has no Unreal or renderer dependency:

```cpp
#include "AFHydro.h"
#include "AFHydroForces.h"
#include "AFWakePatch.h"
#include "AFWaterStep.h"

bool poolExample()
{
    using namespace af::hydro;
    auto surface = [](af::Point p, double) {
        return Sample::column({p.x, p.y, 0}, {0, 0, 1}, {80, 0, 0}, -p.z, 170);
    };
    Fluid fluid;
    WakePatch wakes;
    StepOwner clock;
    if (!wakes.configure({}, fluid)) return false;
    Motion held{{0, 0, 0}, {0, 0, 0}, 12, 12};
    WaterStep step{};
    step.id = 1;
    step.dt = 1.f / 60;
    step.transport = {80, 0, 0};
    step.motions = &held;
    step.motionCount = 1;
    if (!clock.advance(wakes, surface, step)) return false;
    auto base = query(surface, {10, 0, -2}, clock.time());
    auto visible = overlay(base, wakes, fluid);
    auto load = sphereLoad(base, fluid, 12, {}, {});
    return visible.inside() && load.forceN.z > 0;
}
```

Keep the clock and patch alive between steps. `QueryVersion == 1` is the portable sample contract. All `af::Point` positions and radii are **cm**, velocities **cm/s**, times **seconds**. The shallow-water patch alone takes SI inputs; `AFShoreSource.h` maps those into the contract. Fixed-step and owner inputs are synchronous and borrowed. Rebase local coordinates near the action. Wind-swept surface optics, sounds, input, multiplayer authority and how the player swims remain game code.

| Need | Header and tradeoff |
| --- | --- |
| Offshore waves | `AFSea.h` · finite-depth, current-advected, linear wave sum. Bounded slope, no overturning. |
| Surveyed river | `AFReach.h` · two input cross-sections and signed volume flow (m³/s), conserved over each modelled cross-section. Not a terrain solve. |
| Falling water | `Sheet` in `AFReach.h` · ballistic flight, width and flux-based thickness to a receiving plane. No droplet breakup or implicit pool connection. |
| Spray | `AFSpray.h` · evaluate an airborne parcel at an age with constant gravity, wind and optional linear drag. The game owns emission, landing, lifetimes and rendering. |
| Wet/dry run-up | [Shallows](Shallows.md) · finite volumes, variable bed, walls and open x reservoirs. Use actual `advancedS`, including a short step at the cost cap. `ShoreSource` borrows the patch, so do not move or destroy it while bound. |
| Wet history and foam | `AFWaterFilm.h` separates coating and retention; `AFSurfaceTraces.h` transports a passive convergence signal one cell per axis at most per call. Call after the depth solve. Neither changes mass. |
| Moving limbs, hulls | `AFWaterContact.h` · first bracketed chain crossing and a swept elliptical contact relative to fluid motion; no submerged ripples. Split paths at known shoreline crossings and discontinuities. |
| Buoyancy, underwater | `AFHydroForces.h` · cap volume clipped by a locally parallel bed, pressure, drag and torque. Sum spaced, non-overlapping probes. Not hull CFD or a swim controller. |
| Sparse reads | `AFRingWake.h` · up to 16 advected analytic packets, no lattice. Good for a few probes, not a full-screen per-pixel CPU shader. |
| Dense reads | `AFWakePatch.h` · bounded travelling grid, fixed rim, viscosity, current, sleep and reset. Upload its row-major array before the next write. This local perturbation does not feed back into the shallow-water mass balance. |

**Replace a response without a fork.** [FoamTrail.h](../Examples/Water/FoamTrail.h) is a small example for stylized water. Copy it into your game. It uses fixed storage for 24 moving marks and changes only the foam signal: no waves or body forces. [WaterTrail.cpp](../Tests/Shore/WaterTrail.cpp) drives it with a custom river and the same `StepOwner` and `overlay` used by the stock grid and rings. Build it with your game or run `python3 Tests/Shore/test_hydro.py`. The UE `Wakes` dropdown selects stock implementations; a custom C++ backend lives in its own game component, not a new enum in the official plugin.

For a custom backend follow the `AFWaterStep.h` contract: validate the entire step in `canAdvance`, reject invalid `follow` without altering state and make the post-preflight commit infallible. The single-threaded owner rejects repeated or decreasing IDs, nested advances, non-finite motion and steps outside `(0, 0.125]` seconds. A nested reset is ignored. Do not edit the borrowed inputs or the backend inside a sample callback. Hits outside the local window can be discarded. Choose the grid for dense near-field reads, rings for sparse probes or Off for queries alone. `configure`/`InitializeFlow` is an explicit reset, not a promise of invisible state transfer across methods. No dedicated GPU is needed for these CPU solvers. Benchmark the *whole game* separately from the solver.

## Keep an existing world in metres

For a Z-up heightfield, `AFMetricSource.h` is the boundary between the two unit systems. Supply **elevations**, not a positive depth as the second height. The point passed to `fromMetres` is in local **cm** relative to the given world origin in **metres**. It rebases the surface and bed before narrowing. A river, an ocean tile or an analytic surface can all answer the same call:

```cpp
#include "AFMetricSource.h"
using namespace af::hydro;
auto field = [](double xM, double yM, double seconds) -> MetricColumn {
    if (yM < 0.) return {};                         // missing tile
    double tide = .08 * std::cos(seconds + xM*.2);
    return {tide, .1 - .04*yM, {.3f, 0, 0}, .1f};  // surface m, bed m, velocity m/s, aeration
};
MetricOrigin centre{15., 12., 0.};
auto read = [&](af::Point p, double t) { return fromMetres(field, centre, p, t, .05); };
auto sample = query(read, {0, 0, -20}, 2.0);
```

A positive final argument estimates the normal from four neighbouring heights at the same instant, using one-sided slopes beside a dry or missing neighbour. Omit it for a single call with a locally horizontal surface. Return `{}` for missing data, `bedM >= surfaceM` for a known dry point. Velocity is **water motion**, not the body's speed, the UV animation speed or the gradient of height. Use the full `Sample` contract for arbitrary gravity, supplied normals, ceilings or sealed volumes. Run `Tests/Shore/WaterMetric.cpp` for a large-origin, moving-level example. No provider, callback or displaced object should be stored in an official plugin folder.

## Water in a web game

For characters and water together, use the [full Web SDK](https://github.com/Zeus-Deus/afterform/tree/v0.11.0/Web) from the release. The command here builds just the original Shoal water example.

Use the source project or plugin kit. With Python 3.11+ and **WASI SDK 35**, run:

```sh
python3 Tools/Water/build_web.py --sdk /path/to/wasi-sdk --out Saved/Water/Web --bundle
```

`--bundle` also makes a standalone water-only ZIP (`-Water.zip`) with the examples, module, raw Wasm, runtime notices and checksums. Extract it and run `node Example.mjs` with Node 22+ to try two bodies on one game-owned clock. The browser examples need neither Node nor Unreal.

Open `Station.html` for a plan view, or `Ballast.html` to lift, sink and refloat a buoy. Each file runs offline by itself.

**Try Ballast:** press **F** to compare the vertical water load and weight. Drag the buoy down and release during play. In still fresh water a 450 kg/m³ buoy settles about 45% submerged; at 1,250 kg/m³ it sinks. At the bottom the status also shows the estimated upward support at rest, not the collision impulse. The illustrated game owns its guide damping, stop and input. When paused, select the buoy and use **↑ / ↓** to move 5 cm, **Home / End** for the bed or upper limit and **.** for one tick. **Esc** cancels a drag and pauses.

For your own game, import **`AfterformWater.mjs`** instead. It embeds the same Wasm and runtime notices, but has no DOM, renderer, fetch or animation loop. For TypeScript, copy `AfterformWater.d.mts` next to it. Check `kind === 'column'` before reading a surface. The type checker can catch an asynchronous bed callback, a missing domain check or a write to the simulation clock. Serve it with your game as a JS module; allow WebAssembly in your CSP. `station.wasm` is a separate copy for hosts and tests, not another required request.

```js
import { createShoal, apiVersion } from './AfterformWater.mjs';
if (apiVersion !== 1) throw Error('Check the water binding');
const sea = await createShoal({
    detail: 'low', sea: 'calm',
    bed: (x, y) => y > 3 ? null : -1 + .1 * Math.cos(x)
});
// One owner calls this every 1/60 s. Here the game constrains a sphere to a vertical guide.
const dt = 1 / 60, radius = .21, mass = 450 * (4 / 3) * Math.PI * radius ** 3;
let z = .27, vz = 0;
function fixedTick() {
    const water = sea.sphere(.15, 0, z, radius, {vz});
    if (water.kind === 'unknown') throw Error('Outside the patch');
    vz += dt * (water.forceN[2] / mass - 9.80665 - 3.1 * vz);
    z += dt * vz;
    sea.step();
}
```

* **Local SI, Z up.** The patch covers `-4.8 ≤ x < 14.4`, `-4.8 ≤ y < 4.8` metres. `bed(x,y)` runs once per cell centre at setup. Return a bed elevation in ±20 m, or `null` for a solid cell. Omit it for open sand. Low/medium/high use 64×32, 96×48 and 144×72 cells. For the native equivalent use `Shoal::resetOn(profile, scenario, false, survey)` with a callable returning `station::BedCell{heightM, solid}`; it can capture your map. No ongoing callback or global world is needed.
* `sea: 'calm'` starts level; `'coast'` (default) includes the example's offshore drive. `marker` defaults to `false`. If enabled, keep its mooring wet. Each instance has its own memory, `timeS` and impulses. The game owns collision stops, gravity on the body, camera and appearance. See `Examples/Water/Web/Ballast.js` for a full caller and `Harbour.js` for an independent illustration.
* `sample(x,y,z)` reports `unknown`, `dry` or `column`. A column includes `inside`, `surfaceM`, `immersionM`, `depthM`, `pressurePa`, `normal`, `velocityMS` and `aeration`. `sphere(x,y,z,radius,{vx,vy,vz})` also gives `forceN` (XYZ newtons), `immersed` (volume fraction) and `displacedM3`. Input velocities are in m/s. Both queries return copies, never step, and exclude local wakes by default. Pass `{wake:true}` for the disturbed surface. Do not feed an object's own wake back as its base current.
* `splash(x,y,strength)` is one signed disturbance, not a force. `drag(x,y)` sets the paddle endpoint; `lift()` releases it. These act on the local 9.6 m wake patch around the origin, not the whole offshore reservoir. Check the returned boolean for a missed hit. `step(n)` consumes 1–120 ticks and distributes held motion over those ticks; release after the last intended step. Advance every body on the same clock, not once per body or render. If a batch fails, discard the instance instead of blindly replaying a partial advance.

## Verification

`Shoal.h` is **sample code** in `Source/Afterform/` (or `Examples/Water/` in the kit). The same C++ station supplies a driven beach, wet-front history, a moored spherical float under load and an impact grid to the web example. Its WebAssembly module exposes typed arrays, not UE APIs, Blueprints or a packaged UE game. The aerial colours, wind ripples and caustics are illustrative. `#canvas` selects the fallback plot. With the canvas focused, Space plays/pauses, `.` steps once, `R` resets, `D` toggles the field view, and Enter drops a disturbance. Tap for an impact or drag for a moving wake. On a focused button, Space activates that button. Both pages use `FrameClock.js` to batch at most six 60 Hz ticks per frame. They discard long stalls instead of trying to catch up after a tab switch. Rendering can run below real time under load.

```sh
python3 Tests/Shore/test_hydro.py
python3 Tests/Shore/test_hydro.py --sanitize
python3 Tests/Shore/test_counterflow.py
python3 Tests/Shore/test_water_bench.py
python3 Tests/Shore/test_water_bundle.py --sdk /path/to/wasi-sdk  # optional: --tsc /path/to/tsc
python3 Tests/Shore/test_water_game.py Saved/Water/Web/AfterformWater.mjs
python3 Tests/Shore/test_ballast.py Saved/Water/Web
python3 Tests/Shore/test_water_clock.py Saved/Water/Web
python3 Tests/Shore/test_water_web.py --wasm Saved/Water/Web/station.wasm --page Saved/Water/Web/Station.html
UE_ROOT=/path/to/UE_5.9 python3 Tests/Shore/consumer.py --layer environment
UE_ROOT=/path/to/UE_5.9 python3 Tests/Shore/consumer.py --layer environment --engine-water
```

The first UE test opts out of Epic Water and the engine defaults that load it indirectly. It checks the build receipt and the running game. The second explicitly adds the bridge and queries a real lake. These opt-outs belong to the blank test projects; the installer never disables engine plugins in your game.

The CPU benchmark warms up before sampling. The first three rows compare 16 identical base queries with local wakes disabled or asleep. The moving-contact runs also advance a disturbance and take 16 local readings. `buffer_bytes` counts only the owning solver’s heap buffers; rings have inline storage. The shallow-water cases include two finite-volume arrays, not optics, texture uploads or rendering. Do not convert these microseconds into a game frame rate.

Use Python 3.11+, Clang or GCC. The browser build uses WASI SDK 35. Browser QA adds Playwright, Pillow and a local Chromium; UE consumer QA uses Linux `bwrap` with user namespaces. The HTML embeds the module and [runtime notices](Notices/WaterRuntime.txt); no server or downloads are needed to play it. Keep the notices when sharing the file. The test compares centre wet edge, float, wake peak, summed air and depth over three budgets to native C++; this is numerical agreement on one route, not a guarantee of network determinism across platforms.
