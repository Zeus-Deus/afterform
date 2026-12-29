const guideTiers = ['dormant', 'lite', 'balanced', 'hero'];
function poseData(input, length) {
    if (input?.length !== length || !(Array.isArray(input) || input instanceof Float32Array || input instanceof Float64Array)) {
        throw new RangeError('Expected packed xyz guide coordinates in metres');
    }
    const values = new Float32Array(length);
    for (let i = 0; i < length; ++i) values[i] = scalar(input[i], 'guide', -10000, 10000);
    return values;
}
export async function createHair({rest, pointsPerGuide}) {
    const span = integer(pointsPerGuide, 'pointsPerGuide', 3, 128);
    const n = integer(rest?.length / 3, 'point count', span, 65536);
    const count = integer(n / span, 'guide count', 1, n);
    const initial = poseData(rest, n * 3);
    const api = await openSolver();
    const start = api.allocate(n);
    if (!start) throw new RangeError('Cannot allocate guides');
    const upload = data => new Float32Array(api.memory.buffer, start, n * 3).set(data);
    upload(initial);
    if (!api.bindGuides(span)) throw new RangeError('Guide contains a zero-length segment');
    return Object.freeze({
        count, pointsPerGuide: span,
        sample(index, fraction) {
            const ptr = api.curve(integer(index, 'index', 0, count - 1), scalar(fraction, 'fraction', 0, 1));
            return Array.from(new Float32Array(api.memory.buffer, ptr, 3));
        },
        reset(rest) {
            if (rest !== undefined) upload(poseData(rest, n * 3));
            api.pose(1);
        },
        step(dt, {rest, quality = 'hero', wet = 0, immersed = 0, stiffness = 59, viscosity = 4.8,
            group = 0, radius = .0025, wind = [0,0,0], gravity = [0,0,-9.80665], inertia = [0,0,0], contacts = []} = {},
            out = new Float32Array(n * 3)) {
            scalar(dt, 'dt', 1e-7, .125);
            const tier = guideTiers.indexOf(quality);
            if (tier < 0) throw new RangeError('Unknown guide quality');
            const data = [ ...vector(wind, 'wind'), ...vector(gravity, 'gravity'), ...vector(inertia, 'inertia'),
                scalar(wet, 'wet', 0, 1), scalar(immersed, 'immersed', 0, 1), scalar(stiffness, 'stiffness', 0, 340),
                scalar(viscosity, 'viscosity', 0, 1000), scalar(radius, 'radius', .00001, 1),
                integer(group, 'group', 0, 65536), 0 ];
            if (!Array.isArray(contacts)) throw new TypeError('Expected an array of contacts');
            const shapes = integer(contacts.length, 'contacts', 0, 32);
            for (let i = 0; i < shapes; ++i) {
                const {a, b = a, radius} = contacts[i];
                data.push(...vector(a,'a'), ...vector(b,'b'), scalar(radius,'radius',.00001,999));
            }
            const next = rest === undefined ? null : poseData(rest, n * 3);
            if (!(out instanceof Float32Array) || out.length !== n * 3) throw new RangeError('Wrong output buffer');
            new Float32Array(api.memory.buffer, api.options(), data.length).set(data);
            if (next) { upload(next); api.pose(0); }
            const steps = api.runGuides(dt, tier, shapes);
            if (steps < 0) throw new RangeError('Invalid guide step');
            const ptr = api.positions();
            out.set(new Float32Array(api.memory.buffer, ptr, n * 3));
            return {positions: out, steps, contacts: api.contacts(), collisions: api.collisions()};
        },
    });
}
