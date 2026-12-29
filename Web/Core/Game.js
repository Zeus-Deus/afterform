const tiers = ['dormant', 'lite', 'balanced', 'hero'];
const surfaces = ['cotton', 'shell', 'hair', 'skin'];
function option(list, key) {
    const i = list.indexOf(key);
    if (i < 0) throw new RangeError(`Expected one of ${list.join(', ')}`);
    return i;
}
export const features = Object.freeze({cloth: 1, hair: 2, water: 4, tissue: 8, touch: 16, all: 31});
export async function createCore() {
    const api = await openSolver();
    let busy = false;
    function guard(run) {
        if (busy) throw Error('Planner is busy');
        busy = true;
        try { return run(); } finally { busy = false; }
    }
    function distribute(actors, run) {
        const count = Array.isArray(actors) ? actors.length : -1;
        if (!Number.isSafeInteger(count) || count < 0 || count > 4096) throw new RangeError('Expected up to 4096 requests');
        // Snapshot membership before descriptor getters run; a live iterator can grow past the cap.
        const requests = Array.from({length: count}, (_, i) => actors[i]);
        const list = requests.map(({distance, priority = 0, ceiling = 'hero', mask = 31}) => [
            scalar(distance, 'distance', 0), integer(priority, 'priority', -2147483648, 2147483647),
            option(tiers, ceiling), integer(mask, 'mask', 0, 31),
        ]);
        list.forEach((v, i) => api.request(i, ...v));
        const used = run(list.length);
        return {used, tiers: list.map((_, i) => tiers[api.assigned(i)])};
    }
    return Object.freeze({
        quality(distance, ceiling = 'hero', mask = 31) {
            const address = api.quality(scalar(distance, 'distance', 0), option(tiers, ceiling), integer(mask, 'mask', 0, 31));
            const [index, stride, iterations, strands, self, cost] = new Float32Array(api.memory.buffer, address, 6);
            return {tier: tiers[index], stride, iterations, strands, selfCollision: !!self, cost};
        },
        assign(actors, limit) {
            integer(limit, 'limit', 0, 10_000_000);
            return guard(() => distribute(actors, n => api.assign(n, limit)));
        },
        plan(actors, targetMs, lastCpuMs) {
            scalar(targetMs, 'targetMs', 0, 1e4);
            scalar(lastCpuMs, 'lastCpuMs', 0);
            return guard(() => distribute(actors, n => api.plan(n, targetMs, lastCpuMs)));
        },
        reset() { guard(api.reset); },
        film(dt, {material = 'cotton', inside = false, moisture = 0, surface = 0, airSpeed = 0, spray = 0} = {}) {
            if (typeof inside !== 'boolean') throw new TypeError('inside must be boolean');
            const address = api.film(scalar(dt, 'dt', 1e-7, .125), option(surfaces, material),
                scalar(moisture, 'moisture', 0, 1), scalar(surface, 'surface', 0, 1), +inside,
                scalar(airSpeed, 'airSpeed', 0), scalar(spray, 'spray', 0, 1));
            if (!address) throw new RangeError('Invalid film step');
            const f = new Float32Array(api.memory.buffer, address, 5);
            return {moisture: f[0], surface: f[1], massScale: f[2], adhesion: f[3], transmission: f[4]};
        },
    });
}
