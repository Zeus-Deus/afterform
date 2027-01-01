function check(condition, message) {
  if (!condition) throw new Error(`Motion: ${message}`);
}
function near(a, b, tol, message) {
  check(Math.abs(a - b) <= tol, `${message}: ${a} vs ${b}`);
}
const distance = (a, b) => Math.hypot(...a.map((v, i) => v - b[i]));
function rejects(action, message) {
  try { action(); } catch (e) {
    check(e instanceof RangeError || e instanceof TypeError, `${message}: wrong error ${e}`);
    return;
  }
  throw new Error(`Motion: expected rejection: ${message}`);
}

export async function test(sdk) {
  check(typeof sdk.createMotion === 'function', 'missing biped factory');
  const walker = await sdk.createMotion();
  const idle = await sdk.createMotion({ position: [1, 2, 3] });
  const dt = 1 / 60;
  const rest = idle.step(dt);
  near(rest.joints.leftAnkle.position[2], 3.09, 1e-5, 'metres');
  check(Object.keys(rest.joints).length === 18, 'all body joints');
  check(rest.feet.left.grounded && rest.feet.right.grounded, 'resting feet');
  for (const f of Object.values(rest.feet)) {
    check(f.contact?.length === 3 && Math.abs(f.contact[2]-3) < .0003, 'missing resting contact');
  }
  const old = JSON.stringify(rest);
  let pose, steps = 0, highest = 0, drift = 0;
  for (let i = 1; i <= 240; i++) {
    const last = pose;
    pose = walker.step(dt, { position: [i * dt, 0, 0] });
    check(pose.feet.left.grounded || pose.feet.right.grounded, 'lost both feet');
    for (const side of ['left', 'right']) {
      const f = pose.feet[side];
      highest = Math.max(highest, f.ankle[2]);
      if (f.grounded) {
        near(Math.min(f.heel[2], f.toe[2]), 0, .0003, 'sole contact');
        near(f.contact[2], 0, .0003, 'reported sole point');
        if (last?.feet[side].grounded) drift = Math.max(drift, distance(last.feet[side].plant, f.plant));
      } else {
        check(f.contact === null, 'airborne foot contact');
        if (last?.feet[side].grounded) steps++;
      }
    }
    for (const j of Object.values(pose.joints)) near(Math.hypot(...j.rotation), 1, .0001, 'unit rotation');
    near(distance(pose.joints.leftHip.position, pose.joints.leftKnee.position),
      distance(walker.rig.leftHip, walker.rig.leftKnee), .0001, 'thigh length');
  }
  check(steps >= 5 && highest > .14 && drift < 1e-5, `stride ${steps} ${highest} ${drift}`);
  near(pose.body[0], 4, .02, 'tracks game');
  near(pose.velocity[0], 1, .05, 'm/s');
  near(idle.step(dt).body[0], 1, 1e-6, 'instances isolated');
  check(JSON.stringify(rest) === old, 'output mutated');
  rejects(() => walker.step(0), 'zero dt');
  rejects(() => walker.step(.2), 'huge dt');
  rejects(() => walker.step(dt, { position: [0, NaN, 0] }), 'invalid target');
  // Shallow slope and square steps in both directions. Check both ends of
  // the actual shoe rather than just the ankle or footwork flags.
  let tilt = 0, tread = 0, probes = 0, penetration = 0;
  for (const stairs of [false, true]) {
    const floor = x => {
      const run = Math.min(1.6, Math.max(0, Math.min(x - 1, 5 - x)));
      return stairs ? .12 * Math.ceil(run / .32) : .2 * run;
    };
    const hill = await sdk.createMotion({terrain(x, y) {
      check(Number.isFinite(y), 'terrain y'); probes++; return floor(x);
    }});
    for (let i = 1; i <= 420; i++) {
      const x = i / 70;
      const p = hill.step(dt, {position: [x, 0, floor(x)]});
      for (const f of Object.values(p.feet)) {
        if (f.grounded) {
          if (stairs) tread = Math.max(tread, Math.min(f.heel[2], f.toe[2]));
          else tilt = Math.max(tilt, Math.abs(f.tilt));
        } else {
          for (const v of [f.toe, f.heel]) penetration = Math.max(penetration, floor(v[0]) - v[2]);
        }
      }
    }
  }
  check(probes > 500 && tilt > .17 && tread > .55 && penetration < .002,
    `terrain ${probes} ${tilt} ${tread} ${penetration}`);
  let fail = 0;
  const safe = await sdk.createMotion({terrain() {
    if (fail === 1) return NaN;
    if (fail === 2) safe.reset();
    return 0;
  }});
  const clean = await sdk.createMotion({terrain: () => 0});
  for (let i = 1; i <= 40; ++i) {
    const input = {position: [i * dt, 0, 0]};
    if (i === 30) {
      for (fail of [1, 2]) rejects(() => safe.step(dt, input), 'bad terrain or reentry');
      fail = 0;
    }
    check(JSON.stringify(clean.step(dt, input)) === JSON.stringify(safe.step(dt, input)), 'failed solve advanced state');
  }
  const target = [.36, .24, 1.17];
  walker.reset();
  const held = walker.step(dt, {nod: [0, .3, 0], reach: {right: {position: target}}});
  near(distance(held.joints.rightHand.position, target), 0, 1e-5, 'wrist target');
  check(held.joints.head.rotation[1] > .1, 'head nod');
  check(walker.step(dt, {reach: {left: {position: [4, 0, 1]}}}).handError.left > 3, 'unreachable wrist');
  near(walker.step(dt).handError.left, 0, 0, 'stale hand error');
  rejects(() => walker.step(dt, {reach: {right: {position: target, rotation: [0,0,0,0]}}}), 'zero quaternion');
  const moved = walker.step(.1, {shift: [25000, -40, 4]});
  near(moved.feet.left.heel[2], 4, .0001, 'lift');
  const jumped = walker.step(dt, {position: [3, 4, 5], yaw: Math.PI / 2});
  near(distance(jumped.body, [3, 4, 5]), 0, .0001, 'teleport');
  near(jumped.joints.leftHip.position[0], 3.09, .002, 'yaw');
  const wide = sdk.defaultMotionRig();
  wide.girth = .15;
  const roomy = await sdk.createMotion({rig: wide}), close = await sdk.createMotion();
  let apart = 0;
  for (let i = 1; i <= 180; i++) {
    const input = {position: [i * dt, 0, 0]};
    const p = roomy.step(dt, input), q = close.step(dt, input);
    near(distance(p.joints.leftAnkle.position, q.joints.leftAnkle.position), 0, 1e-5, 'girth moved a foot');
    near(distance(p.joints.leftElbow.position, p.joints.leftHand.position),
      distance(wide.leftElbow, wide.leftHand), 2e-4, 'forearm length');
    apart = Math.max(apart, q.joints.leftHand.position[1] - p.joints.leftHand.position[1]);
  }
  check(apart > .02 && apart < .25, `arms around hips ${apart}`);
  await invalid(sdk.createMotion, {rig: {...wide, girth: -1}}, 'negative girth');
  const small = sdk.defaultMotionRig(.8);
  delete small.leftBall; delete small.rightBall;
  const rigid = await sdk.createMotion({rig: small});
  near(rigid.legLength, walker.legLength * .8, 1e-6, 'scale');
  check(!rigid.step(dt).joints.leftBall, 'rigid foot');
  check(sdk.motionWalks?.length === 26 && sdk.motionDances?.length === 2, 'movement catalogue');
  const arm = {}, stoop = {};
  for (const walk of sdk.motionWalks) {
    walker.reset();
    const speed = walker.naturalSpeed(walk);
    check(speed > .1 && speed < 3, `${walk} pace`);
    let x = 0, lean = 0;
    for (let i = 1; i <= 90; ++i) {
      const p = walker.step(1 / 30, {position: [i * speed / 30, 0, 0], walk});
      check(Number.isFinite(p.joints.head.position[0]) && p.legError < .01, `${walk} pose`);
      if (i > 30) {
        x += p.joints.leftHand.position[0] - p.joints.leftShoulder.position[0];
        const [a,b,c,d] = p.joints.chest.rotation;
        lean += 2 * (a*c + b*d);
      }
    }
    arm[walk] = x / 60;
    stoop[walk] = lean / 60;
  }
  check(arm.Zombie > arm.Neutral + .25 && stoop.Old > stoop.Neutral + .3, 'trained walks not distinct');
  rejects(() => walker.step(dt, {walk: 'Unknown'}), 'missing walk');
  rejects(() => walker.step(dt, {dance: {name: 'Salsa', blend: NaN}}), 'invalid dance');
  rejects(() => walker.step(dt, {dance: 'Salsa', walk: 'Robot'}), 'ambiguous mode');
  const runDance = (name, mirror, seed) => sdk.createMotion({seed}).then(m => {
    let count = 0, last;
    for (let i = 1; i <= 315; ++i) {
      const p = m.step(dt, {dance: {name, tempoBpm: 120, mirror}});
      for (const k of ['left', 'right']) {
        if (last && last.feet[k].grounded !== p.feet[k].grounded) ++count;
      }
      last = p;
    }
    check(count > 3 && last.weight > .98, 'dance feet or weight');
    near(last.dancePhase, .25, 1e-4, 'dance clock');
    let stop;
    for (let i = 0; i < 100; ++i) stop = m.step(dt);
    check(stop.feet.left.grounded && stop.feet.right.grounded && stop.weight < .01, 'dance stop');
    return last.joints.rightHand.position;
  });
  const salsa = await runDance('Salsa', false, 1);
  for (const p of [await runDance('House', false, 1), await runDance('Salsa', true, 1), await runDance('Salsa', false, 2)])
    check(distance(p, salsa) > .001, 'dance name, reflection or variation ignored');
  function blended() {
    walker.reset();
    let p;
    for (let i = 1; i <= 120; i++) p = walker.step(dt, {position: [i * dt, 0, 0],
      walk: {name: 'Drunk', to: 'Zombie', blend: .5, restless: .7}});
    return p.joints.leftHand.position[2];
  }
  const blendZ = blended();
  near(blended(), blendZ, 0, 'reset reproduces drift');
  check(typeof sdk.createHand === 'function', 'hand solver missing');
  const hand = await sdk.createHand({side: 'right'});
  const other = await sdk.createHand({side: 'left', rig: sdk.defaultHandRig('left')});
  check(hand.palm[1] < -.9 && other.palm[1] > .9, 'opposing palms');
  const grip = hand.hold({radius: .016});
  other.hold({radius: .016});
  const turn = hand.facing([1,0,0], [0,0,1]);
  const wrist = hand.wristFor(target, grip.position, turn);
  const twist = hand.along([0,-1,0], [.7,0,-.7]);
  near(Math.hypot(...twist), 1, .00001, 'bar rotation');
  walker.reset();
  const armPose = walker.step(dt, {reach: {right: {position: wrist, rotation: turn}}});
  near(armPose.handError.right, 0, .00001, 'reachable grip');
  let fingers, mirror, peak = 0;
  for (let i=0; i<120; ++i) {
    const prev = fingers;
    fingers = hand.step(dt, {wrist: armPose.joints.rightHand});
    mirror = other.step(dt);
    if (prev) peak = Math.max(peak, Math.abs(fingers.shape.curl[7] - prev.shape.curl[7]));
  }
  check(peak > .01 && peak < .3, 'finger response');
  check(fingers.shape.curl instanceof Float32Array && Object.keys(fingers.joints).length === 15, 'all finger joints');
  near(distance(fingers.prop.position, target), 0, 1e-5, 'held world prop');
  near(distance(fingers.prop.side, [0,0,1]), 0, 1e-5, 'facing');
  near(distance(hand.step(dt, {wrist: {position: [0,0,0], rotation: twist}}).prop.side, [0,-1,0]), 0, .0001, 'along');
  for (const finger of ['thumb','index','middle','ring','little']) {
    const d = fingers.clearance[finger];
    check(d > -.0012 && d < .0025, `grip clearance ${finger}: ${d}`);
  }
  for (let i=0; i<15; ++i) near(fingers.shape.curl[i], mirror.shape.curl[i], .045, 'mirrored grip');
  const bend = fingers.shape.curl.slice(6,9).reduce((a,b) => a+b);
  check(bend > 1.4, 'middle finger wraps handle');
  hand.release();
  const loose = hand.step(dt);
  check(loose.prop === null && loose.clearance === null, 'release');
  hand.setGoal('open');
  for (let i=0; i<80; ++i) hand.step(dt);
  const open = hand.step(dt);
  check(open.shape.curl[7] < .05, 'open');
  hand.setGoal(fingers.shape);
  for (let i=0; i<80; ++i) hand.step(dt);
  near(hand.step(dt).shape.curl[7], fingers.shape.curl[7], .001, 'custom hand shape');
  const box = hand.hold({position:[0,-.04,-.09], half:[.035,.04,0], radius:.005, seat:false});
  near(box.position[1], -.04, 1e-6, 'unseated prop');
  rejects(() => hand.hold({radius: -1}), 'invalid radius');
  rejects(() => hand.hold({side:[0,1,0], up:[0,1,0]}), 'degenerate prop frame');
  rejects(() => hand.setGoal({curl: [1]}), 'bad shape');
  rejects(() => hand.step(dt, {wrist:{position: [Infinity,0,0]}}), 'bad wrist');
  near(hand.step(dt).prop.radius, .005, 1e-6, 'bad hold changed prop');
  near(distance(fingers.prop.position, target), 0, 1e-5, 'retained hand pose');
  // Starting on a slope should work without requiring a first step.
  const slope = x => 10 + .2 * (x - 100000);
  const placed = await sdk.createMotion({position: [100000, 9, 10], terrain: slope});
  const still = placed.step(dt);
  for (const f of Object.values(still.feet)) {
    for (const point of [f.toe, f.heel, f.plant]) near(point[2], slope(point[0]), .001, 'initial slope');
  }
  async function invalid(factory, options, label) {
    try { await factory(options); } catch (e) {
      check(e instanceof RangeError || e instanceof TypeError, `wrong rejection for ${label}`);
      return;
    }
    throw new Error(`Motion: expected rejection for ${label}`);
  }
  await invalid(sdk.createMotion, {seed: 2**32}, 'seed overflow');
  await invalid(sdk.createMotion, {style: {patience: .4}}, 'patience');
  await invalid(sdk.createMotion, {rig: {...small, leftKnee: small.leftHip}}, 'degenerate leg');
  await invalid(sdk.createMotion, {rig: {...small, rightBall: [0,0,0]}}, 'one ball');
  await invalid(sdk.createHand, {side: 'both'}, 'bad side');
  const bad = sdk.defaultHandRig();
  bad.index[1] = bad.index[0];
  await invalid(sdk.createHand, {rig: bad}, 'bad finger');
  rejects(() => walker.step(dt, new Map()), 'non-record frame');
  rejects(() => walker.step(dt, {get yaw(){ walker.reset(); return 0; }}), 'reentrant getter');
  hand.reset();
  const a = hand.step(dt, {swing: 1});
  hand.reset();
  check(JSON.stringify(hand.step(dt, {swing: 1})) === JSON.stringify(a), 'reset hand');
  rejects(() => walker.step(dt, {dance: {name: 'Salsa', tempoBpm: 301}}), 'tempo out of range');
  rejects(() => hand.hold({radius: Number.MIN_VALUE}), 'radius underflow');
  // Preserve a caller-provided, non-zero bind wrist and finger offsets.
  const offset = sdk.defaultHandRig();
  offset.wrist = [.08,.21,.87];
  for (const f of ['thumb','index','middle','ring','little'])
    offset[f] = offset[f].map(p => p.map((v,i) => v + offset.wrist[i]));
  const translated = await sdk.createHand({rig: offset});
  near(distance(translated.step(dt, {swing: 1}).tips.index, a.tips.index), 0, 1e-5, 'bind wrist offset');
  return { steps, highest, drift, bend, fingertipZ: fingers.tips.index[2], blendZ, salsaX: salsa[0], tilt, tread, reachZ: held.joints.rightHand.position[2], pelvisZ: pose.joints.pelvis.position[2] };
}
