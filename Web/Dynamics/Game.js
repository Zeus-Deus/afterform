const zero = [0, 0, 0];
const identity = [0, 0, 0, 1];
const regionNames = ['chest', 'hip', 'leg', 'arm', 'belly'];

function record(value, label) {
    if (!value || typeof value !== 'object' || Object.prototype.toString.call(value) !== '[object Object]')
        throw new TypeError(`${label} must be an object`);
    return value;
}
function choice(value, options, label) {
    const i = options.indexOf(value);
    if (i < 0) throw new RangeError(`Unknown ${label}`);
    return i;
}
function flag(value, label) {
    if (typeof value !== 'boolean') throw new TypeError(`${label} must be boolean`);
    return value;
}
function unit(value, label, size = 3) {
    const a = vector(value, label, size);
    const n = Math.hypot(...a);
    if (n < 1e-6) throw new RangeError(`${label} must be nonzero`);
    return a.map(x => x / n);
}
function tuple(view, i = 0) { return [view[i], view[i + 1], view[i + 2]]; }

// Prevent a getter on a caller-owned input from nesting a reset or another step.
function guarded(api) {
    let busy = false;
    for (const [k, fn] of Object.entries(api)) {
        api[k] = (...args) => {
            if (busy) throw Error('Reentrant solver call');
            busy = true;
            try { return fn(...args); } finally { busy = false; }
        };
    }
    return api;
}
const defaults = {neural: true, size: .5, firmness: .5, damping: .42, support: .22, heavy: 0, limbShare: .35};
function controls(value, base) {
    const {neural = base.neural, size = base.size, firmness = base.firmness, damping = base.damping,
        support = base.support, heavy = base.heavy, limbShare = base.limbShare} = value;
    return {neural: flag(neural, 'neural'), size: scalar(size, 'size', 0, 1), firmness: scalar(firmness, 'firmness', 0, 1),
        damping: scalar(damping, 'damping', 0, 1), support: scalar(support, 'support', 0, 1),
        heavy: scalar(heavy, 'heavy', 0, 1.5), limbShare: scalar(limbShare, 'limbShare', 0, 1)};
}
function binding(value) {
    const {region = 'chest', span = .04} = record(value, 'binding');
    return {region: choice(region, regionNames, 'region'), span: scalar(span, 'span', .0001, 10),
        ...controls(value, defaults)};
}
function sample(value, binding) {
    const {acceleration = zero, restToWorld = identity, position, limbPosition, limb} = record(value, 'sample');
    const {neural, size, firmness, damping, support, heavy, limbShare} = controls(value, binding);
    if (limbPosition !== undefined && position === undefined)
        throw new TypeError('limbPosition needs position');
    const tracked = limbPosition !== undefined ? 2 : position !== undefined ? 1 : 0;
    return [neural, size, firmness, damping, support, heavy, limbShare,
        ...vector(acceleration, 'acceleration'), ...unit(restToWorld, 'restToWorld', 4), tracked,
        ...(tracked ? vector(position, 'position') : zero),
        ...(tracked === 2 ? vector(limbPosition, 'limbPosition') : zero),
        ...(limb === undefined ? zero : unit(limb, 'limb'))];
}

export async function createDynamics(options = {}) {
    const {regions = [{}], weight = 1} = record(options, 'options');
    if (!Array.isArray(regions)) throw new TypeError('Expected regions array');
    const count = integer(regions.length, 'region count', 1, 128);
    scalar(weight, 'weight', 0, 1.5);
    const bindings = Array.from({length: count}, (_, i) => binding(regions[i]));
    const wasm = await openSolver();
    const index = i => integer(i, 'region index', 0, count - 1);
    function clear(i, loadsOnly) {
        if (i !== undefined) wasm.clearRegion(index(i), loadsOnly);
        else for (let j = 0; j < count; ++j) wasm.clearRegion(j, loadsOnly);
    }
    return guarded({
        step(dt, input = {}) {
            scalar(dt, 'dt', .000001, .125);
            const {regions: samples, weight: w = weight} = record(input, 'input');
            scalar(w, 'weight', 0, 1.5);
            if (samples !== undefined && (!Array.isArray(samples) || samples.length !== count))
                throw new RangeError('Expected one sample per region');
            const frame = bindings.map((b, i) => sample(samples === undefined ? {} : samples[i], b));
            return bindings.map((b, i) => {
                const ptr = wasm.advance(i, dt, b.region, b.span, w, ...frame[i]);
                const out = new Float64Array(wasm.memory.buffer, ptr, 11);
                return {displacement: tuple(out), morph: tuple(out, 3), crease: out[6], stretch: out[7],
                    anchorAcceleration: tuple(out, 8)};
            });
        },
        impulse(i, velocity) { wasm.regionLoad(index(i), 0, ...vector(velocity, 'velocity')); },
        hold(i, acceleration) { wasm.regionLoad(index(i), 1, ...vector(acceleration, 'acceleration')); },
        clearLoads(i) { clear(i, 1); },
        reset(i) { clear(i, 0); }
    });
}

