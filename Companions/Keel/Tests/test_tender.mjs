import {strict as assert} from 'node:assert';
import {existsSync} from 'node:fs';
import {resolve,join} from 'node:path';
import {pathToFileURL} from 'node:url';
const src=resolve(process.argv[2]??'.');
const request=async name => import(pathToFileURL(join(src,name)));
assert.ok(existsSync(join(src,'Tender.mjs')), 'No load distribution example');
const {createKeel}=await request('AfterformKeel.mjs');
const {makeTender,basin,swell,newSea}=await request('Tender.mjs');
const world=await newSea(createKeel,'rings');
const game=makeTender(world);
assert.equal(game.timeS,0);assert.equal(world.timeS,0);assert.equal(game.angle,0);assert.equal(game.offset,0);
const before=game.read();assert.equal(game.read().tick,0);assert.equal(before.points.length,2);
for(let i=0;i<300;i++)assert.equal(game.tick(),true);
const mid=game.read();
const close=(v,n,e)=>assert.ok(Number.isFinite(v)&&Math.abs(v-n)<e,`${v} versus ${n} ± ${e}`);
// Swell changes the depth, but its bed stays at z = -3 m.
const sea=await createKeel({source:swell});
sea.step(17);
for(let tick=17;tick<=19;tick++,sea.step()){
 const bed=sea.sample(0,0,-3),below=sea.sample(0,0,-3.001);
 assert.equal(bed.inside,true,`swell bed at tick ${tick}`);
 close(bed.pressurePa,9806.65*swell(0,0,-3,tick/60).depthM,.005);
 assert.equal(below.inside,false);assert.equal(below.pressurePa,0);
}
close(mid.angle,0,1e-8);close(mid.heave,0,.002);close(mid.loadN,mid.weightN,1);close(mid.timeS,5,1e-8);
// Weight moves only on a fixed tick. Symmetric arms and mirrored loads must yield opposite rolls.
const other=makeTender(await newSea(createKeel,'grid'));
for(let i=0;i<300;i++)other.tick();
assert.throws(()=>game.setCargo(NaN));assert.throws(()=>game.setCargo(1.05));
assert.equal(game.setCargo(.91),true);assert.equal(other.setCargo(-.91),true);
assert.equal(game.read().angle,0);assert.equal(game.read().offset,0);
let peak=0;let previous=0;
for(let i=0;i<360;i++){
 assert(game.tick()&&other.tick());const a=game.read(),b=other.read();
 close(a.angle,-b.angle,1e-6); close(a.heave,b.heave,1e-6); close(a.weightN,b.weightN,1e-6);
 assert(a.offset>=previous&&a.offset-previous<=.0251);previous=a.offset;peak=Math.max(peak,a.angle);
}
const tilted=game.read();assert(tilted.angle>.075 && tilted.angle<.42 && peak>tilted.angle+.004);
assert(tilted.points[1].immersed>tilted.points[0].immersed+.14);
close(tilted.loadN,tilted.weightN,2);close(tilted.momentNm,0,3);
const now=game.timeS;assert.equal(world.replace(()=>({kind:'unknown'}),[[0,0,0]]),false);assert.equal(game.timeS,now);
assert(game.use(swell));assert.equal(game.timeS,now);assert.equal(game.setCargo(0),true);
let osc=[];for(let i=0;i<300;i++){assert(game.tick());osc.push(game.read().heave);}
assert(Math.max(...osc)-Math.min(...osc)>.08);
assert(game.use(basin));for (let i=0;i<270;i++) assert(game.tick());close(game.angle,0,.005);
const level=game.timeS;assert(game.splash(1.1));let kick=0;for(let i=0;i<180;i++){assert(game.tick());kick=Math.max(kick,Math.abs(game.read().angle));}
assert(kick>.002);close(game.timeS,level+3,1e-8);assert.equal(game.timeS,world.timeS);
// Coverage may disappear after installation. Stop the entire two-probe tick; retry at the same time.
let covered=true;const source=x=>x>0&&!covered?{kind:'unknown'}:basin();
assert(game.use(source));covered=false;const stopped=game.read();const t=world.timeS;game.setCargo(.6);assert.equal(game.tick(),false);assert.equal(world.timeS,t);assert.deepEqual(game.read(),stopped);
covered=true;assert(game.tick());assert.equal(game.read().tick,stopped.tick+1);assert(game.read().offset>0);
console.log('PASS ferry stable, equal load, mirrored pitch, reversals, source replacement, delayed tile and vertical kick',JSON.stringify({peak,angle:tilted.angle,tiltNM:tilted.momentNm,kick,peakHeave:Math.max(...osc)}));
