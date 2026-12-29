// An external game, compiled without DOM, three.js or Node declarations.
import { createCore, features, createCloth, createHair, createInteraction, createFace, createHand, createDynamics,
    createMotion, createEnvironment, createWake, createShallows, createExtensions, createClock, createFrame, createFootsteps, createPalette,
    createKeel, createShoal, seatBindings, seatSamples, defaultMotionRig, type MotionPose, type MotionRig } from 'afterform';
import { createMotion as direct } from 'afterform/AfterformMotion.mjs';
import type { SkeletonBinding } from 'afterform';

async function drive(binding: SkeletonBinding, rig: MotionRig = binding.rig) {
    const body = await direct({rig});
    const pose = body.step(1/60);
    binding.apply(pose);
    // Both sources support rigid shoes (no toe joints); the pelvis is always present.
    createPalette(['pelvis'], binding.rig)(pose);
    createPalette(['pelvis'], body.rig)(pose);
    // @ts-expect-error a joint value must still be a numeric vector
    createPalette(['pelvis'], {pelvis:'missing'});
    const {leftBall, rightBall, ...rigid} = defaultMotionRig();
    await direct({rig:rigid});
    await direct({rig:{...rigid, leftBall:[.08,-.09,.01], rightBall:[.08,.09,.01]}});
    // @ts-expect-error The native solver requires a toe hinge on both feet or neither.
    await direct({rig:{...rigid,rightBall:[.08,.09,.01]}});
    body.step(1/60,{walk:'Robot'});
    body.step(1/60,{dance:'Salsa'});
    // @ts-expect-error A single biped can't walk and dance on the same tick.
    body.step(1/60,{walk:'Robot',dance:'Salsa'});
}
void drive;
if (direct !== createMotion) throw Error('More than one copy of the motion layer');
const [core, actor, face, dynamics, touch, hand, cloth, hair, water, grid, patch, shoal] = await Promise.all([
    createCore(), createMotion(), createFace(), createDynamics({regions: seatBindings()}),
    createInteraction(), createHand(), createCloth({positions:[0,0,1, 0,.3,1, 0,.3,.7],indices:[0,2,1],pins:[1,1,0]}),
    createHair({rest:[0,0,1, 0,0,.8, 0,0,.6],pointsPerGuide:3}), createEnvironment({wakes:'rings'}),
    createShallows({width:8,height:8,cellM:.3}), createWake(), createShoal({detail:'low',sea:'calm'}),
]);
const world = createExtensions(), clock = createClock(), frame = createFrame();
const walker = await createFootsteps({frame,floorAt:(_x,_z)=>0});
const probe = walker.step(1/90,{floor:[0,0,0],yaw:0});
if (!probe.rebased || probe.impacts(water)?.length !== 0) throw Error('Spawn impulse');
const ferry = await createKeel({source:water.source});
let count=0;
if (!world.register({descriptor:{id:'wind',version:1,capabilities:['guides'],providers:['gust']},
    canAdvance(dt){return dt>0;}, advance(){++count;}, reset(){count=0;}})) throw Error('Cannot register');
const quality = core.quality(1,'hero',features.hair);
const time=clock.advance(1/30,(dt,id)=>{
    const pose: MotionPose=actor.step(dt,{position:[id*dt,0,0],walk:'Neutral'});
    const regions=seatSamples(pose.joints);
    const hits=touch.fingers({centre:pose.joints.rightHand.position});
    const fingers=hand.step(dt,{wrist:pose.joints.rightHand});
    const data=hair.step(dt,{quality:quality.tier,contacts:hits});
    const shell=cloth.step(dt,{contacts:hits});
    const body=dynamics.step(dt,{regions});
    const weights=face.step(dt).weights;
    if (!water.step(dt,{id}) || !world.step(dt)) throw Error('Tick failed');
    const up=ferry.sphere(0,0,0,.2);
    if (!up || up.forceN[2]<=0 || !grid.step(dt).complete) throw Error('No buoyancy');
    patch.step(dt); shoal.step(); ferry.step();
    if(!Number.isFinite(body[0].displacement[0]+weights.jawOpen+frame.toWorld(fingers.tips.index)[0]+shell.positions[8]+data.positions[8]))
        throw Error('Invalid character');
});
if (time.steps!==2 || count!==2 || shoal.timeS!==clock.timeS) throw Error('Missing ticks');
if(false) {
    // @ts-expect-error a terrain sample cannot be a promise
    await createMotion({terrain:async()=>0});
    // @ts-expect-error streamed water is synchronous
    await createEnvironment({source: async () => ({kind:'dry'})});
    // @ts-expect-error a shape with no topology is not a garment
    await createCloth({positions:[]});
    // @ts-expect-error unsupported motions are not silently accepted
    actor.step(.01,{walk:'unlisted'});
    // @ts-expect-error callbacks must finish before the next tick
    clock.advance(.01,async()=>{});
    // @ts-expect-error extending a world cannot asynchronously commit
    world.register({descriptor:{id:'x',version:1,providers:['x'],capabilities:['water']},canAdvance:()=>true,advance:async()=>{},reset(){}});
}
