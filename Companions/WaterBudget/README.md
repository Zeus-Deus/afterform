# Water budget · optional game policy

Open `WaterBudget.html` in the companion download, then press **Run test**. Choose how much CPU time one water step may use. Nothing is installed, uploaded or changed in your game. Run it on the device you care about, with the tab visible. Use **Stop** or **Esc** to discard an incomplete run.

## Use the policy without the page

Put `WaterBudget.mjs` beside `AfterformWater.mjs` from the separate Afterform Web kit (API 1). In a module worker or Node 22+:

```js
import { createShoal } from './AfterformWater.mjs';
import { measure, recommend } from './WaterBudget.mjs';

const samples = await measure(createShoal);
const detail = recommend(samples, 2, 'medium'); // 2 ms allowance; cap at medium
if (detail !== null) {
    const water = await createShoal({detail}); // new game world
    water.step(); // one 60 Hz simulation tick
}
```

`recommend` returns the highest eligible setting or `null` if nothing fits. Call it again to change a ceiling or allowance without re-running the test. The policy does not reload live state. Prefer a fixed agreed profile in synchronized games or replays: different grids need not give identical trajectories. A no-fit result means try a lighter workload or a different method, not that any device is guaranteed to work on low.

`measure` takes the factory, **not your live world**. Optional `{signal, onProgress}` accepts an `AbortSignal` and a callback receiving `{detail, completed, total}`. Use a worker to keep a busy device responsive. On a coarse clock a zero-length window raises an error instead of being scored as instantaneous. No renderer or wall-clock animation is involved.

## What the numbers mean

Each setting starts with a fresh coastal simulation, marker and 16 buoyancy queries every step. After 120 warm-up ticks it records 480 ticks with four splashes and four 30-step strokes. The test averages groups of eight steps. Median, P95 and max refer to **60 window averages** per setting, in milliseconds per step. P95 is the 57th smallest. Neither these timings nor a real-time simulation clock measure rendering FPS. The chart is the marker height over the eight measured simulation seconds.

The CSV includes each window end tick, duration per step, final marker height in metres, summed vertical water forces in newtons and summed surface elevations in metres. The sums are for comparing runs, not a single body's force or height. CPU load, timer precision, power settings and the browser affect timings. Change the game-side workload for your own scene.

## Rebuild and test

`WEB` is the path to a trusted, complete `Afterform-Web` directory; use new output directories. Python 3.12+ and Node 22+ are sufficient for building and the headless check. For offline UI QA also use Linux namespaces, Chromium, Playwright and Pillow.

```sh
python3 -IB build.py "$WEB" ../Built
node Tests/test_budget.mjs "$WEB/AfterformWater.mjs"
unset DISPLAY WAYLAND_DISPLAY XAUTHORITY NODE_OPTIONS PYTHONPATH
unshare --user --map-current-user --net -- python3 -IB Tests/test_page.py \
    ../Built/WaterBudget.html "$WEB" ../Checks
unshare --user --map-current-user --net -- python3 -IB Tests/replay.py \
    ../Checks/Observed.csv "$WEB/AfterformWater.mjs"
```

The page embeds the stock Web module and runtime notices. The build verifies those inputs against the supplied checksum list, which checks integrity, not the identity of the supplier. Keep the notices when copying the file.
