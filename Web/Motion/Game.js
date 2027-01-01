const sides = ['left', 'right'];
const torso = ['pelvis', 'spine', 'chest', 'head'];
const limbs = ['Hip', 'Knee', 'Ankle', 'Shoulder', 'Elbow', 'Hand'];
const zero = [0, 0, 0];
const add = (a, b) => [a[0] + b[0], a[1] + b[1], a[2] + b[2]];
const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
const times = (a, k) => a.map(x => x * k);
const wrap = a => Math.atan2(Math.sin(a), Math.cos(a));
function record(value, label) {
    if (!value || typeof value !== 'object' || Object.prototype.toString.call(value) !== '[object Object]')
        throw new TypeError(`${label} must be an object`);
    return value;
}
function unit(value, label, size = 3) {
    const v = vector(value, label, size), length = Math.hypot(...v);
    if (length < 1e-6) throw new RangeError(`${label} cannot be zero`);
    return times(v, 1 / length);
}
function send(api, values) {
    new Float32Array(api.memory.buffer, api.inbox(), 128).set(values);
}
function result(api, origin = zero) {
    const data = new Float32Array(api.memory.buffer, api.outbox(), 256);
    let i = 0;
    const get = () => data[i++];
    const vec = () => [get(), get(), get()];
    const position = () => add(vec(), origin);
    const rotation = () => [get(), get(), get(), get()];
    const joint = () => ({position: position(), rotation: rotation()});
    return {get, vec, position, rotation, joint};
}
function guard() {
    let busy = false;
    return fn => (...args) => {
        if (busy) throw new TypeError('Reentrant solver call');
        busy = true;
        try { return fn(...args); } finally { busy = false; }
    };
}

// A neutral bind in metres, with a pivot at the ball of each foot.
export function defaultMotionRig(scale = 1) {
    scalar(scale, 'scale', .2, 5);
    const rig = {pelvis: [0, 0, .9], spine: [0, 0, 1], chest: [0, 0, 1.18], head: [.02, 0, 1.5]};
    for (const side of sides) {
        const y = side === 'left' ? -1 : 1;
        rig[side + 'Hip'] = [0, .09 * y, .87];
        rig[side + 'Knee'] = [.02, .09 * y, .48];
        rig[side + 'Ankle'] = [0, .09 * y, .09];
        rig[side + 'Shoulder'] = [0, .18 * y, 1.4];
        rig[side + 'Elbow'] = [0, .2 * y, 1.12];
        rig[side + 'Hand'] = [.08, .21 * y, .87];
        rig[side + 'Ball'] = [.09, .1 * y, .015];
        rig[side + 'Heel'] = [-.06, .09 * y, 0];
        rig[side + 'Toe'] = [.17, .11 * y, 0];
    }
    for (const name in rig) rig[name] = times(rig[name], scale);
    rig.leftPalm = [0, 1, 0];
    rig.rightPalm = [0, -1, 0];
    return rig;
}
function bodyConfig({rig = defaultMotionRig(), style = {}}) {
    record(rig, 'rig');
    record(style, 'style');
    const bind = {}, values = [];
    const toes = rig.leftBall !== undefined;
    if (toes !== (rig.rightBall !== undefined)) throw new TypeError('Supply both balls or neither');
    function point(name) {
        bind[name] = vector(rig[name], name, 3, 10);
        values.push(...bind[name]);
    }
    for (const name of torso) point(name);
    for (const side of sides) {
        for (const part of limbs) point(side + part);
        if (toes) point(side + 'Ball'); else values.push(...zero);
        point(side + 'Heel');
        point(side + 'Toe');
        const key = side + 'Palm';
        const palm = rig[key];
        if (palm !== undefined) bind[key] = unit(palm, key);
        values.push(...(bind[key] || zero));
        for (const [a, b] of [['Hip', 'Knee'], ['Knee', 'Ankle'], ['Shoulder', 'Elbow'], ['Elbow', 'Hand']]) {
            if (Math.hypot(...sub(bind[side + a], bind[side + b])) < .02)
                throw new RangeError(`${side}${a} to ${side}${b} too short`);
        }
        if (bind[side + 'Toe'][0] <= bind[side + 'Heel'][0])
            throw new RangeError(`${side} foot must face forward`);
    }
    if (bind.rightHip[1] - bind.leftHip[1] < .01) throw new RangeError('Check left and right hips');
    function setting(key, d, min, max) {
        const x = style[key];
        values.push(x === undefined ? d : scalar(x, key, min, max));
    }
    setting('swagger', 1, 0, 3);
    setting('armSwing', 1, 0, 3);
    setting('bounce', 1, 0, 3);
    setting('stepLength', 1, .3, 2);
    setting('energy', 1, 0, 3);
    setting('width', .72, .2, 2);
    setting('toeOut', .1, -.8, .8);
    setting('lift', 1, 0, 3);
    setting('patience', 1.22, .75, 4);
    if (rig.girth !== undefined) bind.girth = scalar(rig.girth, 'girth', 0, 1);
    values.push(bind.girth || 0);
    return {bind, values, toes};
}
function bodyPose(api, origin, toes) {
    const out = result(api, origin), joints = {}, feet = {};
    for (const name of torso) joints[name] = out.joint();
    for (const side of sides) {
        for (const part of limbs) joints[side + part] = out.joint();
        if (toes) joints[side + 'Ball'] = out.joint();
    }
    for (const side of sides) {
        const grounded = !!out.get(), heel = out.position(), toe = out.position();
        const contact = out.get() ? toe.slice() : grounded ? heel.slice() : null;
        feet[side] = {grounded, ankle: joints[side + 'Ankle'].position.slice(),
            heel, toe, contact, plant: out.position(), tilt: out.get()};
    }
    return {joints, feet, body: out.position(), velocity: out.vec(), yaw: out.get(), spin: out.get(),
        phase: out.get(), amount: out.get(), legError: out.get(),
        handError: {left: out.get(), right: out.get()}, weight: out.get(), dancePhase: out.get()};
}

