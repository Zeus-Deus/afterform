// Exercise the import as a game does: no renderer, no DOM, no ambient time, independent state.
import assert from 'node:assert/strict';
import {existsSync, readFileSync} from 'node:fs';
import {resolve, join} from 'node:path';
import {pathToFileURL} from 'node:url';
const file=resolve(process.argv[2]??'AfterformKeel.mjs');
assert.ok(existsSync(file),'Missing independent web probe module');
const {createKeel,queryVersion}=await import(pathToFileURL(file));
assert.equal(queryVersion,1);
const close=(v,w,eps=1e-5)=>assert.ok(Number.isFinite(v) && Math.abs(v-w)<eps,`${v} versus ${w}`);
const xyz=(a,b,t)=>a.forEach((v,i)=>close(v,b[i],t));
const origin=[0,0,0],flat=()=>({kind:'column',surfaceM:0,depthM:3});
const api=await createKeel({source:flat});
assert.equal(api.wakes,'off'); assert.equal(api.timeS,0); assert.equal(api.active,false);
assert.equal(api.splash(0,0),false);
const r=.20,vol=Math.PI*(4/3)*r**3,up=vol*1000*9.80665;
const o=api.sample(0,0,-.8); assert.equal(o.kind,'column'); close(o.pressurePa,9806.65*.8,.002);
xyz(o.normal,[0,0,1]);xyz(o.velocityMS,origin);close(o.depthM,3);close(o.immersionM,.8);
// Non-binary depths must include the bed, but not a point one millimetre below it.
for(const depthM of [.0001,2.1]){
 const column=await createKeel({source:()=>({...flat(),depthM})});
 const bed=column.sample(0,0,-depthM),below=column.sample(0,0,-depthM-.001);
 assert.equal(bed.inside,true,`bed at ${depthM} m`);assert.equal(bed.immersionM,bed.depthM);
 close(bed.pressurePa,9806.65*depthM,.005);
 assert.equal(below.inside,false);assert.equal(below.pressurePa,0);
}
const h=api.sphere(0,0,0,r);close(h.immersed,.5);close(h.displacedM3,vol/2);xyz(h.forceN,[0,0,up/2],.001);
xyz(h.torqueNm,origin);assert.equal(api.timeS,0);
const stack=[[0,0,-.6],[0,0,.7],[0,0,-3.3]];
for(const [i,p]of stack.entries()){const part=api.sphere(...p,r);close(part.immersed,i===0?1:0);assert.equal(part.inside,i===0);}
assert.equal(api.step(6),.1);assert.equal(api.timeS,.1);
let calls=[];const mouth=(x,y,z,t)=>{calls.push([x,y,z,t]);return x<-3 ? {kind:'unknown'}:x<-1?{kind:'dry'}:x>4?{kind:'volume',headM:.45,velocityMS:[1,0,0]}:{...flat(),velocityMS:[1,0,0]};};
assert.equal(api.replace(mouth,[[0,0,0],[-4,0,0]]),false);assert.equal(api.sample(0,0,0).velocityMS[0],0);
assert.equal(api.replace(mouth,[[0,0,0],[-2,0,0]]),true);
assert.equal(api.timeS,.1);calls=[];const a=api.sphere(1,2,-.8,r,{velocityMS:[1,0,0]});xyz(a.forceN,[0,0,up],.001);assert.deepEqual(calls,[[1,2,-.8,.1]]);
assert.ok(api.sphere(1,2,-.8,r).forceN[0]>25);const sealed=api.sphere(5,2,.8,r);assert.equal(sealed.kind,'volume');close(sealed.headM,.45);close(sealed.immersed,1);close(sealed.pressurePa,9806.65*.45,.001);assert.ok(!('surfaceM'in sealed));
assert.deepEqual(api.sample(-2,1,1),{kind:'dry',inside:false});assert.deepEqual(api.sample(-4,1,1),{kind:'unknown',inside:false});
assert.equal(api.sphere(-4,1,1,.1),null);xyz(api.sphere(-2,1,1,.1).forceN,origin);
const pair=[{armM:[-1,0,0],radiusM:r},{armM:[1,0,0],radiusM:r}];
assert.equal(api.hull([-2.5,0,0],pair),null);assert.equal(api.timeS,.1);assert(api.replace(flat,[origin]));
const load=api.hull(origin,pair);assert.equal(load.probes.length,2);xyz(load.forceN,[0,0,up],.001);xyz(load.torqueNm,origin);close(load.displacedM3,vol);
const spin=api.hull(origin,pair,{omegaRadS:[0,1,0]});assert(spin.torqueNm[1]<-28);close(spin.forceN[2],up,.001);
for(const [i,p]of pair.entries()){
 const b=api.sphere(p.armM[0],0,0,r,{velocityMS:[0,0,-p.armM[0]]});xyz(spin.probes[i].forceN,b.forceN);close(spin.probes[i].torqueNm[1],-p.armM[0]*b.forceN[2],.001);
}
const other=await createKeel({source:flat,densityKgM3:1025});close(other.sphere(0,0,0,r).forceN[2],up*1.025/2,.001);assert.equal(other.timeS,0);
load.probes[0].forceN[2]=0;o.normal[2]=0;assert(api.hull(origin,pair).probes[0].forceN[2]>100);assert.equal(api.sample(0,0,0).normal[2],1);
for(const mode of ['rings','grid']){
 const w=await createKeel({source:mouth,wakes:mode});
 assert.equal(w.active,false);assert.equal(w.splash(-4,0),false);assert.equal(w.splash(-1.5,0),false);assert.equal(w.splash(4.2,0),false);
 assert.equal(w.splash(0,0,1.6),true);assert.equal(w.active,true);assert.equal(w.timeS,0);
 let height=0;
 for(let k=0;k<200;k++){w.step();const s=w.sample(.24,0,0,{wake:true});height=Math.max(height,Math.abs(s.surfaceM));assert.equal(w.sample(.24,0,0).surfaceM,0);assert.equal(w.timeS,(k+1)/60);}
 assert(height>.0003,mode);if(mode==='rings')assert(!w.active);
 assert(w.splash(.3,0,-1.2));const held=w.sample(.3,0,0,{wake:true});const time=w.timeS;
 assert.equal(w.replace(()=>({kind:'unknown'}),[origin]),false);assert.deepEqual(w.sample(.3,0,0,{wake:true}),held);
 assert(w.replace(flat,[origin]));assert.equal(w.timeS,time);assert.equal(w.active,true);assert.equal(w.sample(.3,0,0,{wake:true}).surfaceM,held.surfaceM);
 w.clear();assert.equal(w.timeS,time);assert.equal(w.active,false);assert.equal(w.sample(.3,0,0,{wake:true}).surfaceM,0);
 console.log('PASS',mode,'maximum probe height',height,'m');
}
for(const spec of [{}, {source:3},{source:flat,wakes:'auto'},{source:flat,densityKgM3:NaN},{source:flat,densityKgM3:0}])await assert.rejects(createKeel(spec));
for(const k of [0,121,2.4,-1,NaN])assert.throws(()=>api.step(k));
for(const z of [NaN, Infinity, -Infinity, '3', null, 1e17])assert.throws(()=>api.sample(1,2,z));
for(const radius of [NaN,undefined,0,-1,1e9,'2'])assert.throws(()=>api.sphere(0,0,0,radius));
for(const points of [[],[{}],Array(33).fill(pair[0]),[{armM:[1,0],radiusM:1}]]) assert.throws(()=>api.hull(origin,points));
for(const fn of [null,()=>null,()=>({}),()=>({...flat(),normal:[0,0,-1]}),()=>({...flat(),normal:[0,0,0]}),()=>({...flat(),velocityMS:[0,NaN,0]}),()=>({...flat(),depthM:0}),()=>({...flat(),surfaceM:NaN}),()=>({...flat(),aeration:2}),()=>({kind:'volume',headM:-1}),async()=>flat()]){
 assert.throws(()=>api.replace(fn,[origin]));assert.equal(api.sample(0,0,0).surfaceM,0);
}
for(const mut of [()=>api.step(),()=>api.clear(),()=>api.splash(0,0),()=>api.sample(0,0,0),()=>api.replace(flat,[origin]),()=>api.hull(origin,pair)]){
 assert.throws(()=>api.replace(()=>{mut();return flat();},[origin]),/reentrant/i);assert.equal(api.timeS,.1);
}
assert.throws(()=>api.replace(flat,[]));assert.throws(()=>api.replace(()=>{throw Error('survey missing');},[origin]),/survey missing/);
assert.equal(api.step(),7/60);assert.equal(other.timeS,0);
console.log('PASS JS callback, sealed volume, clipped sphere, relative drag, right-handed torque, unavailable coverage, clock, isolated state and rejected reentry');
