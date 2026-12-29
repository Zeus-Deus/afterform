export async function test({createExtensions, createClock}) {
    const check = (v, m) => {if (!v) throw Error(m);};
    const world = createExtensions();
    let total = 0, ready = false, checks = 0;
    function entry(id) {
        return {
            descriptor: {id, version: 1, capabilities: ['tissue'], providers: [id + '.tissue']},
            canAdvance() { ++checks; return true; },
            advance(dt) { total += dt; },
            reset() { total = 0; },
        };
    }
    const early = entry('b'), late = entry('a');
    late.canAdvance = () => ready;
    check(world.register(early) && world.register(late), 'registration');
    early.descriptor.id = 'changed';
    early.descriptor.providers[0] = 'changed';
    const shadow = entry('shadow');
    shadow.descriptor.providers = ['b.tissue'];
    check(!world.register(early) && !world.register(entry('b')) && !world.register(shadow), 'duplicate');
    check(world.list()[0].id === 'a' && world.has('b') && world.list()[1].providers[0] === 'b.tissue', 'snapshot');
    check(!world.step(1/60) && total === 0 && checks === 1, 'reject before commit');
    ready = true;
    check(world.step(1/60) && total === 2/60 && checks === 2, 'retry');
    check(world.unregister(late) && total === 0 && !world.has('a'), 'unregister');
    let nested = false;
    const guarded = entry('guarded');
    guarded.canAdvance = () => {
        nested = !world.step(.01) && !world.reset() && !world.unregister(early) && !world.register(late);
        return true;
    };
    check(world.register(guarded) && world.step(.02) && nested && total === .04, 'dispatch guard');
    check(world.reset() && total === 0 && !world.step(.2), 'reset');
    for (const bad of [{id:'a\n'}, {version:0}, {capabilities:['unexpected']}, {providers:['twice','twice']},
        {providers:[]}, {command:'unexpected'}, {id:'space here'}, {id:'x'.repeat(65)}]) {
        const candidate = entry('other');
        Object.assign(candidate.descriptor, bad);
        check(!world.register(candidate), 'bad descriptor');
    }
    const broken = entry('wrong');
    broken.advance = async () => {};
    check(!world.register(broken), 'async callback');
    broken.advance = () => false;
    check(world.register(broken), 'broken contract setup');
    let threw = false;
    try { world.step(.02); } catch { threw = true; }
    check(threw && !world.step(.02) && world.reset(), 'no blind retry after an invalid commit');
    const clock = createClock({hz:60, maxSteps:3});
    let n=0;
    const tick = (dt, id) => {check(id===n && dt===1/60,'tick and id'); ++n;};
    for(let i=0;i<144;++i) clock.advance(1/144, tick);
    check(n===60 && clock.tick===60, 'frame-rate independence');
    const stall = clock.advance(1, tick);
    check(n===63 && stall.dropped > .9 && stall.steps===3 && stall.alpha>=0 && stall.alpha<1, 'stall cap');
    const blocked = clock.advance(1/60, () => false);
    check(blocked.blocked && clock.tick===63 && clock.advance(0,tick).steps===1 && n===64,'retry same step');
    let reentered = false;
    clock.advance(1/60, () => {try {clock.advance(.04, tick);} catch {reentered=true;}});
    check(reentered && clock.tick===65, 're-entry');
    clock.reset();
    check(clock.tick===0,'clock reset');
    const tagged = () => {};
    let rejected = false;
    Object.defineProperty(tagged, Symbol.toStringTag, {get() {
        try { clock.advance(clock.dt, () => {}); } catch { rejected = true; }
        return 'Function';
    }});
    check(clock.advance(clock.dt, tagged).steps===1 && clock.tick===1 && rejected, 'nested tick during callback validation');
    const invalid = Object.defineProperty(() => {}, Symbol.toStringTag, {get() { throw Error('bad tag'); }});
    for (const bad of [() => clock.advance(-1, tagged), () => clock.advance(1, null), () => clock.advance(1, invalid)]) {
        let caught = false;
        try { bad(); } catch { caught = true; }
        check(caught && clock.advance(0, () => {}).steps===0 && clock.tick===1, 'validation faulted or advanced clock');
    }
    let failed = false, faulted = false;
    try { clock.advance(clock.dt, () => { throw Error('failed tick'); }); } catch { failed = true; }
    try { clock.advance(0, () => {}); } catch { faulted = true; }
    check(failed && faulted, 'retry after a thrown tick');
    return {checks, n};
}
