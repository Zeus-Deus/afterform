const el=id=>document.getElementById(id);
const deck=drawCove(el('scene'), el('cargo'));
const dt=frameClock();
const body=document.body;
const status=s=>{el('feedback').textContent=s};
const round=(v,k=2)=>Number(v.toFixed(k));
const methods={off:'No local disturbances. The base water still moves in Swell.',rings:'Travelling ripples from each splash.',grid:'A local 81 × 81 grid carries the wash.'};
const signals=['step','time_s','source','wake','rail_m','heave_m','angle_rad','left_force_N','right_force_N','weight_N','net_moment_Nm'];
const log=new Array(1800);
let world,boat,playing=false,provider='basin',goal=0,choice=null,drag=null,valid=false,stamp=0,painted=false;
const notes={basin:'A level surface, three metres deep.',swell:'Two travelling waves with different speeds.'};
function toggle(ids,k) {for(const id of ids) el(id).setAttribute('aria-pressed',String(id===k))}
function fail(e){
    valid=false;playing=false;body.dataset.ready='failed';
    el('error').hidden=false;el('error').textContent='The ferry stopped. Open the saved file in a current browser with WebAssembly enabled.';
    for (const b of document.querySelectorAll('button,input'))b.disabled=true;
    console.error(e);
}
function display(){
    if(!valid)return;
    const s=boat.read(),deg=180*s.angle/Math.PI;
    const [l,r]=s.points.map(p=>p.upN);
    Object.assign(body.dataset,{tick:s.tick,running:playing,sea:provider,method:world.wakes,active:world.active,goal,offset:s.offset,angle:s.angle,left:l,right:r});
    el('waterName').textContent=provider==='basin'?'Still water':'Swell';
    el('clock').textContent=s.timeS.toFixed(2)+' s';el('stepCount').textContent='Step '+s.tick;
    el('liftL').textContent=(l/1000).toFixed(2)+' kN';el('liftR').textContent=(r/1000).toFixed(2)+' kN';
    el('barL').style.width=Math.min(100,Math.max(0,l/s.weightN*100))+'%';
    el('barR').style.width=Math.min(100,Math.max(0,r/s.weightN*100))+'%';
    el('angle').textContent=Math.abs(deg).toFixed(2)+'°';el('side').textContent=Math.abs(deg)<.005?'Level':deg>0?'Right down':'Left down';
    el('activity').textContent=world.wakes==='off'?'Off':world.active?'Moving':'Quiet';
    const value=goal===0?'Centred':Math.round(Math.abs(goal)*100)+' cm '+(goal<0?'left':'right');
    el('offset').textContent=value;el('rail').value=String(Math.round(goal*100));
    el('cargo').setAttribute('aria-valuenow',el('rail').value);el('cargo').setAttribute('aria-valuetext',value);el('rail').setAttribute('aria-valuetext',value);
    toggle(['left','middle','right'],goal===0?'middle':goal===1?'right':goal===-1?'left':null);
    el('railNote').textContent=!playing&&Math.abs(goal-s.offset)>.01?'Target set. Play or step to move 92 kg.':'92 kg on a two-metre rail.';
    el('playLabel').textContent=playing?'Pause':'Play';el('transportIcon').setAttribute('d',playing?'M3 2H7V16H3ZM11 2H15V16H11Z':'M4 2L15.5 9 4 16Z');
    el('saveData').disabled=!s.tick;el('clear').disabled=!world.active;el('wash').disabled=world.wakes==='off';
    el('scene').style.cursor=world.wakes==='off'?'default':'crosshair';
    deck.paint(world,s,goal);
}
function syncChoice(){
    toggle(Object.keys(methods),world.wakes);toggle(['basin','swell'],provider);
    el('methodNote').textContent=methods[world.wakes];el('seaNote').textContent=notes[provider];
    el('confirm').hidden=choice===null;
    if(choice)el('discardText').textContent=`Switching to ${choice==='off'?'Off':choice==='grid'?'Grid':'Rings'} will clear the current wake.`;
}
function running(on){
    playing=on;dt.reset();display();
    if(on&&!painted){painted=true;requestAnimationFrame(frame)}
}
function tick(){
    if(!boat.tick()){running(false);status('Missing water sample. Retry to advance the same step.');return false}
    const s=boat.read();
    log[(s.tick-1)%log.length]=[s.tick,s.timeS,provider,world.wakes,s.offset,s.heave,s.angle,s.points[0].upN,s.points[1].upN,s.weightN,s.momentNm];
    return true;
}
function frame(now){
    painted=false;if(!playing||!valid)return;
    try{
        const count=dt.due(now);
        for(let i=0;i<count;i++)if(!tick())return;
        if(count)display();
        if(playing){painted=true;requestAnimationFrame(frame)}
    }catch(e){fail(e)}
}
function release(){
    if(!drag)return;
    const id=drag.id;drag=null;el('cargo').classList.remove('drag');
    if(el('cargo').hasPointerCapture(id))el('cargo').releasePointerCapture(id);
}
async function start(animate=false){
    const id=++stamp;playing=false;dt.reset();release();valid=false;body.dataset.ready='loading';
    const w=await newSea(createKeel);if(id!==stamp)return;
    world=w;boat=makeTender(world);choice=null;provider='basin';goal=0;log.fill(undefined);
    valid=true;syncChoice();running(animate);status('Tap the water to make a ripple.');body.dataset.ready='yes';
}
function cargo(x){if(!valid)return;goal=round(Math.min(1,Math.max(-1,x)));boat.setCargo(goal);display()}
function source(k){
    if(!valid)return;
    if(boat.use(k==='basin'?basin:swell)){
        provider=k;syncChoice();display();status(playing?'Changed the water without restarting.':'Play or step to see the response.');
    } else status('No coverage. Previous water retained.');
}
function change(method,discard=false){
    if(!valid)return;
    if(world.setWakes(method,{discard})){
        choice=null;status(method==='off'?'Paddle disabled. Buoyancy is still on.':'Tap the water to make a ripple.');
    }else choice=method;
    syncChoice();display();
}
function paddle(x){
    if(!valid||x===null||world.wakes==='off')return;
    if(!boat.splash(x)){status('Tap closer to the floats.');return}
    status(playing?'Watch the lift on each float.':'Wash applied. Play or step to follow it.');display();
}
for(const method of Object.keys(methods))el(method).onclick=()=>change(method);
for(const id of ['swell','basin'])el(id).onclick=()=>source(id);
for(const [id,n] of [['left',-1],['middle',0],['right',1]])el(id).onclick=()=>cargo(n);
el('rail').oninput=e=>cargo(Number(e.currentTarget.value)/100);
el('play').onclick=()=>{if(valid)running(!playing)};
el('step').onclick=()=>{if(valid){running(false);tick();display()}};
el('reset').onclick=()=>start().catch(fail);
el('wash').onclick=()=>paddle(1.1);
el('clear').onclick=()=>{if(valid){world.clear();choice=null;syncChoice();status('Local wake cleared.');display()}};
el('discard').onclick=()=>{if(choice){const id=choice;change(id,true);el(id).focus()}};
el('keep').onclick=()=>{choice=null;syncChoice();el(world.wakes).focus();status('Current method retained.')};
el('scene').onclick=e=>paddle(deck.waterAt(e.clientX,e.clientY));
el('cargo').onpointerdown=e=>{
    if(!valid||e.button!==0||drag||!e.isPrimary)return;
    e.preventDefault();e.currentTarget.setPointerCapture(e.pointerId);
    drag={id:e.pointerId,offset:deck.targetAt(e.clientX,e.clientY)-boat.offset,original:goal};
    e.currentTarget.classList.add('drag');
};
function move(e){if(drag&&drag.id===e.pointerId)cargo(deck.targetAt(e.clientX,e.clientY)-drag.offset)}
el('cargo').onpointermove=move;
el('cargo').onpointerup=e=>{if(drag?.id===e.pointerId){move(e);release()}};
el('cargo').onpointercancel=e=>{if(drag?.id===e.pointerId){const was=drag.original;release();cargo(was)}};
el('cargo').onlostpointercapture=e=>{if(drag?.id===e.pointerId)release()};
window.addEventListener('keydown',e=>{
    if(!valid||e.altKey||e.ctrlKey||e.metaKey)return;
    if(e.key==='Escape'){
        if(drag){const was=drag.original;release();cargo(was)}
        if(choice){choice=null;syncChoice();el(world.wakes).focus()}
        running(false);return;
    }
    if(e.target.closest('button,input,summary'))return;
    const steps={ArrowLeft:goal-.05,ArrowRight:goal+.05,ArrowUp:goal+.05,ArrowDown:goal-.05,Home:-1,End:1};
    if(Object.hasOwn(steps,e.key)){e.preventDefault();cargo(steps[e.key])}
    if(e.code==='Space'){e.preventDefault();if(!e.repeat)running(!playing)}
});
document.addEventListener('visibilitychange',()=>{if(document.hidden){release();dt.reset()}});
window.addEventListener('blur',release);
new ResizeObserver(()=>{release();display()}).observe(el('stage'));
function save(name,text,mime){
    const url=URL.createObjectURL(new Blob([text],{type:mime}));
    const a=document.createElement('a');a.download=name;a.href=url;document.body.appendChild(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),4000);
}
function getPart(name){
    const script=document.querySelector('script[type="module"]').textContent;
    return script.split('// START:'+name+'\n')[1].split('// END:'+name)[0];
}
el('saveModule').onclick=()=>save('AfterformKeel.mjs',getPart('Water'),'text/javascript');
el('saveTender').onclick=()=>save('Tender.mjs',getPart('Tender'),'text/javascript');
el('saveData').onclick=()=>{
    if(!valid)return;
    const n=boat.read().tick,rows=[signals];
    for(let i=Math.max(0,n-log.length);i<n;i++)rows.push(log[i%log.length]);
    save('Keel.csv',rows.map(r=>r.join(',')).join('\n')+'\n','text/csv');
};
start(!matchMedia('(prefers-reduced-motion: reduce)').matches).catch(fail);
