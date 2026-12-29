// An existing game runs at 90 Hz. Simulate input in two Y-up spaces with independent local clocks.
import {createFootsteps, createFrame, createEnvironment} from './Afterform.mjs';

export async function route() {
    const check = (v, message) => { if (!v) throw Error(message); };
    const dt = 1 / 90;
    const readings = [];
    for (const unitsPerMetre of [1, 1 / 32]) {
        const origin = [14, 3, 5];
        const frame = createFrame({origin, unitsPerMetre});
        const feet = await createFootsteps({frame});
        const water = await createEnvironment({wakes:'grid', origin:[0,0,.06], depth:.08});
        const events = [];
        let peak = 0, distance = 0;
        for (let i=0; i<450; ++i) {
            distance += dt * (i<90 ? 0 : i<270 ? 1.97 : 3.5);
            const event = feet.step(dt, {floor:[14,3,5-distance*unitsPerMetre], yaw:0});
            const impacts = event.impacts(water);
            check(Math.abs(event.follow[0]-distance)<1e-6 && event.follow[1]===0, 'world scale or facing');
            check(i>=90 || impacts.length===0, 'standing footfall');
            check(water.step(dt, {id:i, impacts, follow:event.follow}), 'unexpected step rejection');
            for (const {point} of impacts) {
                events.push(i);
                const read = water.sample(...point, {wake:true});
                peak = Math.max(peak, read.aeration);
            }
        }
        check(events.filter(i=>i<270).length>=3 && events.filter(i=>i>=270).length>=4, 'walk or run lost contacts');
        check(peak>.05 && Math.abs(water.timeS-5)<1e-5, 'no impact or wrong game time');
        // Turning a corner in the same room: no camera motion is injected into the body.
        feet.reset();
        const spawn = feet.step(dt, {floor:origin, yaw:Math.PI/2});
        check(spawn.rebased && !spawn.landings.length && !spawn.impacts(water).length, 'new room ghost');
        readings.push(events);
    }
    check(JSON.stringify(readings[0])===JSON.stringify(readings[1]), 'scale changed event times');
    return readings[0].length;
}
