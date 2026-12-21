// An external game chooses the patch size. Width should alter transfer, not insert extra body forces.
import assert from 'node:assert/strict';
import {pathToFileURL} from 'node:url';
const {createKeel}=await import(pathToFileURL(process.argv[2]));
const source=()=>({kind:'column',surfaceM:0,depthM:3});
for(const method of ['rings','grid']) {
 const w=await createKeel({source,wakes:method});
 for (const width of [0,-.2,NaN,Infinity,'0.5',2]) {
  assert.throws(()=>w.splash(0,0,1.8,width),RangeError);
  assert.equal(w.active,false);
 }
 function footprint(radius){
  w.clear();const before=w.timeS;assert.equal(w.splash(0,0,1.8,radius),true);assert.equal(w.timeS,before);
  // Ring packets start displaced. A grid impulse starts as a velocity, not an altitude.
  const initial=w.sample(0,0,0,{wake:true});
  if(method==='grid'){assert.equal(initial.surfaceM,0);assert(initial.velocityMS[2]>1.5);}
  else assert(initial.surfaceM>.017);
  w.step(); // compare both at an age of exactly one fixed tick
  const a=Array.from({length:51},(_,i)=>w.sample(i*.02,0,0,{wake:true}).surfaceM);
  assert(a.every(Number.isFinite));return a;
 }
 const original=footprint(.15);
 assert.deepEqual(footprint(),original);
 const broad=footprint(.38);
 const width=p=>p.reduce((sum,v)=>sum+Math.abs(v),0);
 assert.ok(width(broad)>width(original)*1.5);
 const i=broad.findIndex((v,i)=>Math.abs(v-original[i])>.0001);
 assert(i>=0);assert(w.sample(i*.02,0,0).surfaceM===0);
 const j=footprint(.38);assert.deepEqual(j,broad);
 console.log('PASS',method,'wider footprint at unchanged static depth',width(original),width(broad));
}
