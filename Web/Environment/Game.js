const zero = [0,0,0];
const xyz = (v, name = 'point') => vector(v, name, 3, 500000);
const speed = v => vector(v, 'velocityMS', 3, 50000);
const interval = dt => scalar(dt,'dt',1e-7,.125);
function flag(v, name) {
    if (typeof v !== 'boolean') throw new TypeError(`${name} must be a boolean`);
    return +v;
}
function upload(api, values) {
    new Float64Array(api.memory.buffer,api.input(),values.length).set(values);
}
function floats(api, address, count) {
    if (!address) throw new RangeError('Water parameters outside solver limits');
    return new Float32Array(api.memory.buffer,address,count);
}
function vec(a, i) { return [a[i],a[i+1],a[i+2]]; }
function texture(api, address, count, out) {
    out ??= new Float32Array(count);
    if (!(out instanceof Float32Array) || out.length !== count) throw new RangeError(`Expected ${count} texture values`);
    out.set(floats(api,address,count));
    return out;
}

// A throwing JS callback must not unwind through a live C++ StepOwner. Mark the tile unknown,
// let the native preflight reject it, then report the original error to the game.
async function openWater(source) {
    let busy = false, fault = null;
    function read(x,y,z,t,ptr) {
        if (fault || !source) return 0;
        try {
            const s = source(x,y,z,t);
            switch (s?.kind) {
                case 'unknown': return 0;
                case 'dry': return 1;
                case 'volume': case 'column': break;
                default: throw new TypeError('Water callback must return a synchronous water sample');
            }
            const col = s.kind === 'column';
            const normal = col ? vector(s.normal ?? [0,0,1],'normal',3,1e3) : [0,0,1];
            if (!(normal[2] > 0)) throw new RangeError('Expected upward normal');
            const values = [col ? scalar(s.surfaceM,'surfaceM') : 0,
                col ? scalar(s.depthM,'depthM',.00001) : scalar(s.headM,'headM',0),
                ...normal,...speed(s.velocityMS ?? zero),scalar(s.aeration ?? 0,'aeration',0,1)];
            new Float64Array(api.memory.buffer,ptr,9).set(values);
            return col ? 2 : 3;
        } catch (e) {
            fault = e || new Error('Water callback failed');
            return 0;
        }
    }
    const api = await openSolver({read});
    function checkFault() { if (fault) throw fault; }
    function guard(fn) {
        return (...args) => {
            if (busy) throw Error('A water read or step cannot call its own world');
            busy = true;
            try {
                const value = fn(...args);
                checkFault();
                return value;
            } finally {busy=false; fault=null;}
        };
    }
    function probe(x,y,z,t,wake,radius,velocity,arm,drag) {
        scalar(x,'x'); scalar(y,'y'); scalar(z,'z'); scalar(t,'seconds',-1e10,1e10);
        if (radius) upload(api,[...speed(velocity),...xyz(arm,'arm')]);
        const a = floats(api,api.probe(x,y,z,t,flag(wake,'wake'),radius,drag),21);
        const record = {kind:['unknown','dry','column','volume'][a[0]],inside:!!a[1]};
        if (a[0]===2) Object.assign(record, {surfaceM:a[2],depthM:a[3],immersionM:a[4],normal:vec(a,7),aeration:a[6]});
        if (a[0]===3) record.headM=a[4];
        if (a[0]>=2) Object.assign(record,{pressurePa:a[5],velocityMS:vec(a,10)});
        if (radius) {
            if (a[0]===0) return null;
            Object.assign(record,{immersed:a[13],displacedM3:a[14],forceN:vec(a,15),torqueNm:vec(a,18)});
        }
        return record;
    }
    const reads = {
        source:guard((x,y,z=0,t=api.timeS())=>probe(x,y,z,t,false,0,zero,zero,0)),
        sample:guard((x,y,z=0,{wake=false}={})=>probe(x,y,z,api.timeS(),wake,0,zero,zero,0)),
        sphere:guard((x,y,z,radius,{velocityMS=zero,armM=zero,drag=.47,wake=false}={})=>
            probe(x,y,z,api.timeS(),wake,scalar(radius,'radius',.0001,1000),velocityMS,armM,scalar(drag,'drag',0,100))),
    };
    return {api, guard, reads, checkFault};
}
function section({point,halfWidth,depth}) {
    return [...xyz(point),scalar(halfWidth,'halfWidth',.01,100000),scalar(depth,'depth',.01,100000)];
}
function twoRadii(radii) {
    const [x,y]=vector(radii,'radii',2,1000);
    if (x<.0001 || y<.0001) throw new RangeError('Contact radii must be positive');
    return [x,y];
}
export async function createEnvironment({origin=zero, current=zero, depth=10, waves=[], river, source,
    wakes='grid', gravity=9.80665, densityKgM3=1000, viscosity=1e-6, patch={}}={}) {
    if (source !== undefined && typeof source!=='function') throw new TypeError('Expected water source');
    if (!Array.isArray(waves) || waves.length>24 || (source && river) || (waves.length && (source || river)))
        throw new RangeError('Choose a single model: sea with up to 24 waves, river or source');
    const {api, guard, reads, checkFault}=await openWater(source);
    const start=xyz(origin,'origin'), transport=vector(current,'current',3,5000);
    const method=['off','rings','grid'].indexOf(wakes);
    if (method<0) throw new RangeError('Unknown wake method');
    const settings=[...start,...transport];
    if (river) settings.push(...section(river.start),...section(river.end),scalar(river.discharge,'discharge'));
    upload(api,settings);
    if (!api.setup(source?2:river?1:0,method,scalar(densityKgM3,'density',.001),scalar(gravity,'gravity',.01,100),
        scalar(viscosity,'viscosity',0,100),scalar(depth,'depth',.001),integer(patch.side ?? 81,'side',17,257),
        scalar(patch.width ?? 4.8,'width',.16,1e4),scalar(patch.column ?? .32,'column',.001,1000),
        scalar(patch.damping ?? 1.65,'damping',.01,100),scalar(patch.foamDecay ?? 3.4,'foamDecay',.01,100),
        scalar(patch.limit ?? .08,'limit',.0001,100))) throw new RangeError('Invalid water source or unstable wake configuration');
    for (const {direction,amplitude,length,phase=0} of waves) {
        upload(api, vector(direction,'direction',3,1e4));
        if (!api.swell(scalar(amplitude,'amplitude',1e-6),scalar(length,'length',.01,1e5),scalar(phase,'phase')))
            throw new RangeError('Wave cannot be represented in this depth, direction or slope');
    }
    let next=0;
    const step = guard((dt,{id=next,follow=start,drift=transport,motions=[],impacts=[],teleport=.96}={})=>{
        interval(dt);
        integer(id,'id',0,Number.MAX_SAFE_INTEGER);
        if (!Array.isArray(motions) || !Array.isArray(impacts)) throw new TypeError('Expected arrays');
        const nm=integer(motions.length,'motions',0,64), ni=integer(impacts.length,'impacts',0,64);
        const values=[...xyz(follow),...speed(drift)];
        for (let i=0;i<nm;++i) {
            const {from,to,radii=[.1,.1]}=motions[i];
            values.push(...xyz(from),...xyz(to),...twoRadii(radii));
        }
        for (let i=0;i<ni;++i) {
            const {point,strength=1,radius=.12}=impacts[i];
            values.push(...xyz(point),scalar(strength,'strength'),scalar(radius,'radius',.0001,1000));
        }
        upload(api,values);
        if (!api.flow(id,dt,nm,ni,scalar(teleport,'teleport',.0001,1e4))) return false;
        next=id+1;
        return true;
    });
    return Object.freeze({...reads, step, get timeS(){return api.timeS();}, get active(){return !!api.active();},
        reset:guard(()=>{api.clear(); next=0;}),
        field:guard(({origin,width,height,cellM,wake=false},out)=>{
            const [x,y]=vector(origin,'origin',2);
            integer(width,'width',1,1024); integer(height,'height',1,1024);
            const addr=api.field(x,y,width,height,scalar(cellM,'cellM',.0001,1000),flag(wake,'wake'));
            checkFault(); // Do not publish a partial field into the caller's buffer.
            return texture(api,addr,width*height*4,out);
        }),
        crossing:guard(points=>{
            if (!Array.isArray(points)) throw new TypeError('Expected a chain');
            const n=integer(points.length,'chain length',2,128), values=[];
            for (let i=0; i<n; ++i) values.push(...xyz(points[i]));
            upload(api,values);
            const address=api.crossing(n);
            if (!address) return null;
            const v=floats(api,address,4);
            return {point:vec(v,0),segment:v[3]};
        }),
        contact:guard((from,to,radii,dt,teleport=.96)=>{
            upload(api,[...xyz(from),...xyz(to)]);
            const address=api.brush(...twoRadii(radii),interval(dt),scalar(teleport,'teleport',.0001,1e4));
            if (!address) return null;
            const v=floats(api,address,9);
            return {point:vec(v,0),velocityMS:vec(v,3),radii:[v[6],v[7]],coupling:v[8]};
        }),
        sheet:guard(({lip,velocity,width,discharge,drop})=>{
            const data=[...xyz(lip),...speed(velocity)];
            scalar(width,'width',.001,1e4); scalar(discharge,'discharge',1e-7); scalar(drop,'drop',1e-6,1e5);
            const run=age=>{upload(api,data);return floats(api,api.sheet(width,discharge,drop,age),9);};
            const duration=run(0)[8];
            return Object.freeze({duration,at:guard(age=>{
                const v=run(scalar(age,'age',0,duration));
                return {position:vec(v,0),velocity:vec(v,3),width:v[6],thickness:v[7]};
            })});
        }),
        spray:guard(({position,velocity,age,wind=zero,drag=0})=>{
            upload(api,[...xyz(position),...speed(velocity),...speed(wind)]);
            const v=floats(api,api.spray(scalar(age,'age',0,3600),scalar(drag,'drag',0,1e4)),6);
            return {position:vec(v,0),velocity:vec(v,3)};
        }),
    });
}

