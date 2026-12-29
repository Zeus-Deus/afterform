# One world, one clock

If your engine already advances physics at a fixed rate, call the layers there. Don't install another timer. Otherwise:

```js
import { createClock, createExtensions } from './AfterformExtensions.mjs';
const clock = createClock(); // 60 Hz, at most six ticks per frame
const world = createExtensions();
let time = 0;
world.register({
    descriptor: {id:'catkin', version:1, capabilities:['guides'], providers:['ears']},
    canAdvance(dt) { return dt > 0; },
    advance(dt) { time += dt; },
    reset() { time = 0; },
});
const frame = clock.advance(1/30, (dt, id) => world.step(dt));
```

Pass **elapsed seconds** from the game loop, not a millisecond timestamp. `advance` returns `steps`, `dropped` seconds (stalls), `blocked` and interpolation `alpha`. A tick callback returns nothing or `true` for success, `false` *only before writing any state* to block the tick. Retry with `advance(0, ...)`. A callback error may have changed state: recover your world and reset the clock before continuing. On a pause or visibility change, rebase your frame timestamp instead of advancing by the entire gap.

The JS registry mirrors the engine provider contract; it does not load files, discover code or tick on its own. Use a unique `id` and `providers` (1–64 ASCII letters, digits, dot, colon, dash or underscore each), a positive integer version and one or more distinct capabilities: `contact`, `tissue`, `guides`, `fasteners`, `materials`, `water`. Check `register` for `false`. Metadata and callbacks are captured at registration. `list()` is sorted by ID. `unregister(provider)` resets that provider.

`step` takes seconds in (0, 0.125]. Each `canAdvance` must be a **pure synchronous preflight**. A refusal advances nobody. Only then do all `advance` callbacks run in registration order. Commits and resets must not throw, return a value, queue async work or mutate membership. A violated commit contract faults the registry until a successful `reset()`; arbitrary external state cannot be rolled back. Wrap functions that normally return results in a block body. Never advance the same layer from both your frame loop and a provider.
