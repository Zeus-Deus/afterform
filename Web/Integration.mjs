// This client runs unattended in Node, pages and module workers against the actual distributed garment.
export async function play(sdk, pattern, corners) {
const {createCloth,createMotion,createPalette,createFace,createHair,createEnvironment,createDynamics,createInteraction,
    createCore,createClock,createExtensions,seatBindings,seatSamples}=sdk;
const check=(v,m)=>{if(!v) throw Error(m);};
const [actor,face,cloak,hair,water,body,touch,core] = await Promise.all([
    createMotion({seed:8}),createFace({seed:10}),
    createCloth({pattern,corners,closure:'tie'}),
    createHair({rest:[0,0,1.52, -.05,0,1.46, -.09,0,1.4],pointsPerGuide:3}),
    createEnvironment({wakes:'grid',origin:[0,0,.03],depth:.08}),createDynamics({regions:seatBindings()}),
    createInteraction(),createCore()
]);
const skin=createPalette(cloak.bones,actor.rig,{forward:'y'});
const identity={joints:{}};
for(const key of ['spine','chest']) identity.joints[key]={position:actor.rig[key],rotation:[0,0,0,1]};
const palette=skin(identity);
const frame=cloak.rebase({palette});
check(cloak.bones.join()==='spine,chest' && cloak.owners.length>cloak.vertexCount,'real split garment');
check(Math.abs(frame.positions[0]-cloak.rest[1])<1e-6 && Math.abs(frame.positions[1]+cloak.rest[0])<1e-6,'positive Y faces forward');
const opening=frame.engaged;
const clock=createClock(),world=createExtensions();
const uniform=createPalette(['a'],actor.rig,{names:{a:'spine'}});
const half=Math.SQRT1_2;
const quarter=uniform({joints:{spine:{position:[1,2,3],rotation:[0,0,half,half]}}});
check(Math.abs(quarter[1]-1)<1e-6 && Math.abs(quarter[4]+1)<1e-6 && Math.abs(quarter[14]-2)<1e-6,'rotated anchor');
for(const bad of [()=>createPalette(['absent'],actor.rig),()=>skin({joints:{}}),()=>skin(identity,new Float32Array(2))]) {
    let rejected=false;try {bad();}catch {rejected=true;}check(rejected,'invalid pose, name or buffer');
}
let wind=0,steps=0,peak=0,wet=0,faceMotion=0,push=0,free=0,splashes=0,crest=0,clothDrift=0,tip=0,coat;
const feet={left:true,right:true};
check(world.register({descriptor:{id:'breeze',version:1,capabilities:['guides'],providers:['wind']},
    canAdvance(dt){return dt>0;}, advance(dt){wind=6*Math.sin(++steps*dt*4);},reset(){wind=steps=0;}}),'breeze');
function tick(dt,id) {
    if(!world.step(dt)) throw Error('provider');
    const head=face.step(dt,{mood:{joy:.45}, listener:[.1,-.08]});
    const pose=actor.step(dt,{position:[id*dt*.9,0,0],yaw:0,nod:[head.headRoll,-head.headPitch,-head.headYaw]});
    check(skin(pose,palette)===palette,'reusable palette');
    const impacts=[];
    for (const side of ['left','right']) {
        const f=pose.feet[side];
        if(f.grounded&&!feet[side]) impacts.push({point:f.contact,strength:1});
        feet[side]=f.grounded;
    }
    if(!water.step(dt,{id,follow:pose.body,impacts})) throw Error('bad water tick');
    for(const {point} of impacts) {
        const s=water.sample(...point,{wake:true});
        check(s.kind==='column','no water');crest=Math.max(crest,s.surfaceM-.03);++splashes;
    }
    const input=touch.step(dt,id===75?{mode:'tap',normal:[0,-1,0]}:{});
    push=Math.max(push,Math.hypot(...input.displacement));
    body.hold(0,input.drive);
    const b=body.step(dt,{regions:seatSamples(pose.joints)});
    peak=Math.max(peak,Math.hypot(...b[0].displacement));
    const q=core.quality(1).tier;
    coat=core.film(dt,{...coat, material:'hair',spray:id<90?.75:0});
    const [x,y,z]=pose.joints.head.position;
    const guides=hair.step(dt,{quality:q,rest:[x,y,z, x-.05,y,z-.06, x-.09,y,z-.12],wet:coat.moisture,wind:[0,wind,0]});
    tip=Math.max(tip,Math.abs(guides.positions[7]-y));
    if(!id) cloak.rebase({palette},frame);
    cloak.step(dt,{palette,wind:[-3,wind,0],quality:q,soaked:id>40&&id<80,...(id===35?{pull:.2}:{})},frame);
    wet=Math.max(wet,frame.meanWetness);
    if(frame.engaged===0)++free;
    faceMotion=Math.max(faceMotion,head.weights.mouthSmileLeft);
    clothDrift=Math.max(clothDrift,Math.abs(frame.drawPositions[0]-cloak.rest[1]));
    check(frame.drawPositions.every(Number.isFinite) && frame.steps===id+1,'finite skinned garment/advances');
}
for(let f=0;f<60;++f) clock.advance(1/30,tick);
check(steps===120 && clock.tick===120 && Math.abs(water.timeS-2)<1e-6,'one clock');
check(opening===19 && free>60 && wet>.1 && clothDrift>1.3,'tie release and wet cloth');
check(peak>.0001 && push>.001 && faceMotion>.1 && tip>.002,'character motion');
check(splashes>=2 && crest>.001,'planted feet ripple water');
return {steps,opening,free,wet,peak,push,faceMotion,tip,splashes,crest,clothDrift};
}