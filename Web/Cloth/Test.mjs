function check(ok, label) {
  if (!ok) throw new Error(`Cloth: ${label}`);
}
function near(a, b, tol = 1e-6) { return Math.abs(a - b) <= tol; }
function rejects(fn, label) {
  try { fn(); } catch (e) { if (e instanceof RangeError || e instanceof TypeError) return; throw e; }
  throw new Error(`Cloth accepted ${label}`);
}
const dt = 1 / 120, zero = [0, 0, 0];
const flap = {
  positions: new Float32Array([0, 0, 1, 0, .2, 1, 0, 0, .8, 0, .2, .8]),
  indices: new Uint16Array([0, 2, 1, 1, 2, 3]), pins: [1, 1, 0, 0],
};
// Two panels with an authored opening. Coincident stitch partners are distinct vertices.
function panels(closure) {
  const positions = [], normals = [], pins = [], indices = [], stitches = [];
  for (let side = 0; side < 2; ++side) for (let j = 0; j < 7; ++j) for (let i = 0; i < 5; ++i) {
    const k = pins.length;
    positions.push(0, (side ? 1 : -1) * i * .02, 1 - j * .02);
    normals.push(1, 0, 0);
    pins.push(Number(j === 0 && i > 1));
    if (i && j) indices.push(k - 6, k - 1, k, k, k - 5, k - 6);
    if (!side && !i) stitches.push(k, k + 35);
  }
  return { positions, normals, pins, indices, stitches, closure };
}
// Minimal two-joint AFW1 + split AFU1, generated in-memory, no external assets.
function patternData() {
  const pattern = new Uint8Array(20 + 64 + 4 * 68 + 6 * 4 + 8);
  const v = new DataView(pattern.buffer);
  pattern.set([65, 70, 87, 49]);
  [4, 6, 1, 2].forEach((value, i) => v.setUint32(4 + 4 * i, value, true));
  pattern.set([104, 105, 112], 20);
  pattern.set([97, 114, 109], 52);
  let off = 84;
  for (let i = 0; i < 4; ++i, off += 68) {
    const u = i % 2, t = i >> 1;
    [0, u * 20, 100 - t * 20, 1, 0, 0, u, t, 1 - t, 18, 1].forEach((x, j) => v.setFloat32(off + 4 * j, x, true));
    v.setInt32(off + 44, 2, true);
    pattern[off + 49] = 1;
    v.setFloat32(off + 52, .25, true);
    v.setFloat32(off + 56, .75, true);
  }
  for (const id of [0, 1, 2, 1, 3, 2, 2, 3]) { v.setUint32(off, id, true); off += 4; }
  const corners = new Uint8Array(8 + 6 * 8);
  corners.set([65, 70, 85, 49, 6]);
  const u = new DataView(corners.buffer);
  [0, 0, 1, 0, 0, 1, .9, 0, 1, 1, 0, 1].forEach((x, i) => u.setFloat32(8 + 4 * i, x, true));
  return { pattern, corners };
}
export async function test(sdk) {
  check(typeof sdk.createCloth === 'function', 'createCloth factory missing');
  const a = await sdk.createCloth(flap), b = await sdk.createCloth(flap);
  const initial = a.frame(), saved = a.frame();
  check(a.indices instanceof Uint32Array && a.indices[4] === 2 && a.vertexCount === 4, 'indexed mesh');
  check(initial.positions instanceof Float32Array && initial.normals[0] === 1 && near(initial.positions[8], .8), 'initial mesh');
  const gust = { wind: [8, 0, 0] };
  for (let i = 0; i < 32; ++i) check(a.step(dt, gust, saved) === saved, 'reuse output');
  const drift = saved.positions[6];
  check(saved.steps === 32 && drift > .01 && saved.positions[0] === 0 && saved.velocities[6] > 0, 'pin and free motion');
  check(initial.positions[6] === 0 && b.frame().steps === 0 && b.frame().positions[6] === 0, 'independent snapshots and instances');
  rejects(() => a.step(0), 'zero step');
  rejects(() => a.step(.051), 'oversized step');
  rejects(() => a.step(dt, { wind: [NaN, 0, 0] }), 'NaN wind');
  rejects(() => a.step(dt, {}, b.frame()), 'another instance’s output');
  check(a.frame().steps === 32 && a.frame().positions[6] === drift, 'failed steps are atomic');
  const fresh = a.reset();
  check(fresh.steps === 0 && fresh.positions[6] === 0 && saved.positions[6] === drift, 'reset and retain');
  for (const invalid of [{ indices: [1, 2, 4] }, { indices: [1, 2, 1] }, { indices: [0, 1, 2, 0, 1, 2] },
    { pins: [1, 0] }, { pins: [1, 2, 0, 0] }, { indices: [1, 2.1, 3] }, { positions: [NaN, 0, 0] }]) {
    let bad = false;
    try { await sdk.createCloth({ ...flap, ...invalid }); } catch (e) { bad = e instanceof RangeError || e instanceof TypeError; }
    check(bad, `invalid mesh accepted ${JSON.stringify(invalid)}`);
  }
  const hit = a.pick([1, .01, .82], [-5, 0, 0]);
  check(hit?.vertex === 2 && near(hit.distance, 1) && near(hit.position[0], 0), 'normalized picking');
  check(a.pick([1, .01, .82], [1, 0, 0]) === null, 'backward ray');
  rejects(() => a.pick(zero, zero), 'zero ray');
  const grip = a.step(dt, { gravity: zero, grabs: [
    { vertex: 2, target: [.08, 0, .8] }, { vertex: 3, target: [.06, .2, .8], amount: .8 },
  ] });
  check(grip.positions[6] > .07 && grip.positions[9] > .05, 'two external grabs');
  const moved = flap.positions.map((v, i) => i % 3 ? v : 2);
  const pose = a.rebase({ guides: moved });
  check(pose.positions[6] === 2 && pose.velocities.every(x => x === 0) && pose.steps === 1, 'teleport without impulse');
  moved[0] = 2.01;
  check(near(a.step(dt, { guides: moved }).positions[0], 2.01), 'moving pin');
  const skin = await sdk.createCloth({ ...flap, regions: [2, 2, 2, 2],
    normals: [1, 0, 0, 1, 0, 0, 1, 0, 0, 1, 0, 0] });
  const contact = skin.step(dt, { contacts: [{ a: [-.01, 0, .8], b: [-.01, .2, .8], radius: .05 }] });
  check(contact.positions[6] > .04 && contact.positions[9] > .04, 'capsule collision');
  skin.reset();
  const press = skin.step(dt, { gravity: zero, pressure: { outward: [1, 0, 0], depth: .04,
    tips: [{ a: [-.02, 0, .8], radius: .016 }] } });
  const reaction = press.reactions[6];
  check(near(press.pressureDepth, .036) && near(press.positions[6], -.0078) && reaction < -.02, 'pad / skin reaction');
  const before = skin.frame();
  for (const invalid of [{ guides: [0] }, { normals: Array(12).fill(NaN) }, { grabs: [{ vertex: 4, target: zero }] },
    { contacts: [{ a: zero, radius: 0 }] }, { pressure: { outward: zero, depth: .02, tips: [] } },
    { guides: moved, pressure: { tips: [{ a: zero, radius: NaN }] } }])
    rejects(() => skin.step(dt, invalid), 'bad pressure, pose or grab');
  rejects(() => skin.step(dt, { get wind() { return skin.reset(); } }), 'reentry');
  check(skin.frame().steps === before.steps && skin.frame().positions[6] === before.positions[6], 'no partial input');
  check(skin.step(dt).pressureDepth === 0, 'pad release');
  const zip = await sdk.createCloth({ ...panels('zipper'), opening: .08 });
  check(zip.frame().engaged === 7 && near(zip.zipFraction([0, 0, .94]), .5), 'seam path');
  const mid = zip.step(dt, { zipper: .5, gravity: zero });
  check(mid.engaged === 3 && mid.closed[3] === 0 && mid.closed[4] === 1, 'zipper order');
  const parted = zip.step(dt, { zipper: [0, 0, .85] });
  check(parted.engaged === 0 && zip.rebase().aperture === 1, 'projected slider persists');
  for (let i = 0; i < 75; ++i) zip.step(dt, { gravity: zero }, parted);
  const spread = Math.abs(parted.positions[65 * 3 + 1] - parted.positions[30 * 3 + 1]);
  check(spread > .01 && zip.step(dt, { zipper: 0 }).engaged === 7, 'placket relaxation and reclose');
  // The maximum legal opening must not round up past the native 30 cm limit.
  const openingSpread = async opening => {
    const item = await sdk.createCloth({ ...panels('zipper'), opening, thickness:0 });
    const result = item.frame();
    for (let i=0; i<75; ++i) item.step(dt, { zipper:1, gravity:zero }, result);
    return Math.abs(result.positions[65*3+1] - result.positions[30*3+1]);
  };
  const full = await openingSpread(.3), almost = await openingSpread(.2999);
  check(full > .01 && Math.abs(full-almost)<.002 && await openingSpread(0)<.0001, 'opening endpoint');
  rejects(() => zip.step(dt, { zipper: 1.1 }), 'invalid zipper');
  rejects(() => zip.step(dt, { pull: .5 }), 'wrong closure');
  const rip = await sdk.createCloth(panels('tear'));
  const tug = span => rip.step(dt, { gravity: zero, tear: { row: 0, axis: [0, 1, 0], span } });
  for (let i = 0; i < 35; ++i) tug(.02);
  check(rip.frame().engaged === 7, 'subthreshold tug');
  const damage = tug(.09).damage[0];
  check(damage > 0 && damage < 1 && rip.frame().engaged === 7, 'no instant rip');
  for (let i = 0; i < 11; ++i) tug(.09);
  const torn = rip.frame();
  check(torn.engaged > 0 && torn.engaged < 7 && torn.tearRow > 0 && rip.rebase().engaged === torn.engaged, 'progressive tear');
  for (let i = 0; i < 90; ++i) tug(.09);
  check(tug(.09).tearRow === -1 && rip.frame().engaged === 0 && rip.reset().engaged === 7, 'repair');
  for (const pin of [-1,0,35]) {
    const input=panels('tear');
    if (pin===-1) {
      for (let i=35; i<70; ++i) input.positions[i*3+1]+=.02;
    } else input.pins[pin]=1;
    const garment=await sdk.createCloth(input);
    const span=pin===-1 ? .035 : .07;
    for (let i=0; i<60; ++i) garment.step(dt, {gravity:zero,tear:{row:0,axis:[0,1,0],span}});
    check(pin===-1 ? garment.frame().engaged===7 : garment.frame().engaged<7,
      'tear span is the requested gap, even with separate guides or one pin: '+pin);
  }
  const tie = await sdk.createCloth({ ...panels('tie'), cordRow: 2 });
  const tails = tie.frame().cords;
  check(tails.length === 72 && tails[35] < tails[2], 'seeded cord');
  const target = Array.from(tails.slice(33, 36));
  check(tie.step(dt, { cord: { side: 0, target } }).engaged === 7, 'grip alone does not release');
  target[0] += .4;
  const pulled = tie.step(dt, { cord: { side: 0, target } });
  const tension = pulled.tension;
  check(pulled.held === 0 && tension > .05 && pulled.travel > .3 && !pulled.engaged, 'tail pull releases tie');
  check(tie.step(dt).held === -1 && !tie.rebase().engaged, 'release hand without repair');
  tie.reset();
  check(tie.step(dt, { pull: .04 }).engaged === 7 && !tie.step(dt, { pull: .15 }).engaged, 'scalar release threshold');
  rejects(() => tie.step(dt, { cord: { side: 2, target } }), 'bad tail');
  for (const side of [0,1]) {
    const input=panels('tie');
    input.pins[10]=input.pins[45]=1;
    const moving=await sdk.createCloth({...input,cordRow:2,releaseTravel:.01});
    const tip=side ? 69 : 33, target=Array.from(moving.frame().cords.slice(tip,tip+3));
    moving.step(dt, {gravity:zero,cord:{side,target}});
    const guides=input.positions.map((x,i)=>i%3===0 ? x+.015 : x);
    target[0]+=.015;
    const same=moving.step(dt,{gravity:zero,guides,cord:{side,target}});
    check(same.engaged===7 && same.travel<1e-6 && same.tension<1e-6,'moving eyelet falsely released tie');
    target[0]+=.015;
    const tug=moving.step(dt,{gravity:zero,guides,cord:{side,target}});
    check(!tug.engaged && near(tug.travel,.015), 'moving hand did not release pinned tie');
  }
  const cotton = await sdk.createCloth(flap);
  const shell = await sdk.createCloth({ ...flap, material: 'shell' });
  const wet = cotton.frame(), rain = shell.frame();
  for (let i = 0; i < 80; ++i) {
    cotton.step(dt, { waterline: .9, gravity: zero }, wet);
    shell.step(dt, { waterline: [.5, .5, .9, .9], gravity: zero }, rain);
  }
  const moisture = wet.wetness[2];
  check(moisture > .95 && wet.wetness[0] === 0 && wet.immersion[2] === 1 && wet.mass[2] > 1.7, 'cotton waterline');
  check(near(wet.meanWetness, moisture / 2) && rain.mass[2] < 1.09 && rain.wetness[2] > .8, 'shell mass and mean');
  for (let i = 0; i < 160; ++i) {
    cotton.step(dt, { airSpeed: 3 }, wet);
    shell.step(dt, { airSpeed: 3 }, rain);
  }
  check(rain.wetness[2] < .3 && wet.wetness[2] > .8 && !wet.immersion[2], 'drying in air');
  const dye = cotton.step(dt, { wetness: [.1, .2, .3, .4] });
  check(near(dye.meanWetness, .25) && near(cotton.rebase().wetness[2], .3), 'per-node moisture persists');
  check(cotton.step(dt, { soaked: true }).wetness[2] > .3 && !cotton.reset().meanWetness, 'soaking and reset');
  rejects(() => cotton.step(dt, { wetness: 1.1 }), 'wetness outside unit interval');
  rejects(() => cotton.step(dt, { waterline: 1, wetness: .4 }), 'conflicting moisture sources');
  rejects(() => cotton.step(dt, { waterline: [1, 2, NaN, 4] }), 'invalid water height');
  // Move two otherwise disconnected vertices into the same cell. Lite omits
  // the final self-separation pass; Balanced/Hero perform it once per tick.
  const layers = await sdk.createCloth({
    positions: [0,0,0, 0,.1,0, 0,0,.1, .02,0,0, .02,.1,0, .02,0,.1],
    indices: [0,1,2, 3,4,5], stretch: 0, thickness: .006,
  });
  const touch = { gravity: zero, grabs: [{ vertex: 0, target: [.02,0,0] }] };
  check(!layers.step(dt, { ...touch, quality: 'lite' }).separations, 'lite disables self-contact');
  for (const quality of ['balanced', 'hero']) {
    layers.reset();
    const separated = layers.step(dt, { ...touch, quality });
    check(separated.separations === 1 && near(Math.abs(separated.positions[0] - separated.positions[9]), .006),
      'self-contact separation');
  }
  const detached = layers.frame();
  if (typeof structuredClone === 'function') {
    structuredClone(detached.positions.buffer, { transfer: [detached.positions.buffer] });
    rejects(() => layers.step(dt, {}, detached), 'detached target');
    check(layers.frame().steps === 1, 'detached target advanced time');
  }
  const locked = cotton.step(dt, { ...gust, pins: [1,1,1,1] });
  check(locked.positions[6] === 0 && cotton.step(dt, gust).positions[6] === 0, 'streamed pins persist');
  const limited = cotton.step(dt, { pins: flap.pins, leashes: [0,0,.005,.005],
    grabs: [{ vertex: 2, target: [.15,0,.8] }] });
  check(limited.positions[6] > .004 && limited.positions[6] <= .005001, 'per-vertex leash');
  const { pattern, corners } = patternData();
  const fitted = await sdk.createCloth({ pattern, corners });
  check(fitted.vertexCount === 4 && fitted.bones.join('/') === 'hip/arm' && fitted.stitches[0] === 2, 'AFW1 metadata');
  check(fitted.joints[1] === 1 && fitted.weights[1] === .75 && near(fitted.rest[8], .8), 'skin weights and rest units');
  check(fitted.owners.length === 5 && fitted.drawIndices.length === 6 && near(fitted.drawUV[6], .9), 'AFU1 split');
  const identity = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1];
  const palette = new Float32Array([...identity, ...identity]);
  palette[28] = .4;
  const driven = fitted.rebase({ palette });
  const skinned = driven.positions[0];
  check(near(skinned, .3) && near(driven.normals[0], 1), 'weighted pose and pattern winding');
  palette[28] = .44;
  fitted.step(dt, { palette, wetness: .5 }, driven);
  check(near(driven.positions[0], .33) && driven.drawPositions.length === 15 && driven.drawWetness.length === 5,
    'posed frame');
  for (let i = 0; i < fitted.owners.length; ++i) {
    const id = fitted.owners[i];
    check(driven.drawPositions[3 * i] === driven.positions[3 * id] && driven.drawNormals[3 * i] === driven.normals[3 * id]
      && driven.drawWetness[i] === .5, 'render split shares physics');
  }
  rejects(() => fitted.step(dt, { palette, guides: moved }), 'competing pose sources');
  rejects(() => fitted.step(dt, { palette: [NaN] }), 'wrong palette');
  rejects(() => cotton.step(dt, { palette }), 'palette on unskinned mesh');
  for (const invalid of [{ pattern: pattern.slice(0, -1) }, { pattern, corners: corners.slice(0, -1) },
    { pattern, corners: new Uint8Array(0) }, { pattern, ...flap }, { ...flap, stitches: [1, 2, 3, 1] }]) {
    let bad = false;
    try { await sdk.createCloth(invalid); } catch (e) { bad = e instanceof RangeError || e instanceof TypeError; }
    check(bad, 'invalid pattern or stitches accepted');
  }
  skin.reset();
  const hand = skin.step(dt, { pressure: { hand: { center: [-.02, .0079, .781], across: [0, 1, 0], open: .44 },
    outward: [1, 0, 0], depth: .04 } });
  check(hand.pressureDepth > .015 && hand.reactions[6] < 0, 'articulated hand pressure');
  zip.reset();
  const seam = zip.seamFrame(3);
  check(near(seam.center[2], .94) && near(seam.across[1], 1) && near(seam.normal[0], 1) && near(seam.along[2], -1), 'seam basis');
  check(near(zip.fastener()[2], 1) && near(tie.fastener()[2], .96, .01) && cotton.fastener() === null, 'fastener location');
  zip.step(dt, { zipper: 1 });
  check(zip.fastener()[2] < .9, 'slider follows opening');
  rejects(() => zip.seamFrame(7), 'invalid seam row');
  rejects(() => skin.step(dt, { pressure: { hand: {}, tips: [], outward: [1, 0, 0], depth: .02 } }), 'conflicting pressure');
  const skew = palette.slice();
  skew[4] = 1; skew[5] = 0;
  rejects(() => fitted.step(dt, { palette: skew }), 'singular joint transform');
  return { drift, reaction, spread, damage, tension, moisture, skinned };
}
