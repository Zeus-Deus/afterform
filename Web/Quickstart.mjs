// Run with Node 22+ or import from a browser module. No renderer and no clock running in the background.
import { createClock, createMotion, createEnvironment, createDynamics, seatBindings, seatSamples } from './Afterform.mjs';

const [walker, world, tissue] = await Promise.all([
    createMotion({seed: 5}),
    createEnvironment({wakes: 'grid', depth: 0.1, origin: [0, 0, .04]}),
    createDynamics({regions: seatBindings()}),
]);
const clock = createClock();
const grounded = {left: true, right: true};
let landings = 0, offset = 0, foam = 0;

function tick(dt, id) {
    const pose = walker.step(dt, {position: [id * dt * 1.3, 0, 0], walk: 'Proud'});
    const body = tissue.step(dt, {regions: seatSamples(pose.joints)});
    offset = Math.max(offset, Math.hypot(...body[0].displacement));
    const impacts = [];
    for (const side of ['left', 'right']) {
        const foot = pose.feet[side];
        if (foot.grounded && !grounded[side]) impacts.push({point: foot.contact, strength: .8});
        grounded[side] = foot.grounded;
    }
    // Our fixed-depth source is always available. Streaming games preflight coverage before moving the actor.
    if (!world.step(dt, {id, impacts, follow: pose.body})) throw Error('Water data unavailable');
    for (const {point} of impacts) {
        const sample = world.sample(...point, {wake: true});
        if (sample.kind === 'column') foam = Math.max(foam, sample.aeration);
        ++landings;
    }
    return pose;
}

// Stand-in for a couple of seconds at 30 display frames per second. Feed actual elapsed seconds in a game.
let pose;
for (let frame = 0; frame < 60; ++frame) {
    clock.advance(1 / 30, (dt, id) => { pose = tick(dt, id); });
    // Draw once: pose.joints contains world positions and rotation deltas from bind.
}
if (clock.tick !== 120 || landings < 2 || !(offset > 0 && foam > 0) || !(pose.body[0] > 2)) {
    throw Error('Expected a moving character, body response and foot splashes');
}
console.log({ticks: clock.tick, metres: pose.body[0], landings, peakDisplacementM: offset, peakAeration: foam});
