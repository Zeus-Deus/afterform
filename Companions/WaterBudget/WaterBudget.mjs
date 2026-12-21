// Game-owned loading policy. No renderer, user-agent sniffing or host game state.
const levels = ['low', 'medium', 'high'];
const batch = 8, windows = 60, warm = 120;
const probes = Array.from({length: 16}, (_, i) => [.6 + (i % 4) * .36, (Math.floor(i / 4) - 1.5) * .62]);

// A window is the average cost of eight complete steps, to reduce browser timer noise.
export function summarize(ms) {
    if (!Array.isArray(ms) || ms.length !== windows ||
        !Array.from(ms).every(t => Number.isFinite(t) && t > 0))
        throw new RangeError('Expected 60 positive measurements. Check the clock resolution.');
    const t = ms.slice().sort((a, b) => a - b);
    return {median: (t[29] + t[30]) / 2, p95: t[Math.ceil(t.length * .95) - 1], max: t.at(-1), windows};
}

// No fallback disguised as a fit. The caller sets both its budget and optional ceiling.
export function recommend(records, budgetMS, ceiling = 'high') {
    if (!Number.isFinite(budgetMS) || budgetMS <= 0 || !levels.includes(ceiling))
        throw new RangeError('Expected a positive budget in ms and a supported detail ceiling.');
    if (!Array.isArray(records) || records.length !== levels.length)
        throw new RangeError('Expected one result per detail.');
    const costs = new Map();
    for (const {detail, ms} of records) {
        if (!levels.includes(detail) || costs.has(detail)) throw new RangeError('Invalid or duplicate detail.');
        costs.set(detail, summarize(ms).p95);
    }
    const eligible = levels.slice(0, levels.indexOf(ceiling) + 1);
    return eligible.reverse().find(d => costs.get(d) <= budgetMS) ?? null;
}

function tick(water, i, counts) {
    const phase = i % 120;
    if (phase === 30) {
        if (!water.splash(.73, .15, 1.35)) throw Error('Splash rejected.');
        counts.impacts++;
    }
    if (phase >= 60 && phase < 90) {
        if (!water.drag(.45 + .04 * (phase - 60), -.5)) throw Error('Stroke rejected.');
        counts.drag++;
    }
    if (phase === 90) water.lift();
    const time = water.step();
    let force = 0, level = 0;
    for (const [x, y] of probes) {
        const p = water.sphere(x, y, 0, .115, {wake: true});
        if (p.kind !== 'column' || !(p.immersed >= 0 && p.immersed <= 1))
            throw Error('Probe lost water coverage.');
        level += p.surfaceM;
        force += p.forceN[2];
        counts.loads++;
    }
    const z = water.marker.z;
    if (!Number.isFinite(z + force + level) || !(Math.abs(time - (i + 1) / 60) < 1e-5))
        throw Error('Invalid water signal or step.');
    return [z, force, level];
}

// Supply the stock factory, not an already running game instance. All work happens on
// disposable worlds. Time only the workload: progress, yielding and setup are excluded.
export async function measure(createShoal, {signal, onProgress} = {}) {
    const records = [];
    const pause = async () => {
        await new Promise(resolve => setTimeout(resolve, 0));
        signal?.throwIfAborted();
    };
    let completed = 0;
    for (const detail of levels) {
        signal?.throwIfAborted();
        const water = await createShoal({detail, marker: true, sea: 'coast'});
        if (water.timeS !== 0) throw Error('A fresh water instance is required.');
        const grid = [water.grid.width, water.grid.height];
        const setup = {impacts: 0, drag: 0, loads: 0};
        for (let i = 0; i < warm; i++) {
            if (i % 24 === 0) await pause();
            tick(water, i, setup);
        }
        const counts = {impacts: 0, drag: 0, loads: 0};
        const ms = [], trace = [];
        for (let group = 0; group < windows; group++) {
            if (group % 4 === 0) await pause();
            const start = performance.now();
            for (let j = 0; j < batch; j++) trace.push(tick(water, warm + group * batch + j, counts));
            const cost = (performance.now() - start) / batch;
            ms.push(cost);
            completed++;
            onProgress?.({detail, completed, total: windows * levels.length});
            signal?.throwIfAborted();
        }
        summarize(ms);
        records.push({detail, grid, counts, ms, signal: trace, timeS: water.timeS});
    }
    return records;
}