// Exact network row order (Natural is the untrained gait, not Neutral).
export const motionWalks = Object.freeze([
    'Natural', 'Neutral', 'Drunk', 'Old', 'Depressed', 'Proud', 'Angry', 'Zombie', 'Rushed',
    'Heavyset', 'Strutting', 'HandsInPockets', 'LimpLeft', 'March', 'Tiptoe', 'Robot', 'Crouched',
    'ArmsFolded', 'LeanBack', 'WiggleHips', 'SwingShoulders', 'OnPhoneLeft', 'Stiff', 'Monk', 'Heroic', 'Casual'
]);
export const motionDances = Object.freeze(['House', 'Salsa']);
function row(name, dance) {
    const index = (dance ? motionDances : motionWalks).indexOf(name);
    if (index < 0) throw new RangeError(`Unknown ${dance ? 'dance' : 'walk'}`);
    return dance ? index : index - 1;
}
function movement({walk, dance}, frame) {
    if (dance !== undefined && walk !== undefined) throw new TypeError('Choose a walk or a dance');
    const dancing = dance !== undefined;
    const play = dancing ? dance : walk;
    if (!dancing && (play === undefined || play === 'Natural')) {
        frame.push(0, 0);
        return [0, 0, 0];
    }
    const spec = typeof play === 'string' ? {name: play} : record(play, 'movement');
    const {name, to = name, blend = 0, strength = 1} = spec;
    const a = row(name, dancing), b = row(to, dancing);
    if (a < 0 || b < 0) throw new RangeError('Blend trained walks only; use strength to mix with Natural');
    frame.push(scalar(blend, 'blend', 0, 1), scalar(strength, 'strength', 0, 1));
    if (dancing) {
        const {tempoBpm = 0, beats = 2, freedom = 1, energy = 1, mirror = false} = spec;
        if (typeof mirror !== 'boolean') throw new TypeError('mirror must be boolean');
        frame.push(tempoBpm === 0 ? 0 : scalar(tempoBpm, 'tempoBpm', 1, 300), scalar(beats, 'beats', .25, 32),
            scalar(freedom, 'freedom', 0, 2), scalar(energy, 'energy', 0, 2), +mirror);
    } else {
        const {restless = 1} = spec;
        frame.push(scalar(restless, 'restless', 0, 2));
    }
    return [dancing ? 2 : 1, a, b];
}