// Equivalent to AddSeat for a rig whose joint rotations map bind axes to world axes.
export function seatBindings(options = {}) {
    const {size = .7, heavy = .6} = record(options, 'seat');
    const tissue = {size: scalar(size, 'size', 0, 1), firmness: .3, support: .08, damping: .25};
    scalar(heavy, 'heavy', 0, 1.5);
    return [-1, 1].flatMap(() => [
        {...tissue, region: 'hip', heavy}, {...tissue, region: 'leg', heavy: heavy * .3}
    ]);
}
function rotate([x, y, z, w], [a, b, c], inverse = false) {
    const i = 2 * (y * c - z * b), j = 2 * (z * a - x * c), k = 2 * (x * b - y * a);
    const s = inverse ? -w : w;
    return [a + s * i + y * k - z * j, b + s * j + z * i - x * k, c + s * k + x * j - y * i];
}
export function seatSamples(joints, halfWidth = .1) {
    const {pelvis, leftHip, rightHip} = record(joints, 'joints');
    const root = unit(pelvis.rotation, 'pelvis rotation', 4);
    const w = scalar(halfWidth, 'halfWidth', .001, 10);
    return [leftHip, rightHip].flatMap((hip, side) => {
        const thigh = unit(hip.rotation, 'thigh rotation', 4);
        const hipAt = vector(hip.position, 'hip position');
        const at = (rotation, offset) => rotate(rotation, offset).map((x, i) => x + hipAt[i]);
        const inward = (side === 0 ? 1 : -1) * w * .1;
        const patch = [-.8 * w, inward, -.2 * w];
        const limb = rotate(root, rotate(thigh, [0, 0, -1]), true);
        return [
            {position: at(root, patch), restToWorld: root.slice(), limbPosition: at(thigh, patch), limb},
            {position: at(thigh, [0, -inward, -1.8 * w]), restToWorld: thigh}
        ];
    });
}

const modes = ['orbit', 'tap', 'press', 'grab', 'slap', 'punch'];
const initialHit = {normal: [1, 0, 0], screenRight: [0, 1, 0], gesture: zero, force: 1, mobility: 1,
    firmness: .5, damping: .42, support: .22, grip: 0};
function surface(value, base) {
    const {normal = base.normal, screenRight = base.screenRight, gesture = base.gesture, force = base.force,
        mobility = base.mobility, firmness = base.firmness, damping = base.damping, support = base.support,
        grip = base.grip} = value;
    return {normal: unit(normal, 'normal'), screenRight: unit(screenRight, 'screenRight'),
        gesture: vector(gesture, 'gesture'), force: scalar(force, 'force', 0, 1),
        mobility: scalar(mobility, 'mobility', 0, 1), firmness: scalar(firmness, 'firmness', 0, 1),
        damping: scalar(damping, 'damping', 0, 1), support: scalar(support, 'support', 0, 1),
        grip: scalar(grip, 'grip')};
}

