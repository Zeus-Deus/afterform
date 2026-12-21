// Pure policy tests, and a real physics run using the unmodified Web module.
import assert from 'node:assert/strict';
import {existsSync} from 'node:fs';
import {pathToFileURL} from 'node:url';
const file = new URL('../WaterBudget.mjs', import.meta.url);
assert.ok(existsSync(file), 'Missing game-owned water budget helper');
const {measure, recommend, summarize} = await import(file);
const {createShoal, apiVersion} = await import(pathToFileURL(process.argv[2]));
assert.equal(apiVersion, 1);
const low = Array.from({length:60}, (_,i)=>i+1);
const a = summarize(low);
assert.deepEqual(a,{median:30.5,p95:57,max:60,windows:60});
assert.deepEqual(summarize(low.toReversed()),a);
for (const values of [[],[1],low.slice(0,59),[...low,1],low.with(18,NaN),low.with(2,-1),
    low.with(3,Infinity),low.with(4,0),low.with(5,'1'),new Array(60)])
    assert.throws(()=>summarize(values));
const series = n=>Array.from({length:60},()=>n);
const records = [ {detail:'medium',ms:series(1.7)}, {detail:'high',ms:series(3.2)}, {detail:'low',ms:series(.4)} ];
assert.equal(recommend(records, .399), null);
assert.equal(recommend(records, .4), 'low');
assert.equal(recommend(records, 1.69), 'low');
assert.equal(recommend(records, 1.7), 'medium');
assert.equal(recommend(records, 4), 'high');
assert.equal(recommend(records, 1, 'high'), 'low');
assert.equal(recommend(records, 3.2, 'medium'), 'medium');
assert.equal(recommend(records, 4, 'low'), 'low');
assert.equal(recommend(records.with(1,{detail:'high',ms:series(3).fill(10,0,4)}), 3.5),'medium');
for(const bad of [records.slice(1),[...records,records[0]],records.with(1,records[0]),
    records.with(2,{detail:'low',ms:[1,2]}),records.with(1,{detail:'other',ms:series(1)})])
    assert.throws(()=>recommend(bad,2));
for (const n of [0,-1,'1',NaN,Infinity]) assert.throws(()=>recommend(records,n));
assert.throws(()=>recommend(records,2,'auto'));
console.log('PASS profile selection, precision guard, missing/duplicate and invalid results');
let built=0;
const create = async options=>{ built++;return createShoal(options); };
const stopped = new AbortController();stopped.abort();
await assert.rejects(measure(create,{signal:stopped.signal}),{name:'AbortError'});
assert.equal(built,0);
const stop = new AbortController();
await assert.rejects(measure(create,{signal:stop.signal,onProgress:()=>stop.abort()}),{name:'AbortError'});
assert.equal(built,1);
const capture = await createShoal({detail:'low',marker:true});
const readings=[];
const results = await measure(create,{onProgress:p=>readings.push(p.completed)});
assert.equal(built,4); assert.equal(capture.timeS,0,'Must not advance a caller-owned game');
assert.equal(readings.at(-1),180);assert.ok(readings.every((t,i)=>t===i+1));
assert.equal(results.length,3); assert.ok(['low','medium','high'].includes(recommend(results,1e4)));
let i=0;
for(const r of results){
    const w=[64,96,144][i++];
    assert.deepEqual(r.grid,[w,w/2]);assert.equal(r.ms.length,60);
    assert.equal(r.timeS,10); assert.equal(r.signal.length,480);
    assert.deepEqual(r.counts,{impacts:4,drag:120,loads:7680});
    assert.ok(r.signal.every(row=>row.length===3&&row.every(Number.isFinite)));
    const z=r.signal.map(row=>row[0]);assert.ok(Math.min(...z)<-.08&&Math.max(...z)>.08);
    const last=r.signal.at(-1);assert.ok(last[1]>0);
    console.log(r.detail,'median and p95 of 8-step averages',summarize(r.ms), 'last',last);
}
console.log('PASS actual fresh WebAssembly worlds, measurements, cancellation and pending game left idle');
