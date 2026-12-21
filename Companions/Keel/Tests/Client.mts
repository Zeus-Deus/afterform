import { createKeel, queryVersion, type WaterSource, type Keel } from './AfterformKeel.mjs';
const api:1=queryVersion;
const water:WaterSource=(x,y,z,t)=>x<0 ? {kind:'unknown'} : {kind:'column',surfaceM:t,depthM:1,normal:[0,0,1]};
const sea:Keel=await createKeel({source:water,wakes:'rings'});
const cloud=sea.sample(.1,.2,0,{wake:true});
if (cloud.kind==='volume') {
    const p:number=cloud.headM;
    // @ts-expect-error a sealed body has no free surface
    cloud.surfaceM;
}
if(cloud.kind==='column'){
    const z:number=cloud.surfaceM;
    // @ts-expect-error a point alone has no load
    cloud.forceN;
}
const result=sea.hull([0,0,0],[{armM:[1,0,0],radiusM:.15}],{omegaRadS:[0,.2,0],wake:true});
if(result){ const moment:number=result.torqueNm[1]; const f:number=result.probes[0].forceN[2]; }
// @ts-expect-error unknown coverage must be handled
result.forceN;
// @ts-expect-error no angles or dy/dx in place of a vector
sea.hull([1,0,0],[{armM:1,radiusM:.2}]);
// @ts-expect-error no hidden clock owner
sea.timeS=2;
// @ts-expect-error game callbacks are synchronous
sea.replace(async()=>({kind:'dry'}),[[0,0,0]]);
// @ts-expect-error volume head is required
const missing:WaterSource=()=>({kind:'volume'});
// @ts-expect-error only documented methods
await createKeel({source:water,wakes:'auto'});