export async function createMotion(options = {}) {
    const {bind, values, toes} = bodyConfig(record(options, 'Motion options'));
    const {position = zero, yaw = 0} = options;
    const initial = vector(position, 'position'), heading = wrap(scalar(yaw, 'yaw'));
    const {terrain, seed = 1} = options;
    integer(seed, 'seed', 0, 0xffffffff);
    if (terrain !== undefined && typeof terrain !== 'function') throw new TypeError('terrain must be a function');
    let sampleOrigin, failure;
    const api = await openSolver({terrain(x, y) {
        try {
            const z = terrain(x + sampleOrigin[0], y + sampleOrigin[1]);
            return scalar(z, 'terrain height') - sampleOrigin[2];
        } catch (error) {
            failure = {error};
            return NaN;
        }
    }});
    send(api, values);
    const legLength = api.bindBody(+toes, seed);
    if (legLength < 0) throw new Error('Invalid embedded motion network');
    if (!(legLength > 0)) throw new RangeError('Cannot bind rig: check legs, arms and sole lengths');
    const safe = guard();
    let origin = initial, last = initial, facing = heading, fresh = true;
    function reset(at = initial, angle = heading) {
        const next = vector(at, 'position');
        facing = wrap(scalar(angle, 'yaw'));
        last = origin = next;
        fresh = true;
    }
    function step(dt, input = {}) {
        scalar(dt, 'dt', .000001, .125);
        const {shift = zero, position, yaw = facing} = record(input, 'Motion input');
        const carry = vector(shift, 'shift');
        const from = add(last, carry), base = add(origin, carry);
        const to = vector(position === undefined ? from : position, 'position');
        const angle = wrap(scalar(yaw, 'yaw'));
        // Rebase before conversion to float. A long jump starts a new stance,
        // not an interpolation through intervening obstacles.
        const jump = Math.hypot(...sub(to, from)) > 1.5 * legLength;
        const start = jump ? to : from;
        const next = jump || Math.hypot(...sub(to, base)) > 30 ? start : base;
        const {nod = zero, reach = {}} = input;
        record(reach, 'reach');
        const frame = [...sub(start, next), ...sub(to, next), ...sub(base, next), ...vector(nod, 'nod', 3, Math.PI)];
        for (const side of sides) {
            const arm = reach[side];
            if (arm === undefined) frame.push(0, 0, 0, 0, 0, 0, 1, 0);
            else {
                const {position, rotation = [0, 0, 0, 1], weight = 1} = record(arm, side + ' reach');
                frame.push(...sub(vector(position, side + ' wrist'), next),
                    ...unit(rotation, 'wrist rotation', 4), scalar(weight, 'reach weight', 0, 1));
            }
        }
        const mode = movement(input, frame);
        sampleOrigin = next;
        failure = undefined;
        send(api, frame);
        const steps = Math.ceil(dt * 60);
        if (!api.stepBody(dt, steps, jump ? angle : facing, jump ? 0 : wrap(angle - facing), +(jump || fresh), +!!terrain, ...mode)) {
            if (failure) throw failure.error;
            throw new RangeError('Motion solve failed');
        }
        fresh = false;
        origin = next;
        last = to;
        facing = angle;
        return bodyPose(api, origin, toes);
    }
    function naturalSpeed(name = 'Natural') { return api.naturalSpeed(row(name, false)); }
    return {rig: bind, legLength, naturalSpeed: safe(naturalSpeed), reset: safe(reset), step: safe(step)};
}

