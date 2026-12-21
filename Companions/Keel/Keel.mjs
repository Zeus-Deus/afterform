// The builder supplies the reviewed Wasm reactor and the stock offline loader.
export const queryVersion = 1;
let compiledKeel;
const zero = [0, 0, 0];
const kinds = ['unknown', 'dry', 'column', 'volume'];

function bounded(n, lo, hi) {
    if (!Number.isFinite(n) || n < lo || n > hi) throw RangeError(`Expected a number in [${lo}, ${hi}]`);
    return n;
}
function xyz(v, limit) {
    if (!Array.isArray(v) || v.length !== 3) throw TypeError('Expected three components');
    return [bounded(v[0], -limit, limit), bounded(v[1], -limit, limit), bounded(v[2], -limit, limit)];
}
function useWake(w) {
    if (typeof w !== 'boolean') throw TypeError('Expected a boolean wake selector');
    return w ? 1 : 0;
}
function sourceFunction(f) {
    if (typeof f !== 'function' || f.constructor?.name === 'AsyncFunction')
        throw TypeError('Expected a synchronous water source');
    return f;
}
function empty(kind, force) {
    if (!force) return {kind, inside:false};
    if (kind === 'unknown') return null;
    return {kind, inside:false, immersed:0, displacedM3:0, forceN:[0,0,0], torqueNm:[0,0,0]};
}
function checkedList(items) {
    if (!Array.isArray(items) || items.length < 1 || items.length > 32)
        throw RangeError('Expected 1–32 probes');
    return items;
}

