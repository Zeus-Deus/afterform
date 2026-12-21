// Run with Node 22+ or import as a browser module. No renderer or wall clock required.
import { apiVersion, createShoal } from './AfterformWater.mjs';

if (apiVersion !== 1) throw Error('Unexpected water API version');
const sea = await createShoal({
    detail: 'low', sea: 'calm',
    bed: (x, y) => y > 3 ? null : -1 + .1 * Math.cos(x)
});
const dt = 1 / 60, radius = .21;
const volume = 4 * Math.PI * radius ** 3 / 3;
const bodies = [
    { x: .15, density: 450, z: .27, vz: 0 },
    { x: 1.2, density: 725, z: .09, vz: 0 }
];

// The caller owns a damped vertical guide for each body. Both read one water snapshot.
for (let frame = 0; frame < 420; frame++) {
    for (const body of bodies) {
        const load = sea.sphere(body.x, 0, body.z, radius, { vz: body.vz });
        if (load.kind !== 'column') throw Error('Place the guide over water');
        const mass = body.density * volume;
        body.vz += dt * (load.forceN[2] / mass - 9.80665 - 3.1 * body.vz);
        body.z += dt * body.vz;
    }
    sea.step(); // Once per world tick, not once per body.
}
for (const body of bodies) {
    body.immersed = sea.sphere(body.x, 0, body.z, radius).immersed;
}
console.log(JSON.stringify({ timeS: sea.timeS, bodies }, null, 2));