const fingers = ['thumb', 'index', 'middle', 'ring', 'little'];
function handedness(side) {
    if (!sides.includes(side)) throw new TypeError('Expected left or right hand');
    return side === 'left' ? -1 : 1;
}
// Hanging hand, wrist at the origin. Each chain includes the fingertip.
export function defaultHandRig(side = 'right', scale = 1) {
    const sign = handedness(side);
    scalar(scale, 'scale', .2, 5);
    const rig = {wrist: [0, 0, 0], thickness: .0075 * scale};
    const start = [[.032,-.025], [.034,-.09], [.012,-.094], [-.01,-.09], [-.03,-.082]];
    const lengths = [[.034,.032,.028], [.04,.026,.023], [.044,.029,.024], [.04,.027,.024], [.031,.02,.02]];
    for (let f = 0; f < 5; ++f) {
        let p = times([start[f][0], 0, start[f][1]], scale);
        const chain = [p];
        let a = f ? .1 : .2;
        for (let k = 0; k < 3; ++k) {
            a += k ? .17 : .08;
            const y = -sign * Math.sin(a);
            const d = f ? [0, y, -Math.cos(a)] : unit([.62, y * .8, -.7], 'thumb');
            p = add(p, times(d, lengths[f][k] * scale));
            chain.push(p);
        }
        rig[fingers[f]] = chain;
    }
    return rig;
}
function readProp(out) {
    return {position: out.position(), side: out.vec(), up: out.vec(), face: out.vec(),
        half: out.vec(), radius: out.get()};
}
function handPose(out) {
    const joints = {}, tips = {};
    for (const f of fingers) for (let k = 1; k <= 3; ++k) joints[f + k] = out.joint();
    for (const f of fingers) tips[f] = out.position();
    const curl = new Float32Array(15);
    for (let i = 0; i < curl.length; ++i) curl[i] = out.get();
    const shape = {curl, swing: out.get(), tuck: out.get(), gather: out.get()};
    let prop = null, clearance = null;
    if (out.get()) {
        prop = readProp(out);
        clearance = {};
        for (const f of fingers) clearance[f] = out.get();
    }
    return {joints, tips, shape, prop, clearance};
}
export async function createHand(options = {}) {
    const {side = 'right', rig = defaultHandRig(side)} = record(options, 'Hand options');
    const sign = handedness(side);
    const {wrist, thickness = .0075} = record(rig, 'hand rig');
    const bind = {wrist: vector(wrist, 'bind wrist', 3, 10), thickness: scalar(thickness, 'thickness', .001, .1)};
    const values = [...bind.wrist];
    for (const f of fingers) {
        const chain = rig[f];
        if (!Array.isArray(chain) || chain.length !== 4) throw new TypeError(`${f} needs 3 joints and a tip`);
        bind[f] = [];
        for (let i = 0; i < 4; ++i) {
            const point = vector(chain[i], f + (i + 1), 3, 10);
            bind[f].push(point);
            values.push(...point);
        }
    }
    values.push(thickness);
    const api = await openSolver({terrain: () => 0});
    const safe = guard();
    let grip;
    function reset() {
        send(api, values);
        if (!api.bindHand(sign)) throw new RangeError('Degenerate finger segment or palm');
        grip = 0;
    }
    reset();
    const out = result(api);
    const palm = out.vec(), across = out.vec(), reach = out.vec();
    function hold(spec = {}) {
        const {position, half = [.07, 0, 0], radius = .016, side = across, up = reach, seat = true} = record(spec, 'prop');
        if (typeof seat !== 'boolean') throw new TypeError('seat must be boolean');
        const size = vector(half, 'half', 3, 5);
        scalar(radius, 'radius', 0, 1);
        if (size.some(x => x < 0) || (Math.fround(radius) === 0 && size.some(x => Math.fround(x) === 0)))
            throw new RangeError('Prop must have nonnegative half extents and positive volume');
        const a = unit(side, 'prop side'), b = unit(up, 'prop up');
        const dot = a[0]*b[0] + a[1]*b[1] + a[2]*b[2];
        const vertical = unit(sub(b, times(a, dot)), 'prop up perpendicular to side');
        const at = position === undefined ? zero : vector(position, 'prop position', 3, 20);
        send(api, [...at, ...size, radius, ...a, ...vertical]);
        api.holdProp(+(position === undefined), +seat);
        grip = 1;
        return readProp(result(api));
    }
    function setGoal(goal) {
        if (goal === 'relaxed' || goal === 'open') {
            api.handGoal(+(goal === 'open'));
            grip = goal === 'open' ? 1 : 0;
            return;
        }
        const {curl, swing = 0, gather = 0, tuck = 0} = record(goal, 'shape');
        send(api, [...vector(curl, 'curl', 15, Math.PI), scalar(swing, 'swing', -Math.PI, Math.PI),
            scalar(tuck, 'tuck', 0, 1), scalar(gather, 'gather', 0, 1)]);
        api.handGoal(2);
        grip = 1;
    }
    function facing(fingers, knuckles) {
        send(api, [...unit(fingers, 'fingers'), ...unit(knuckles, 'knuckles')]);
        api.handAim(0);
        return result(api).rotation();
    }
    function along(bar, forearm, held = across) {
        send(api, [...unit(bar, 'bar'), ...unit(forearm, 'forearm'), ...unit(held, 'held')]);
        api.handAim(1);
        return result(api).rotation();
    }
    function wristFor(world, inHand, rotation) {
        const to = vector(world, 'target');
        send(api, [...vector(inHand, 'inHand', 3, 20), ...unit(rotation, 'rotation', 4)]);
        api.wristOffset();
        return result(api, to).position();
    }
    function step(dt, input = {}) {
        scalar(dt, 'dt', .000001, .125);
        const {wrist = {position: zero}, swing = 0, life = 1, grip: tight = grip} = record(input, 'Hand input');
        const {position, rotation = [0, 0, 0, 1]} = record(wrist, 'wrist');
        const at = vector(position, 'wrist position');
        scalar(swing, 'swing', -100, 100);
        scalar(life, 'life', 0, 3);
        scalar(tight, 'grip', 0, 1);
        send(api, unit(rotation, 'wrist rotation', 4));
        api.stepHand(dt, Math.ceil(dt * 60), swing, life, tight);
        return handPose(result(api, at));
    }
    return {rig: bind, palm, across: across.slice(), reach: reach.slice(), reset: safe(reset),
        hold: safe(hold), release: safe(() => setGoal('relaxed')), setGoal: safe(setGoal),
        facing: safe(facing), along: safe(along), wristFor: safe(wristFor), step: safe(step)};
}
