export async function test({ createHair }) {
    const check = (v, msg) => { if (!v) throw Error(msg); };
    const rest = new Float32Array([0,0,1, 0,0,.9, 0,0,.8, .03,0,1, .03,0,.9, .03,0,.8]);
    const hair = await createHair({rest, pointsPerGuide: 3});
    const second = await createHair({rest, pointsPerGuide: 3});
    const base = hair.sample(0,1);
    const gust = {wind:[6,0,0]};
    let state;
    for (let i=0; i<30; ++i) state = hair.step(1/60, gust);
    const tip = hair.sample(0,1)[0];
    check(tip > .01 && base[0] === 0 && second.sample(0,1)[0] === 0, 'wind or isolation');
    check(state.steps === 2 && state.positions.length === rest.length, 'fixed clock');
    const saved = state.positions;
    for (let i=0; i<60; ++i) hair.step(1/60, {wet:1, immersed:.5, group:2});
    const clumped = hair.sample(1,1)[0]-hair.sample(0,1)[0];
    check(clumped < .025 && clumped > 0 && Math.abs(saved[6]-tip)<1e-6, 'clumping or snapshots');
    const travel = rest.map((x,i) => i%3 === 0 ? x+5 : x);
    const buf = new Float32Array(rest.length);
    const shifted = hair.step(1/240, {rest:travel}, buf);
    check(!shifted.steps && shifted.positions === buf && buf[0] === 5 && buf[6] === 5, 'teleport between steps');
    check(hair.step(1/240).steps === 1, 'remainder');
    hair.reset(rest);
    check(hair.sample(0,1)[0]===0 && hair.step(1/120, {quality:'lite'}).steps === 0, 'reset and tier');
    const hit = hair.step(1/60, {contacts:[{a:[0,0,.798],radius:.05}]});
    check(hit.contacts>0, 'sphere tool');
    hair.reset(rest);
    const offset=rest.map((n,i)=>i%3===0?n+.02:n);
    const subTick=hair.step(1/240,{rest:offset});
    check(subTick.steps===0 && Math.abs(subTick.positions[0]-.02)<1e-6 && subTick.positions[6]===0,
        'the root follows small movements between solver steps without teleporting the tip');
    for (const [quality,expected] of [['hero',120],['balanced',60],['lite',30],['dormant',0]]) {
        hair.reset(rest);
        let count=0;
        for (let i=0;i<60;++i) count+=hair.step(1/60,{quality}).steps;
        check(count===expected,'incorrect clock for '+quality);
    }
    hair.reset(rest);
    const capsule=hair.step(1/60,{contacts:[{a:[0,-.05,.798],b:[0,.05,.798],radius:.05}]});
    check(capsule.contacts>0 && Math.hypot(capsule.positions[6],capsule.positions[8]-.798)>.0524,
        'capsule did not clear the tip by the strand radius');
    hair.reset(rest.map((n,i)=>i>=9 && i%3===0 ? .003 : n));
    const near=hair.step(1/60,{radius:.006});
    check(near.collisions>0 && near.positions[15]-near.positions[6]>=.0119, 'inter-guide separation');
    const dormant = hair.step(1/30, {quality:'dormant', rest:travel});
    check(!dormant.steps && !dormant.contacts && dormant.positions[6]===5, 'dormant');
    for (const bad of [() => hair.step(.126), () => hair.step(.02, {wet:NaN}), () => hair.step(.02, {rest:[1]}),
        () => hair.sample(2,0), () => hair.step(.01, {contacts:[{a:[0,0,0],radius:0}]}),
        () => hair.step(.01, {rest}, new Float32Array(2)), () => createHair({rest:new Float32Array(9), pointsPerGuide:3})]) {
        let caught=false;
        try { await bad(); } catch { caught=true; }
        check(caught && hair.sample(0,0)[0]===5, 'invalid input mutated state');
    }
    return {tip, clumped};
}