export async function createInteraction(options = {}) {
    const {contacts = 1} = record(options, 'options');
    integer(contacts, 'contact count', 1, 128);
    const wasm = await openSolver();
    const slots = new Array(contacts);
    function clear(index) {
        wasm.clearContact(index);
        slots[index] = undefined;
    }
    return guarded({
        step(dt, input = {}) {
            scalar(dt, 'dt', .000001, .125);
            const {index = 0, mode, held = mode !== undefined, restart = false, age} = record(input, 'input');
            integer(index, 'contact index', 0, contacts - 1);
            flag(held, 'held');
            flag(restart, 'restart');
            const last = slots[index];
            const tool = mode === undefined ? last?.tool ?? 0 : choice(mode === 'push' ? 'press' : mode, modes, 'mode');
            const fresh = restart || last?.tool !== tool;
            const elapsed = age === undefined ? (fresh ? 0 : last.age) + dt : scalar(age, 'age', 0);
            // With no new tool, continue a pulse at the last hit; a press or grab releases by default.
            const hit = surface(input, mode === undefined && !fresh ? last.hit : initialHit);
            const ptr = wasm.contact(index, dt, tool, elapsed, held, fresh, ...hit.normal, ...hit.screenRight,
                ...hit.gesture, hit.force, hit.mobility, hit.firmness, hit.damping, hit.support, hit.grip);
            slots[index] = {tool, age: elapsed, hit};
            const out = new Float64Array(wasm.memory.buffer, ptr, 10);
            return {displacement: tuple(out), velocity: tuple(out, 3), drive: tuple(out, 6),
                duration: out[9], age: elapsed};
        },
        fingers(input = {}) {
            const {centre = zero, outward = [0, 0, 1], across = [1, 0, 0], spread = .5} = record(input, 'hand');
            const ptr = wasm.fan(...vector(centre, 'centre').map(x => x * 100), ...unit(outward, 'outward'),
                ...unit(across, 'across'), scalar(spread, 'spread', 0, 1));
            const data = new Float32Array(wasm.memory.buffer, ptr, 40);
            const metres = i => tuple(data, i).map(x => x / 100);
            return Array.from({length: 5}, (_, i) => ({a: metres(i * 8), b: metres(i * 8 + 3),
                radius: data[i * 8 + 6] / 100, region: data[i * 8 + 7]}));
        },
        pressureKernel(distance, radius) {
            return wasm.kernel(scalar(distance, 'distance', 0) * 100, scalar(radius, 'radius', 1e-6, 999) * 100);
        },
        pressure(tips, position, normal, depth) {
            return tuple(pressureField(wasm, tips, vector(position, 'position'), normal, depth));
        },
        pressureField(tips, positions, normals, depth) {
            if (!(positions instanceof Float32Array)) throw new TypeError('Expected packed Float32Array positions');
            return pressureField(wasm, tips, positions, normals, depth);
        },
        reset(index) {
            if (index !== undefined) clear(integer(index, 'contact index', 0, contacts - 1));
            else for (let i = 0; i < contacts; ++i) clear(i);
        }
    });
}

function pressureField(wasm, tips, positions, normals, depth) {
    if (!Array.isArray(tips)) throw new TypeError('Expected fingertip array');
    const count = integer(tips.length, 'tip count', 0, 32);
    const shape = new Float32Array(count * 8);
    for (let i = 0; i < count; ++i) {
        const {a, b = a, radius, region = -1} = record(tips[i], 'tip');
        shape.set([...vector(a, 'a'), ...vector(b, 'b'), scalar(radius, 'radius', 1e-6, 999)].map(x => 100 * x), i * 8);
        shape[i * 8 + 7] = integer(region, 'region', -1, 16777215);
    }
    scalar(depth, 'depth', -10, 10);
    const n = integer(positions.length / 3, 'vertex count', 0, 262144);
    const uniform = normals?.length === 3 ? unit(normals, 'normal') : null;
    if (!uniform && (!(normals instanceof Float32Array) || normals.length !== n * 3))
        throw new TypeError('Expected one normal or matching packed Float32Array normals');
    // Snapshot once. Even a bad vertex in the final batch must leave the instance untouched.
    const input = new Float32Array(6 * n);
    for (let i = 0; i < n; ++i) {
        let length2 = 0;
        for (let j = 0; j < 3; ++j) {
            input[6 * i + j] = 100 * scalar(positions[3 * i + j], 'position');
            const v = uniform ? uniform[j] : scalar(normals[3 * i + j], 'normal');
            input[6 * i + j + 3] = v;
            length2 += v * v;
        }
        if (length2 <= 1e-10) throw new RangeError('Degenerate normal');
    }
    new Float32Array(wasm.memory.buffer, wasm.fingerBuffer(), shape.length).set(shape);
    const out = new Float32Array(n * 3);
    for (let start = 0; start < n; start += 4096) {
        const m = Math.min(4096, n - start);
        new Float32Array(wasm.memory.buffer, wasm.vertexBuffer(), m * 6).set(input.subarray(start * 6, (start + m) * 6));
        const ptr = wasm.pressureBatch(count, m, depth * 100);
        if (!ptr) throw Error('Invalid pressure frame');
        out.set(new Float32Array(wasm.memory.buffer, ptr, m * 3), start * 3);
    }
    return out;
}