function edge(value) {
    if (value===undefined) return [0,0,0,0];
    return [1,scalar(value.height,'height',-1e4,1e4),scalar(value.vx??0,'vx',-100,100),scalar(value.vy??0,'vy',-100,100)];
}
export async function createShallows({width,height,cellM=.25,gravity=9.80665,densityKgM3=1000,
    bedDrag=0,maxSubsteps=16,terrain=()=>({bed:-1})}) {
    integer(width,'width',1,512); integer(height,'height',1,512);
    const {api,guard,reads}=await openWater();
    if (!api.terrain(width,height,scalar(cellM,'cellM',.01,1000),scalar(gravity,'gravity',.01,100),
        integer(maxSubsteps,'maxSubsteps',1,64),scalar(bedDrag,'bedDrag',0,1),scalar(densityKgM3,'density',.001)))
        throw new RangeError('Could not allocate terrain');
    function index(i,j) {integer(i,'i',0,width-1); integer(j,'j',0,height-1);}
    function set(i,j,cell) {
        index(i,j);
        const wall=cell===null;
        const {bed,height=0,vx=0,vy=0}=wall?{bed:0}:cell;
        if (!api.setCell(i,j,scalar(bed,'bed',-1e4,1e4),scalar(height,'height',-1e4,1e4),
            scalar(vx,'vx',-100,100),scalar(vy,'vy',-100,100),+wall)) throw new RangeError('Bad terrain cell');
        // Clear invalidated, previously wet foam by the next surface step, as in the native API.
    }
    for (let j=0;j<height;++j) for (let i=0;i<width;++i) set(i,j,terrain((i+.5)*cellM,(j+.5)*cellM));
    let time=0;
    return Object.freeze({...reads,width,height,cellM,get timeS(){return time;},get volumeM3(){return api.volume();},
        setCell:guard(set),
        cell:guard((i,j)=>{
            index(i,j);
            const a=new Float64Array(api.memory.buffer,api.getCell(i,j),9);
            return {height:a[0],depth:a[1],vx:a[2],vy:a[3],bed:a[4],recentWet:a[5],solid:!!a[6],wet:!!a[7],foam:a[8]};
        }),
        emit:guard((i,j,amount=1)=>{index(i,j);return !!api.emit(i,j,scalar(amount,'amount',0,1));}),
        field:guard(out=>texture(api,api.terrainField(),width*height*4,out)),
        step:guard((dt,{xMin,xMax,decay=1.6,onset=1}={})=>{
            // A CFL-limited step can leave an arbitrarily small positive double remainder.
            scalar(dt,'dt',Number.MIN_VALUE,.125);
            const ptr=api.solve(dt,...edge(xMin),...edge(xMax),scalar(decay,'decay',0,100),scalar(onset,'onset',0,1000));
            if (!ptr) throw new RangeError('Invalid shallows step');
            const a=new Float64Array(api.memory.buffer,ptr,4);
            time+=a[0];
            return {advancedS:a[0],boundaryM3:a[1],substeps:a[2],complete:!!a[3]};
        }),
    });
}

export async function createWake({level=0}={}) {
    const {api,guard}=await openWater();
    scalar(level,'level');
    return Object.freeze({
        disturb:guard((from,to,radii,dt)=>{
            const [x,y]=twoRadii(radii);
            upload(api,[...xyz(from),...xyz(to)]);
            return !!api.disturb(scalar(x,'rx',.01,.96),scalar(y,'ry',.01,.96),level,interval(dt));
        }),
        splash:guard((x,y,strength=1)=>api.impulse(scalar(x,'x',-2.4,2.4),scalar(y,'y',-2.4,2.4),scalar(strength,'strength',-10,10))),
        step:guard(dt=>api.advancePool(interval(dt))),
        sample:guard((x,y)=>{scalar(x,'x');scalar(y,'y');return {surfaceM:level+api.height(x,y),foam:api.froth(x,y)};}),
        reset:guard(()=>api.resetPool()),
    });
}
