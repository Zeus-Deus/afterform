// Same contract on the main thread, in workers and in Node.
export async function test({ createCore }) {
    const check = (v, msg) => { if (!v) throw Error(msg); };
    const core = await createCore();
    const actors = [{ distance: 1 }, { distance: 2, priority: 1 }, { distance: 36 }];
    const hero = core.quality(7.49);
    check(hero.tier === 'hero' && hero.strands === 16 && hero.iterations === 5 && hero.selfCollision, 'hero');
    check(core.quality(7.5).tier === 'balanced' && core.quality(16).tier === 'lite', 'distance in metres');
    const plan = core.assign(actors, hero.cost);
    check(plan.tiers.join() === 'dormant,hero,dormant' && plan.used === hero.cost, 'priority');
    check(core.assign([{distance: 1, mask: 0}], 1000).used === 0, 'disabled');
    const full = Array(4096).fill({distance: 36});
    full[0] = {get distance() { full.push({distance: 1}); return 1; }};
    const fixed = core.assign(full, hero.cost);
    check(full.length === 4097 && fixed.tiers.length === 4096 && fixed.tiers[0] === 'hero' &&
        fixed.used === hero.cost, 'request count changed during staging');
    const initial = core.plan(actors, 2, 0).used;
    const throttled = core.plan(actors, 2, 10).used;
    check(initial > throttled && throttled > 0, 'CPU budget feedback');
    check((await createCore()).plan(actors, 2, 10).used === initial, 'independent planners');
    for (const nested of [() => core.reset(), () => core.plan(actors, 0, 0), () => core.assign(actors, 0)]) {
        let rejected = false, failed = false;
        const bad = {get distance() {
            try { nested(); } catch { rejected = true; }
            return NaN;
        }};
        try { core.plan([bad], 2, 0); } catch { failed = true; }
        check(failed && core.plan(actors, 2, 0).used === throttled, 'failed plan changed budget feedback');
        check(rejected, 'nested planner operation');
    }
    core.reset();
    check(core.plan(actors, 2, 10).used === initial, 'planner reset');
    const wet = core.film(1/60, { inside: true, material: 'cotton' });
    const dry = core.film(1/60, { ...wet, material: 'cotton', airSpeed: 2 });
    check(wet.surface > wet.moisture && dry.surface < wet.surface && dry.massScale > 1, 'film');
    for (const bad of [() => core.assign(full, 1), () => core.quality(NaN), () => core.assign([{distance: 2, mask: 32}], 12),
        () => core.plan([{distance: 1, ceiling: 'auto'}], 1, 0), () => core.film(0),
        () => core.film(.02, { material: 'wood' }), () => core.film(.01, {inside: 1})]) {
        let caught = false;
        try { bad(); } catch { caught = true; }
        check(caught, 'bad budget or film input accepted');
    }
    return { initial, throttled, coat: wet.surface, cotton: wet.moisture };
}