// Local metres, metres per second and radians. One owner calls step, never a renderer or a probe.
export async function createKeel({source, wakes='off', densityKgM3=1000}={}) {
    let read = sourceFunction(source);
    const methods = ['off','rings','grid'];
    let mode = methods.indexOf(wakes);
    if (mode < 0) throw RangeError('Expected off, rings or grid');
    const density = Math.fround(bounded(densityKgM3, 1, 5000));
    compiledKeel ??= compileStation(keelBinary);
    const api = await openStation(await compiledKeel);
    if (!api.keelInit(mode, density)) throw Error('Could not configure water');
    let ticks = 0, locked = false;
    // Also cover the source's getters, validation and the entire multi-probe read. An invalid
    // call must not install a new source, change the wake or leave a nested clock advance.
    function guard(fn) {
        if (locked) throw Error('Reentrant water operation');
        locked = true;
        try { return fn(); } finally { locked = false; }
    }
    function probe(fn, point, radius, velocity, arm, wake) {
        const [x,y,z] = xyz(point, 10000);
        const value = fn(x, y, z, ticks / 60);
        if (!value || typeof value !== 'object' || typeof value.then === 'function')
            throw TypeError('The source must return a water record synchronously');
        const kind = kinds.indexOf(value.kind);
        if (kind < 0) throw TypeError('Expected a water record with a known kind');
        if (kind < 2) return empty(kinds[kind], radius > 0);
        const flow = xyz(value.velocityMS === undefined ? zero : value.velocityMS, 1000);
        const column = kind === 2;
        const level = column ? bounded(value.surfaceM, -10000, 10000) : bounded(value.headM, 0, 10000);
        const depth = column ? bounded(value.depthM, .0001, 10000) : 0;
        const normal = column && value.normal !== undefined ? xyz(value.normal, 1) : [0,0,1];
        if (!(normal[2] > 0 && Math.abs(Math.hypot(...normal) - 1) < .001))
            throw RangeError('Expected an upward unit normal');
        const air = column && value.aeration !== undefined ? bounded(value.aeration, 0, 1) : 0;
        const address = api.keelLoad(kind, x,y,z, level,depth,...normal,...flow,air,radius,...velocity,...arm,wake);
        if (!address) throw RangeError('The water record or probe is outside the physical range');
        const a = new Float32Array(api.memory.buffer, address, 21);
        if (a[0] === 1) return empty('dry', radius > 0);
        if (a[0] !== kind) throw Error('Unexpected water domain');
        const v = i => [a[i],a[i+1],a[i+2]];
        const out = {kind:kinds[kind], inside:!!a[1], pressurePa:a[5], velocityMS:v(9)};
        if (column) Object.assign(out, {surfaceM:a[2],depthM:a[3],immersionM:a[4],normal:v(6),aeration:a[17]});
        else out.headM = a[4];
        if (radius) Object.assign(out, {immersed:a[12],displacedM3:a[13],forceN:v(14),torqueNm:v(18)});
        return out;
    }
    return Object.freeze({
        get wakes() {return methods[mode];},
        densityKgM3:density,
        // Unlike waves at the same time, a live ring packet and a grid have no lossless mapping.
        // Let the game wait for sleep or ask explicitly to discard the remaining disturbance.
        setWakes(name, options={}) {
            return guard(() => {
                const next = methods.indexOf(name);
                const {discard=false} = options;
                if (next < 0) throw RangeError('Expected off, rings or grid');
                if (typeof discard !== 'boolean') throw TypeError('Expected an explicit discard flag');
                if (next === mode) return true;
                if (!discard && api.keelActive()) return false;
                if (!api.keelInit(next,density)) return false;
                mode = next;
                return true;
            });
        },
        get timeS() {return ticks / 60;},
        get active() {return !!api.keelActive();},
        clear() {guard(() => api.keelClear());},
        step(count=1, driftMS=[0,0]) {
            return guard(() => {
                if (!Number.isInteger(count) || count < 1 || count > 120 || !Number.isSafeInteger(ticks + count))
                    throw RangeError('Expected 1–120 ticks');
                if (!Array.isArray(driftMS) || driftMS.length !== 2) throw TypeError('Expected [vx, vy]');
                const u = bounded(driftMS[0],-50,50), v = bounded(driftMS[1],-50,50);
                for (let i=0; i<count; i++) {
                    if (!api.keelAdvance(u,v)) throw Error('Wake step rejected');
                    ticks++;
                }
                return ticks / 60;
            });
        },
        replace(next, points) {
            return guard(() => {
                const candidate = sourceFunction(next);
                const check = Array.from(checkedList(points), p => xyz(p,10000));
                for (const p of check) if (probe(candidate,p,0,zero,zero,0).kind === 'unknown') return false;
                read = candidate;
                return true;
            });
        },
        splash(x,y,strength=1.5,radiusM=.15) {
            return guard(() => {
                bounded(x,-10000,10000);bounded(y,-10000,10000);bounded(strength,-2,2);
                bounded(radiusM,.12,1);
                if (!mode || strength===0 || x*x+y*y>=4.8*4.8) return false;
                if (probe(read,[x,y,0],0,zero,zero,0).kind !== 'column') return false;
                return !!api.keelImpact(x,y,strength,radiusM);
            });
        },
        sample(x,y,z=0, options={}) {
            return guard(() => {
                const {wake=false} = options;
                return probe(read,[x,y,z],0,zero,zero,useWake(wake));
            });
        },
        sphere(x,y,z,radius,options={}) {
            return guard(() => {
                const {wake=false,velocityMS=zero} = options;
                return probe(read,[x,y,z],bounded(radius,.0001,100),xyz(velocityMS,1000),zero,useWake(wake));
            });
        },
        hull(centreM, points, options={}) {
            return guard(() => {
                const {wake=false,velocityMS=zero,omegaRadS=zero} = options;
                const w = useWake(wake), c = xyz(centreM,10000), v = xyz(velocityMS,1000), [p,q,r] = xyz(omegaRadS,100);
                // The caller supplies already rotated, non-overlapping pontoons. Compute v + omega x arm.
                const prepared = Array.from(checkedList(points), point => {
                    const [x,y,z] = xyz(point.armM,100);
                    return {arm:[x,y,z], position:xyz([c[0]+x,c[1]+y,c[2]+z],10000),
                            velocity:xyz([v[0]+q*z-r*y, v[1]+r*x-p*z, v[2]+p*y-q*x],1000),
                            radius:bounded(point.radiusM,.0001,100)};
                });
                const result = {probes:[],forceN:[0,0,0],torqueNm:[0,0,0],displacedM3:0};
                for (const a of prepared) {
                    const hit = probe(read,a.position,a.radius,a.velocity,a.arm,w);
                    if (!hit) return null;
                    result.probes.push(hit);
                    for (let i=0; i<3; i++) {
                        result.forceN[i] += hit.forceN[i];
                        result.torqueNm[i] += hit.torqueNm[i];
                    }
                    result.displacedM3 += hit.displacedM3;
                }
                return result;
            });
        }
    });
}
