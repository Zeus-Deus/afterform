export async function test({createEnvironment, createShallows, createWake}) {
    const check = (v, m) => {if (!v) throw Error(m);};
    const calm = await createEnvironment({depth: 3, wakes: 'grid'});
    const calmLoad = calm.sphere(0,0,0,.1);
    const lift = calmLoad.forceN[2];
    check(lift > 20 && lift < 21 && calmLoad.immersed === .5, 'half submerged sphere');
    const cross = calm.crossing([[0,0,1],[0,0,.5],[1,0,-.5]]);
    check(cross.segment===1 && Math.abs(cross.point[0]-.5)<.0001, 'limb crossing');
    const brush = calm.contact([-.04,0,.02],[.04,0,-.02],[.05,.08],.02);
    check(brush.coupling>0 && brush.velocityMS[0]>3.9 && calm.timeS===0, 'swept water-relative input');
    check(calm.step(1/60,{id:5,impacts:[{point:[0,0,0]}]}), 'splash');
    const crest = calm.sample(0,0,0,{wake:true}).surfaceM;
    check(crest>0 && calm.sample(0,0).surfaceM===0 && calm.active, 'separate wake');
    const before = calm.timeS;
    check(!calm.step(1/60,{id:5}) && calm.timeS===before, 'duplicate clock');
    const field = calm.field({origin:[-.1,-.1],width:3,height:3,cellM:.1,wake:true});
    check(field.length===36 && Math.abs(field[16]-crest)<1e-5 && field[19]>0, 'dense height texture');
    calm.reset();
    check(!calm.active && calm.timeS===0, 'reset');
    const sea = await createEnvironment({current:[.1,0,0],depth:10,waves:[{direction:[1,0,0],amplitude:.08,length:3}]});
    const first = sea.sample(0,0,0);
    check(Math.abs(first.surfaceM-.08)<1e-6 && first.velocityMS[0]>.1, 'wave');
    const shifted = sea.source(0,0,0,.22).surfaceM;
    check(shifted<.07 && sea.timeS===0, 'independent sampling time');
    const stream = await createEnvironment({river:{start:{point:[0,0,1],halfWidth:1,depth:2}, end:{point:[6,0,0],halfWidth:1,depth:1},discharge:2},wakes:'rings'});
    check(stream.sample(0,2).kind==='dry' && stream.sample(-1,0).kind==='unknown', 'banks');
    check(!stream.step(.01,{impacts:[{point:[-1,0,1]}]}) && stream.timeS===0, 'missing tile');
    check(stream.step(.01,{motions:[{from:[1,0,.9],to:[1.1,0,.8],radii:[.1,.1]}]}) && stream.active,'rings');
    const speed = stream.sample(3,0).velocityMS[0];
    check(speed>1 && speed<2, 'river discharge');
    const fall = sea.sheet({lip:[0,0,2],velocity:[1,0,0],width:1,discharge:.1,drop:2});
    const end = fall.at(fall.duration);
    check(Math.abs(end.position[2])<1e-5 && end.thickness<.1,'fall');
    const drop = sea.spray({position:[0,0,2],velocity:[1,0,0],age:fall.duration});
    check(Math.abs(drop.position[2])<1e-5,'spray');
    const basin = await createShallows({width:8,height:4,cellM:.25,terrain:(x,y)=>x>1.75?null:{bed:-1,height:x<1?.1:0}});
    const volume=basin.volumeM3;
    check(basin.sample(2,0).kind==='unknown' && basin.sample(1.999999999,0).kind==='dry' && basin.sample(-1e-12,0).kind==='unknown','grid edges');
    check(basin.emit(0,0,1) && basin.cell(0,0).foam===1,'emit');
    const r=basin.step(1/60);
    check(r.complete && r.advancedS===1/60 && Math.abs(basin.volumeM3-volume)<1e-8 && basin.cell(4,0).height>0,'mass or flow');
    const buffer=new Float32Array(8*4*4);
    check(basin.field(buffer)===buffer && buffer[3]>0 && buffer[3]<1, 'grid and film');
    const partial=await createShallows({width:4,height:3,cellM:.01,maxSubsteps:1});
    const short=partial.step(.1, {xMin:{height:1}});
    check(short.advancedS>0 && !short.complete && short.advancedS===partial.timeS && short.advancedS<.1, 'partial time');
    const small=await createShallows({width:1,height:1,cellM:.25,gravity:1,maxSubsteps:1});
    const dt=.05625005, part=small.step(dt), remainder=dt-part.advancedS;
    check(!part.complete && remainder>0 && remainder<1e-7, 'short CFL remainder');
    const finish=small.step(remainder);
    check(finish.complete && finish.advancedS===remainder && small.timeS===dt, 'consume exact remainder');
    for (const bad of [()=>calm.step(1),()=>small.step(0),()=>calm.step(.01,{motions:[{}]}),()=>calm.sample(0,NaN),
        ()=>calm.field({origin:[0,0],width:10000,height:0,cellM:.1}),()=>basin.step(.025,{xMin:{height:NaN}}),
        ()=>createEnvironment({waves:[{direction:[0,0,1],amplitude:1,length:1}]}),
        ()=>createShallows({width:3,height:4,terrain:async()=>null})]) {
        let caught=false;try {await bad();} catch {caught=true;}
        check(caught && calm.timeS===0 && basin.timeS===1/60, 'bad input or partial commit');
    }
    const pool = await createWake();
    check(pool.disturb([0,0,.03],[0,0,-.03],[.1,.1],.016),'legacy contact');
    pool.splash(0,0,1);pool.step(.016);
    check(pool.sample(0,0).surfaceM>0 && pool.sample(.1,0).foam>0,'legacy response');
    pool.reset();
    check(pool.sample(.1,0).foam===0,'legacy reset');
    let nested = true;
    const custom = await createEnvironment({source:(x,y,z,t)=>{
        if (nested) custom.reset();
        if (x<0) return {kind:'unknown'};
        if (x===0) return {kind:'volume',headM:1};
        return {kind:'column',surfaceM:t,depthM:1};
    }});
    const wave={id:1,impacts:[{point:[1,0,0]}]};
    let refused=false;
    try {custom.step(.01,wave);} catch {refused=true;}
    check(refused && !custom.active && custom.timeS===0, 'nested write');
    nested = false;
    check(custom.step(.01,wave) && custom.active && custom.sample(0,0).pressurePa>9800,'retry custom water');
    check(custom.sphere(-1,0,0,.1)===null && Math.abs(custom.sample(2,0).surfaceM-.01)<1e-6,'callback time');
    const failure=Error('missing field data');
    let fail=true;
    const tiles=await createEnvironment({source:x=>{
        if (fail && x>0) throw failure;
        return {kind:'column',surfaceM:1,depthM:2};
    }});
    const area={origin:[0,0],width:2,height:1,cellM:.1}, pixels=new Float32Array(8).fill(42);
    let error;
    try {tiles.field(area,pixels);} catch (e) {error=e;}
    check(error===failure && pixels.every(v=>v===42), 'failed field must not overwrite output');
    fail=false;
    check(tiles.field(area,pixels)===pixels && pixels[0]===1 && pixels[4]===1, 'field retry');
    const level=await createEnvironment({source:()=>({kind:'column',surfaceM:.1,depthM:1})});
    const surface=level.sample(0,0,.1);
    check(!surface.inside && surface.immersionM===0 && surface.pressurePa===0, 'exact callback waterline');
    check(level.sample(0,0,.1-1e-10).inside && !level.sample(0,0,.1+1e-10).inside, 'callback waterline sides');
    const frame=1/60;
    const timed=await createEnvironment({source:(x,y,z,t)=>
        t>frame ? {kind:'unknown'} : {kind:'column',surfaceM:0,depthM:1}});
    check(timed.step(frame,{impacts:[{point:[0,0,0]}]}) && timed.timeS===frame, 'exact callback end time');
    check(timed.sample(0,0).kind==='column' && timed.field(area)[3]===0, 'committed callback time');
    check(!timed.step(frame,{impacts:[{point:[0,0,0]}]}) && timed.timeS===frame, 'missing next frame');
    timed.reset();
    check(timed.timeS===0 && timed.contact([0,0,.01],[0,0,-.01],[.1,.1],frame), 'contact end time');
    const narrow=await createShallows({width:53,height:1,cellM:.01});
    const world=await createEnvironment({source:narrow.source});
    const outside=[.53,0,0], inside=[.53-1e-10,0,0], near=[.51,0,0];
    check(narrow.source(...outside).kind==='unknown' && world.sample(...outside).kind==='unknown'
        && world.sample(...inside).kind==='column', 'half-open source');
    for (const batch of [
        {impacts:[{point:outside}]},
        {motions:[{from:outside,to:near}]},
        {motions:[{from:near,to:outside}]},
        {impacts:[{point:inside},{point:outside}]},
        {motions:[{from:inside,to:outside}]},
    ]) {
        check(!world.step(.02,batch) && world.timeS===0 && !world.active, 'missing endpoint: '+JSON.stringify(batch));
    }
    check(world.step(.02,{id:0,motions:[{from:near,to:inside}],impacts:[{point:inside}]})
        && world.timeS===.02 && world.active, 'retry just inside the boundary');
    check(!world.contact(near,outside,[.1,.1],.02) && world.contact(near,inside,[.1,.1],.02), 'contact boundary');
    check(!world.crossing([near,outside]) && world.crossing([near,inside]), 'crossing boundary');
    check(world.crossing([[inside[0],0,1],[inside[0],0,-1]])?.segment===0, 'interior crossing near edge');
    // A clipped grazing contact can query its interior at the rounded start time.
    check(world.step(.02,{motions:[{from:[.51,0,.09999999],to:[.51,0,.8]}],impacts:[{point:inside}]}),
        'grazing motion does not consume an impact');
    // A clipped sweep samples exactly one quarter of this segment. Native time
    // rounding must not move that query into the adjacent, loaded column.
    const from=[.51,0,0], to=[.59,0,.2];
    const gap=x=>x>=.53 && x<.54;
    const chain=[[.216,0,-.1],[.844,0,.1]];
    for (const kind of ['unknown','dry']) {
        const source=x=>gap(x) ? {kind} : {kind:'column',surfaceM:0,depthM:1};
        const world=await createEnvironment({source});
        for (const dt of [1/60,.02]) {
            check(!world.contact(from,to,[.1,.1],dt), 'interior clipped quarter: '+kind+' '+dt);
            check(world.step(dt,{motions:[{from,to}]})===(kind==='dry') && !world.active,
                'interior motion must honor missing and dry cells');
        }
        check(kind==='dry' || world.timeS===0, 'unloaded interior changed water clock');
        check(!world.crossing(chain) && !world.crossing([...chain].reverse()), 'missing interior midpoint');
        check(world.crossing([[.215,0,-.1],[.843,0,.1]])?.segment===0,'loaded midpoint');
    }
    const wall=await createShallows({width:100,height:1,cellM:.01,terrain:x=>gap(x)?null:{bed:-1}});
    const walled=await createEnvironment({source:wall.source});
    check(!walled.crossing(chain) && !walled.contact(from,to,[.1,.1],frame),'solid cell interior');
    // 1/5 cannot be represented in f32. An early cast moves the query to the wet
    // side of x=.5, although the exact clipped midpoint and secant both hit the wall.
    const fifth={from:[.625,0,0],to:[0,0,.3125],radii:[.125,.125]};
    const fifthChain=[[.625,0,-.0625],[0,0,.25]];
    const blocked=x=>x>=.5 && x<.51;
    const barrier=await createShallows({width:100,height:1,cellM:.01,terrain:x=>blocked(x)?null:{bed:-1}});
    for (const kind of ['unknown','dry','wall']) {
        const source=kind==='wall'?barrier.source:x=>blocked(x)?{kind}:{kind:'column',surfaceM:0,depthM:1};
        const lake=await createEnvironment({source});
        for (const reversed of [false,true]) {
            const move=reversed?{...fifth,from:fifth.to,to:fifth.from}:fifth;
            check(!lake.contact(move.from,move.to,move.radii,frame), 'clipped fifth: '+kind);
            check(!lake.crossing(reversed?[...fifthChain].reverse():fifthChain), 'secant fifth: '+kind);
            check(lake.step(frame,{motions:[move]})===(kind!=='unknown') && !lake.active,
                'fifth at wall or missing tile: '+kind);
        }
        check(kind!=='unknown'||lake.timeS===0, 'unavailable fifth changed clock');
        const valid={...fifth,from:[.625-1e-8,0,0]};
        check(lake.contact(valid.from,valid.to,valid.radii,frame)
            && lake.crossing([[valid.from[0],0,-.0625],fifthChain[1]])?.segment===0,
            'nearby column was incorrectly snapped to the boundary');
        check(lake.step(frame,{motions:[valid]}) && lake.active, 'valid retry near edge');
    }
    // Sweep representable endpoints both ways. Normalizing the ratio before
    // interpolating can still land one double ULP on the wrong side of x=.5.
    const tiled=await createEnvironment({source:x=>blocked(x)?{kind:'unknown'}:{kind:'column',surfaceM:0,depthM:1}});
    for (let d=3;d<=24;++d) for (let n=1;n<=d/2;++n) {
        const x=.5+n/32, y=.5-(d-n)/32, radii=[n/32,n/32];
        const path=[[x,0,0],[y,0,d/64]], chain=[[x,0,-n/64],[y,0,(d-n)/64]];
        for (const [a,b] of [[0,1],[1,0]]) {
            check(!tiled.crossing([chain[a],chain[b]]), 'secant at cell face: '+n+'/'+d+' direction '+a);
            check(!tiled.contact(path[a],path[b],radii,frame), 'clip at cell face: '+n+'/'+d+' direction '+a);
            check(!tiled.step(frame,{motions:[{from:path[a],to:path[b],radii}]}), 'committed missing cell');
        }
    }
    check(!tiled.active && tiled.timeS===0, 'edge sweep published a false wake');
    const calls=[];
    const observed=await createEnvironment({source:(x,y,z,t)=>{
        calls.push([x,t]);
        return {kind:'column',surfaceM:0,depthM:1};
    }});
    check(observed.step(frame,{motions:[{from:[2,0,0],to:outside},{from:near,to:outside}],impacts:[{point:outside}]}),
        'mixed sweep and impact');
    check(JSON.stringify(calls)===JSON.stringify([[.51,0],[.53,frame],[.52,frame/2],[.53,frame]]),
        'exact callback coordinates and times, once per native query');
    return {lift,crest,speed,shifted,volume};
}
