// An ordinary client of the generated module. In a game use:
// import {createShoal} from './AfterformWater.mjs';
// This file owns the density control, one vertical degree of freedom, bottom stop and input clock.
// The mooring in the other example is deliberately absent. Do not feed our own wake into the load.
const el=id=>document.getElementById(id);
const scene=harbour(el('harbour'));
const grip=el('grip');
let hand=null,projection;
const dt=1/60, radius=.21, volume=4*Math.PI*radius**3/3, x=.15;
const bed=(x,y)=>-1.12+.10*Math.cos(1.72*x)+.08*Math.sin(2.6*x+2*y);
const state=document.body.dataset;
let pool,sea,ticks,impacts,still,z,v,contact,hitTime;
const timing=frameClock();
let running=false,dirty=true,loading=false;
let density=450,vectors=false;
const load=()=>pool.sphere(x,0,z,radius,{vz:v});
function play(on) {
    running=on; timing.reset();
    el('play').setAttribute('aria-pressed',String(on));
    el('play').querySelector('span').textContent=on?'Pause':'Play';
    dirty=true;
}
async function start(next,reset=false) {
    if (loading) return;
    loading=true;
    const resume=hand ? hand.playing : running;
    letGo(false);
    play(false);
    for (const ctrl of document.querySelectorAll('button,input')) ctrl.disabled=true;
    try {
        pool=await createShoal({detail:'low',sea:next,bed});
        sea=next; ticks=impacts=still=0; z=.075; v=0; contact=false; hitTime=-10;
        if (reset) {density=450; el('density').value=density;}
        el('calm').setAttribute('aria-pressed',String(sea==='calm'));
        el('swell').setAttribute('aria-pressed',String(sea==='coast'));
        play(resume); paint(); state.ready='yes';
    } catch (e) {stop(e);return;}
    for (const ctrl of document.querySelectorAll('button,input')) ctrl.disabled=false;
    loading=false;
}
function release() {
    if (loading) return;
    letGo(false);
    z=.55; v=0; still=0; contact=false;
    play(true); paint();
}
// This guide belongs to the client: directly place the body with no new solver,
// no simulated time during a grab and no impulse from a screen-space teleport.
function place(level) {
    const water=load();
    const bottom=water.surfaceM-water.depthM+radius;
    z=Math.max(bottom,Math.min(.55,level));
    v=still=0; contact=z===bottom; paint();
}
function letGo(resume,restore=false) {
    if (!hand) return;
    const old=hand;
    hand=null;
    if (grip.hasPointerCapture(old.id)) grip.releasePointerCapture(old.id);
    if (restore) {z=old.z;v=old.v;still=old.still;contact=old.contact;}
    play(resume && old.playing);
    paint();
}
grip.onpointerdown=e=>{
    if (!projection || loading || hand || e.button!==0 || !e.isPrimary) return;
    e.preventDefault(); grip.focus({preventScroll:true});
    grip.setPointerCapture(e.pointerId);
    hand={id:e.pointerId,y:e.clientY,z,v,still,contact,playing:running,scale:projection.pxPerM};
    play(false);place(z);
};
grip.onpointermove=e=>{
    if (hand && e.pointerId===hand.id) place(hand.z+(hand.y-e.clientY)/hand.scale);
};
grip.onpointerup=e=>{if (hand && e.pointerId===hand.id) letGo(true);};
grip.onpointercancel=grip.onlostpointercapture=e=>{
    if (hand && e.pointerId===hand.id) letGo(false,true);
};
window.addEventListener('blur',()=>letGo(false,true));
grip.onkeydown=e=>{
    if (loading || hand || e.altKey || e.ctrlKey || e.metaKey) return;
    const heights={ArrowUp:z+.05,ArrowDown:z-.05,Home:-Infinity,End:Infinity};
    if (Object.hasOwn(heights,e.key)) {
        e.preventDefault(); play(false); place(heights[e.key]);
    } else if (e.key==='Enter' && !e.repeat) release();
};
function tick() {
    const at=load(), old=z;
    if (at.kind!=='column') throw Error('The mooring left the water patch.');
    // Newtons / kilograms = metres per second squared. Body gravity and guide damping are ours.
    v+=(at.forceN[2]/(density*volume)-9.80665-3.1*v)*dt;
    z+=v*dt;
    const floor=at.surfaceM-at.depthM+radius;
    contact=z<=floor;
    if (contact) {z=floor; v=Math.max(v,0);}
    if (old-radius>at.surfaceM && z-radius<=at.surfaceM && v<-.35) {
        if (pool.splash(x,0,Math.min(2,-v*.85))) {impacts++;hitTime=pool.timeS;}
    }
    still=(Math.abs(v)<.005 && Math.abs(z-old)<.0001)?still+1:0;
    pool.step(); ticks++; dirty=true;
}
function paint() {
    if (!pool) return;
    const f=load(),mass=density*volume;
    const weight=mass*9.80665;
    // Compare the vertical water load and weight, not the net force: the guide and
    // bottom stop remain the caller's constraints. The overlay never advances time.
    projection=scene.draw(pool,{x,z,radius,bed: f.surfaceM-f.depthM,hitTime,
        loads:vectors ? {water:f.forceN[2],weight} : null});
    if (projection) {
        const {cx,cy,diameter}=projection;
        Object.assign(grip.style,{left:cx+'px',top:cy+'px',width:diameter+'px',height:diameter+'px'});
        grip.setAttribute('aria-valuemin',Math.round((f.surfaceM-f.depthM+radius)*100));
        grip.setAttribute('aria-valuenow',Math.round(z*100));
    }
    // Quasi-static reaction at the stop, not the impulse of a collision. A
    // hand or a paused free body must not acquire an invented support load.
    const support=contact && !hand && v===0 ? Math.max(0,weight-f.forceN[2]) : 0;
    el('state').textContent=hand?'DRAGGING':running?'LIVE':'PAUSED';
    const movement=f.immersed===0?'Above water':still>22?'At rest':v<-.035?'Falling':v>.035?'Rising':sea==='calm'?'Still water':'Swell';
    const onBed=vectors && support>0 ? `Bed ↑ ${Math.round(support)} N` : 'On the bed';
    el('motion').textContent=hand?'In hand':contact?onBed:movement;
    el('clock').textContent=pool.timeS.toFixed(2)+' s';
    el('value').textContent=density.toLocaleString('en-US')+' kg/m³';
    el('mass').textContent=mass.toFixed(1);
    el('wet').textContent=Math.round(100*f.immersed);
    el('load').textContent=Math.round(f.forceN[2]);
    Object.assign(state,{t:ticks,z,sea,impacts,vectors,weight,support,grip:!!hand,density,mass,fz:f.forceN[2],immersed:f.immersed,
        bed:f.surfaceM-f.depthM,height:f.surfaceM,playing:running,settled:still>22?'yes':'no'});
    dirty=false;
}
function stop(error) {
    play(false); loading=true;state.ready='error';
    el('error').hidden=false;el('error').textContent=String(error);
}
function loop(now) {
    if (loading && state.ready==='error') return;
    try {
        if (running && !document.hidden && !loading) {
            for(let n=timing.due(now);n>0;n--) tick();
        }
        if (dirty && !loading) paint();
        requestAnimationFrame(loop);
    } catch (err) {stop(err);}
}
el('density').oninput=e=>{density=Number(e.target.value);still=0;paint();};
el('play').onclick=()=>{letGo(false);play(!running);paint();};
el('advance').onclick=()=>{letGo(false);play(false);tick();paint();};
el('forces').onclick=()=>{
    vectors=!vectors;
    el('forces').setAttribute('aria-pressed',String(vectors));
    paint();
};
el('drop').onclick=release;
el('reset').onclick=()=>start('calm',true);
el('calm').onclick=()=>{if (sea!=='calm') start('calm');};
el('swell').onclick=()=>{if (sea!=='coast') start('coast');};
el('harbour').onclick=release;
document.addEventListener('keydown',e=>{
    if (loading || e.ctrlKey || e.altKey || e.metaKey) return;
    if (e.key==='Escape') {letGo(false,true);play(false);el('harbour').focus({preventScroll:true});paint();}
    else if (!e.repeat && e.key.toLowerCase()==='f') el('forces').click();
    else if (e.key==='.') el('advance').click();
    else if (!e.repeat && e.key.toLowerCase()==='r') el('reset').click();
    else if (e.target.tagName!=='BUTTON' && e.code==='Space') {e.preventDefault();if(!e.repeat)el('play').click();}
    else if (e.target===el('harbour') && e.key==='Enter' && !e.repeat) release();
});
document.addEventListener('visibilitychange',()=>{if(document.hidden)letGo(false,true);timing.reset();});
new ResizeObserver(()=>{dirty=true;}).observe(el('harbour'));
play(!matchMedia('(prefers-reduced-motion: reduce)').matches);
await start('calm',true);
requestAnimationFrame(loop);
