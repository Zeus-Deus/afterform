function check(ok, why) {
    if (!ok) throw Error(`Dynamics: ${why}`);
}
function near(a, b, why, tolerance = 1e-8) {
    check(Math.abs(a - b) <= tolerance, `${why}: ${a} vs ${b}`);
}
function invalid(f, why) {
    try { f(); } catch { return; }
    throw Error(`Dynamics accepted invalid ${why}`);
}
const dt = 1 / 120;
const norm = v => Math.hypot(...v);

export async function test(sdk) {
    check(typeof sdk.createDynamics === 'function', 'missing dynamics binding');
    for (const bad of [{regions: []}, {regions: Array(129).fill({})}, {regions: new Array(1)},
        {regions: [{region: 'knee'}]}, {regions: [{neural: 1}]}, {regions: [{span: 0}]}, {weight: Infinity}]) {
        let error = false;
        try { await sdk.createDynamics(bad); } catch { error = true; }
        check(error, 'invalid binding accepted');
    }
    const pair = await sdk.createDynamics({regions: [{}, {neural: false}]});
    const still = await sdk.createDynamics();
    const kick = {acceleration: [0, 0, -10.5]};
    let neural = 0, spring = 0;
    for (let k = 0; k < 12; ++k) {
        const [n, s] = pair.step(dt, {regions: [kick, kick]});
        neural = Math.max(neural, -n.displacement[2]);
        spring = Math.max(spring, -s.displacement[2]);
        near(s.morph[2], s.displacement[2] / .04, 'signed morph span');
    }
    check(neural > .001 && spring > .001 && Math.abs(neural - spring) > .0001, 'neural and spring kick');
    near(norm(still.step(dt)[0].displacement), 0, 'independent instance');
    let rebound = 0;
    for (let k = 0; k < 360; ++k) rebound = Math.max(rebound, pair.step(dt)[1].displacement[2]);
    check(rebound > .00001, 'spring rebound');
    for (const x of pair.step(dt)) near(norm(x.displacement), 0, 'settled');
    pair.reset();
    invalid(() => pair.step(0), 'zero dt');
    invalid(() => pair.step(dt, new Map()), 'malformed frame');
    invalid(() => pair.step(dt, {get regions() { pair.impulse(1, [1, 0, 0]); }}), 'reentrant load');
    invalid(() => pair.step(dt, {regions: [{limbPosition: [0, 0, 0]}, {}]}), 'unanchored limb');
    invalid(() => pair.step(.126), 'large dt');
    invalid(() => pair.step(dt, {regions: [kick]}), 'sample count');
    invalid(() => pair.step(dt, {regions: [kick, {size: NaN}]}), 'NaN control');
    near(norm(pair.step(dt)[0].displacement), 0, 'failed sample advanced first region');
    check(typeof pair.impulse === 'function', 'missing impulses');
    const actor = await sdk.createDynamics({regions: [{region: 'hip'}, {region: 'hip', heavy: 1},
        {region: 'leg', span: .001}, {region: 'arm'}, {region: 'belly'}]});
    actor.impulse(0, [0, 0, -.3]);
    actor.impulse(1, [0, 0, -.3]);
    actor.hold(2, [0, 0, -22]);
    const frame = {regions: [{}, {}, {}, {}, {}]};
    for (let k = 0; k < 8; ++k) actor.step(dt, frame);
    const loaded = actor.step(dt, frame);
    const swing = loaded[1].displacement[2];
    check(swing < loaded[0].displacement[2] && loaded[0].displacement[2] < 0, 'heavy swing');
    near(loaded[2].morph[2], -1, 'held load, capped by span');
    near(loaded[2].displacement[2], -.001, 'span metres');
    near(norm(loaded[4].displacement), 0, 'independent regions');
    actor.clearLoads();
    for (let k = 0; k < 240; ++k) actor.step(dt);
    near(norm(actor.step(dt)[2].morph), 0, 'pressure release');
    near(loaded[2].morph[2], -1, 'retained output');
    invalid(() => actor.hold(5, [0, 0, 0]), 'region index');
    invalid(() => actor.impulse(0, [0, -Infinity, 0]), 'impulse');
    invalid(() => still.step(dt, {regions: [{restToWorld: [0, 0, 0, 0]}]}), 'zero quaternion');
    const origin = {position: [0, 0, 0]};
    still.reset();
    still.step(.01, {regions: [origin]});
    still.step(.01, {regions: [origin]});
    const moved = still.step(.02, {regions: [{position: [0, .003, 0]}]})[0];
    const tracking = moved.displacement[1];
    check(tracking < -.0001, 'body motion');
    near(moved.anchorAcceleration[1], 10 * (1 - Math.exp(-1.08)), 'midpoint acceleration');
    const cut = still.step(dt, {regions: [{position: [2, 0, 0]}]})[0];
    near(norm(cut.displacement), 0, 'teleport resets tracking');
    still.reset();
    const rotated = {restToWorld: [0, 0, Math.SQRT1_2, Math.SQRT1_2]};
    still.hold(0, [0, 4, 0]);
    const turned = still.step(dt, {regions: [rotated]})[0];
    check(turned.displacement[0] > 0, 'world pressure unrotated into local forward');
    near(turned.displacement[1], 0, 'no lateral pressure');
    still.reset();
    const tilt = still.step(dt, {regions: [{restToWorld: [0, Math.SQRT1_2, 0, Math.SQRT1_2]}]})[0];
    check(tilt.displacement[0] > 0 && tilt.displacement[2] > 0, 'gravity relative to rest');
    const seat = await sdk.createDynamics({regions: [1, 0].map(limbShare => ({region: 'hip', limbShare}))});
    for (let k = 0; k < 3; ++k) {
        const sample = {...origin, limb: [0, 0, -1], limbPosition: [0, 0, k === 2 ? .002 : 0]};
        const [carried, fixed] = seat.step(dt, {regions: [sample, sample]});
        if (k === 2) check(carried.displacement[2] < 0 && !norm(fixed.displacement), 'limb share');
    }
    const sitting = {limb: [1, 0, 0]};
    let stretch = 0, crease = 0;
    for (let k = 0; k < 120; ++k) {
        const [a, b] = seat.step(dt, {regions: [sitting, {limb: [-.5, 0, -.866]}]});
        stretch = Math.max(a.stretch, stretch);
        crease = b.crease;
        if (k === 119) near(a.crease, -.3, 'seat opens', 1e-6);
    }
    check(stretch > .93 && stretch < 1.2, 'sitting stretch');
    near(crease, 1, 'thigh back', 1e-6);
    check(typeof sdk.seatBindings === 'function', 'missing seat setup');
    const seated = await sdk.createDynamics({regions: sdk.seatBindings()});
    const upright = [0, 0, 0, 1];
    const pose = {pelvis: {rotation: upright}, leftHip: {position: [0, -.1, .9], rotation: upright},
        rightHip: {position: [0, .1, .9], rotation: upright}};
    const standing = sdk.seatSamples(pose);
    near(standing[0].position[0], -.08, 'seat anchor');
    near(standing[1].position[1], -.11, 'left leg anchor');
    near(standing[3].position[2], .72, 'right thigh anchor');
    for (let k = 0; k < 3; ++k) seated.step(dt, {regions: standing});
    pose.leftHip.rotation = [0, -Math.SQRT1_2, 0, Math.SQRT1_2];
    const lift = seated.step(dt, {regions: sdk.seatSamples(pose)});
    check(lift[0].stretch > 0 && norm(lift[0].morph) > 0 && norm(lift[1].morph) > 0, 'left leg drives seat');
    near(norm(lift[2].morph), 0, 'other hip stays at rest');
    near(lift[2].stretch, 0, 'other fold stays at rest');
    const all = ['chest', 'hip', 'leg', 'arm', 'belly'];
    const body = await sdk.createDynamics({regions: all.map(region => ({region}))});
    const offsets = body.step(dt, {regions: all.map(() => ({acceleration: [4, -12, 3]}))});
    check(new Set(offsets.map(o => o.morph[0])).size === 5, 'all region classes');
    const muted = body.step(dt, {weight: 0, regions: all.map(() => sitting)});
    check(muted.every(o => !norm(o.displacement) && o.crease === 0 && o.stretch === 0), 'blend weight');
    body.reset(2);
    const switched = body.step(dt, {regions: [{neural: false}, {}, {}, {}, {}]});
    near(norm(switched[0].displacement), 0, 'model switch resets tissue');
    near(norm(switched[2].morph), 0, 'single binding reset');
    check(norm(switched[1].morph) > 0, 'per-region reset affected neighbour');
    check(typeof sdk.createInteraction === 'function', 'missing interaction');
    const hand = await sdk.createInteraction({contacts: 2});
    const other = await sdk.createInteraction();
    const hit = {normal: [1, 0, 0], screenRight: [0, -1, 0], gesture: [0, -.04, .04],
        force: .85, mobility: 1, firmness: .51, damping: .38, support: .28};
    const peaks = {};
    for (const mode of ['tap', 'press', 'grab', 'slap', 'punch']) {
        hand.reset();
        let peak = 0, reverse = false, shear = 0;
        for (let k = 1; k <= 360; ++k) {
            const out = hand.step(dt, {...hit, mode, held: k < 76});
            const d = out.displacement;
            check(norm(out.drive) <= 36.00001 && norm(d) < .06251, 'bounded contact');
            peak = Math.max(peak, norm(d));
            shear = Math.max(shear, Math.abs(d[1]));
            if (k > 76 || out.duration > 0) reverse ||= (mode === 'grab' ? -d[0] : d[0]) > .00001;
            if (k === 360) near(norm(d), 0, `${mode} settled`);
        }
        check(peak > .001 && reverse, `${mode} peak/rebound`);
        if (mode === 'slap') check(shear > .01, 'swipe shear');
        peaks[mode] = peak;
    }
    check(peaks.punch > peaks.tap * 1.5, 'contact modes');
    hand.reset();
    const push = hand.step(dt, {mode: 'push', normal: [0, 0, 1]});
    check(push.drive[2] < -1 && push.velocity[2] < 0, 'push direction');
    near(norm(hand.step(dt, {index: 1}).drive), 0, 'unrelated slot');
    near(norm(other.step(dt).displacement), 0, 'independent surface');
    near(norm(hand.step(dt).drive), 0, 'press releases');
    hand.reset();
    for (let k = 0; k < 6; ++k) {
        const a = hand.step(dt, k ? {} : {mode: 'tap', ...hit});
        const b = other.step(dt, {...hit, mode: 'tap', age: (k + 1) * dt});
        near(a.displacement[0], b.displacement[0], 'one-shot pulse');
        check(a.drive[0] < -1, 'tap pulse');
    }
    for (const grip of [.046, -.0575]) {
        const r = hand.step(dt, {mode: 'grab', grip, normal: [.6, -.8, 0]});
        check(r.drive[0] * grip > 0 && r.drive[1] * grip < 0, 'signed grip depth');
    }
    invalid(() => hand.step(dt, {mode: 'unknown'}), 'mode');
    invalid(() => hand.step(dt, {index: 2}), 'contact index');
    invalid(() => hand.step(dt, {normal: [0, 0, 0]}), 'normal');
    invalid(() => hand.step(dt, {gesture: [1, NaN, 0]}), 'gesture');
    invalid(() => hand.step(dt, {held: 1}), 'held flag');
    invalid(() => hand.step(dt, {get normal() { hand.reset(); }}), 'reentrant reset');
    const age = hand.step(dt).age;
    invalid(() => hand.step(dt, {restart: true, mode: 'grab', force: 1.5}), 'force');
    near(hand.step(dt).age, age + dt, 'failed input changed contact age');
    near(hand.step(dt, {mode: 'grab', restart: true}).age, dt, 'restart');
    hand.reset();
    near(norm(hand.step(dt, {mode: 'press', force: 0}).displacement), 0, 'zero contact force');
    check(typeof hand.fingers === 'function', 'missing fingers');
    const up = [0, 0, 1];
    const tips = hand.fingers({centre: [.02, .03, .07], outward: up, across: [1, 0, 0], spread: .68});
    check(tips.length === 5 && tips[4].region === 4, 'five native fingertips');
    near(tips[0].radius, .0135, 'thumb radius');
    near(tips[0].b[2] - tips[0].a[2], .009, 'tip length');
    const compression = hand.pressure(tips, tips[0].a, [0, 0, 2], .016)[2];
    check(compression < -.009 && compression > -.016001, 'tip compression');
    near(norm(hand.pressure(tips, [.3, .35, .03], up, .01)), 0, 'distant pressure');
    const tip = {a: [0, 0, 0], radius: .01};
    near(hand.pressure([tip], tip.a, up, .02)[2], -.02, 'tracked tip');
    check(hand.pressure([tip], [.02, 0, 0], up, .02)[2] > 0, 'compensating skirt');
    near(hand.pressureKernel(.01, .02), 0, 'kernel crosses zero');
    near(hand.pressureKernel(0, .02), -1, 'kernel centre');
    const vertices = new Float32Array(3 * 5000);
    vertices.set([.02, 0, 0], vertices.length - 3);
    const normals = new Float32Array(vertices.length);
    for (let k = 0; k < normals.length; k += 3) normals[k + 1] = -1;
    const field = hand.pressureField([tip], vertices, normals, .02);
    check(field instanceof Float32Array && field.length === vertices.length, 'packed output');
    near(field[1], .02, 'per-vertex normal');
    check(field[field.length - 2] < 0, 'last skirt');
    near(norm(hand.pressureField([], vertices.subarray(0, 3), up, .01)), 0, 'no fingers');
    near(field[1], .02, 'retained field');
    invalid(() => hand.pressure(Array(33).fill(tip), tip.a, up, .01), 'too many shapes');
    invalid(() => hand.pressure([{...tip, radius: 0}], tip.a, up, .01), 'zero radius');
    invalid(() => hand.pressureField([], vertices.subarray(1), up, .01), 'partial vertex');
    normals[normals.length - 1] = NaN;
    invalid(() => hand.pressureField([tip], vertices, normals, .01), 'last normal');
    return {neural, spring, swing, tracking, stretch, ...peaks, compression, thumb: tips[0].a[0]};
}
