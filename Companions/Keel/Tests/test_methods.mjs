import {strict as assert} from 'node:assert';
import {pathToFileURL} from 'node:url';
const {createKeel} = await import(pathToFileURL(process.argv[2]));
const lake = () => ({kind:'column',surfaceM:.125,depthM:1.75});
const world = await createKeel({source:lake,wakes:'rings',densityKgM3:1025});
const peer = await createKeel({source:lake,wakes:'off'});
assert.equal(typeof world.setWakes, 'function', 'No explicit change of local wake method');
for(const method of ['grid','rings','off','grid','off','rings']){
 const old=world.wakes; const stored=world.sphere(0,0,.125,.25);
 if (old!=='off') {
    assert(world.splash(0,0,1.8));world.step(4);assert(world.active);
    const running=world.sample(0,0,0,{wake:true});
    assert.equal(world.setWakes(old),true);
    assert.equal(world.setWakes(method),false);
    assert.throws(()=>world.setWakes('invalid',{discard:true}));
    assert.throws(()=>world.setWakes(method,{discard:1}));
    assert.deepEqual(world.sample(0,0,0,{wake:true}),running);
    assert.equal(world.wakes,old);
 }
 const before=world.timeS;
 assert.equal(world.setWakes(method,{discard:true}),true);
 assert.equal(world.wakes,method);assert.equal(world.active,false);assert.equal(world.timeS,before);
 assert.deepEqual(world.sphere(0,0,.125,.25,{wake:true}),stored);
 assert.equal(world.densityKgM3,1025);assert.equal(peer.wakes,'off');assert.equal(peer.timeS,0);
 assert.throws(()=>world.replace(()=>{world.setWakes(old);return lake();},[[0,0,0]]),/reentrant/i);
 assert.equal(world.wakes,method);assert.equal(world.timeS,before);
}
for(let i=0;i<300;i++) {
 assert.equal(world.setWakes('grid'),true);assert.equal(world.setWakes('off'),true);
}
assert(world.replace((x,y,z,t)=>({...lake(),surfaceM:t}),[[0,0,0]]));
const seconds=world.step(120);assert.ok(Math.abs(world.sample(0,0).surfaceM-seconds)<1e-6);
assert.throws(()=>world.step(1,[0,51]));assert.equal(world.timeS,seconds);
console.log('PASS safe method boundaries, retained time & source, disabled/active wakes, explicit discard, 600 switches');
