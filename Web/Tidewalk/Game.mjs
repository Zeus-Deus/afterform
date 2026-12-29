import * as T from 'three';
import { createClock, createExtensions } from './AfterformExtensions.mjs';
import { motionWalks } from './AfterformMotion.mjs';
import { makeRunner } from './Runner.mjs';
import { lake } from './Lake.mjs';

const el=id=>document.getElementById(id);
const canvas=el('scene'), page=document.body, panel=el('panel'), guide=el('guide');
const targets=[1.95,4.35,7.23,10.4,14];
const mode=()=>innerWidth<=810 && innerHeight>530;
const icon='<svg viewBox="0 0 28 20"><path d="M2 9h24l-5 8H7zM8 9l6-7 6 7"/></svg>';
const keys=new Set();
function fail(error){
    page.dataset.ready='error';panel.hidden=false;
    el('title').textContent='Unable to start';
    el('status').textContent='Use a current browser with WebGL 2 and WebAssembly. '+error.message;
    console.error(error);
}

// Local playback only. Decoding and animation happen on-device. No permissions or speech service.
function localVoice(face) {
    let context, audio, at=0, generation=0, paused=false;
    function stop() {
        generation++;
        if(audio) {audio.onended=null;audio.stop();audio.disconnect();audio=null;}
        face.stop();
        el('voice').textContent='Voice clip';
    }
    function open() {
        if(audio) {stop();return;}
        context??=new AudioContext({sampleRate:24000});
        context.resume().catch(()=>{});
        el('audio').click();
    }
    async function play(file) {
        stop();
        const ticket=generation;
        if(!file || file.size>12*1024*1024) throw Error('Choose a clip under 12 MiB.');
        context??=new AudioContext({sampleRate:24000});
        await context.resume();
        const data=await context.decodeAudioData(await file.arrayBuffer());
        if(ticket!==generation) return;
        if(data.duration>30) throw Error('Choose up to 30 seconds of speech.');
        const mono=new Float32Array(data.length);
        for (let ch=0;ch<data.numberOfChannels;ch++){
            const samples=data.getChannelData(ch);
            for(let i=0;i<mono.length;++i) mono[i]+=samples[i]/data.numberOfChannels;
        }
        for(let i=0;i<mono.length;++i)mono[i]=T.MathUtils.clamp(mono[i],-1,1);
        face.speak(mono,data.sampleRate);
        audio=context.createBufferSource(); audio.buffer=data;audio.connect(context.destination);
        audio.onended=()=>{audio.disconnect();audio=null;el('voice').textContent='Voice clip';};
        at=context.currentTime+.03;
        audio.start(at);
        if(paused) await context.suspend();
        el('voice').textContent='Stop clip';
    }
    return {get time(){return audio ? Math.max(0,context.currentTime-at):undefined;},open,play,stop,
        pause(flag){paused=flag;if(context)(paused?context.suspend():context.resume()).catch(()=>{});}};
}

async function start() {
    const renderer=new T.WebGLRenderer({canvas,antialias:true,alpha:false,powerPreference:'high-performance'});
    renderer.shadowMap.enabled=true;
    renderer.shadowMap.type=T.PCFShadowMap;
    renderer.toneMapping=T.ACESFilmicToneMapping;
    renderer.toneMappingExposure=1.04;
    const gl=renderer.getContext(), info=gl.getExtension('WEBGL_debug_renderer_info');
    page.dataset.renderer=gl.getParameter(info?.UNMASKED_RENDERER_WEBGL ?? gl.RENDERER);
    const scene=new T.Scene(),camera=new T.PerspectiveCamera(39,1,.025,320);
    scene.fog=new T.FogExp2(0xc9dddf,.032);
    const loader=new T.TextureLoader();
    const maps=Object.fromEntries(await Promise.all(Object.entries(TIDE_ASSETS.images).map(async ([name,url])=>{
        const map=await loader.loadAsync(url);
        map.colorSpace=T.SRGBColorSpace;
        map.anisotropy=Math.min(4,renderer.capabilities.getMaxAnisotropy());
        return [name,map];
    })));
    const light=new T.DirectionalLight(0xffedce,1.75);
    light.castShadow=true;
    Object.assign(light.shadow.camera,{left:-2.2,right:2.2,top:2.2,bottom:-2.2,near:.1,far:16});
    light.shadow.mapSize.set(1024,1024);light.shadow.normalBias=.018;
    const rim=new T.DirectionalLight(0xffecdf,.96);rim.position.set(-4,1.43,1.3);
    scene.add(new T.HemisphereLight(0xdef0ff,0xdedacc,1.65),light,light.target,rim);
    const [player,bay]=await Promise.all([makeRunner(scene,TIDE_ASSETS,maps),lake(scene,maps,targets)]);
    const voice=localVoice(player.face);
    const clock=createClock(), world=createExtensions();
    let wind=0,age=0;
    if(!world.register({descriptor:{id:'breeze',version:1,capabilities:['guides','materials'],providers:['wind']},
        canAdvance(dt){return dt>0;}, advance(dt){age+=dt;wind=3.2+Math.sin(2.7*age)*4+Math.sin(5.1*age);},
        reset(){wind=age=0;}}))throw Error('Missing wind');
    let x,yaw,speed,score,splashes,landings,peakFoam,paused,finished,pending,view;
    let last=null,noticeUntil=0,wasPaused=false;
    function notice(text,duration=2.3) {el('notice').textContent=text;noticeUntil=clock.timeS+duration;}
    function progress() {
        el('score').textContent=`${score} / ${targets.length}`;
        [...document.querySelectorAll('.boats svg')].forEach((n,i)=>n.classList.toggle('found',i<score));
    }
    function controls(){
        for(const name of ['left','right','splash','camera','voice','gait']) el(name).disabled=paused||finished;
        el('pause').disabled=finished;
        el('pause').textContent=paused?'Resume':'Pause';
        el('camera').textContent=view==='trail'?'Portrait':'Trail';
        panel.hidden=!paused&&!finished;
        el('tag').textContent=finished?'Five boats · all found':'Tidewalk';
        el('title').textContent=finished?'Back to shore':'Paused';
        el('status').textContent=finished?'Every paper boat is safe.':'Press Escape or Resume to continue.';
        el('restart').hidden=!finished;
    }
    function reset(){
        keys.clear();voice.stop();voice.pause(false);world.reset();clock.reset();player.reset();bay.reset();
        yaw=x=speed=score=splashes=landings=peakFoam=0;
        finished=paused=pending=false;last=null;view='trail';
        progress();controls();
        notice('Hold → to walk. Try a splash as you go.',3.7);
        update(clock.dt,0,true);
    }
    function pause(flag) {
        if(finished) return;
        paused=flag;keys.clear();pending=false;last=null;voice.pause(flag);controls();publish();
    }
    function portrait() {
        view=view==='trail'?'portrait':'trail';
        controls();
    }
    function update(dt,id,initial=false) {
        if(finished)return;
        if(!initial && !world.step(dt))throw Error('Wind tick refused');
        const direction=Number(keys.has('ArrowRight')||keys.has('KeyD'))-Number(keys.has('ArrowLeft')||keys.has('KeyA'));
        if(direction)yaw=T.MathUtils.damp(yaw,direction<0?Math.PI:0,10,dt);
        const wanted=direction*Math.max(0,Math.cos(yaw)*direction)*1.44;
        speed=T.MathUtils.damp(speed,wanted,14,dt);
        x=T.MathUtils.clamp(x+speed*dt,0,targets.at(-1));
        const pickup=x>targets[score]-.23;
        if(pickup){
            ++score;progress();notice(`Boat ${score} collected`,1.15);
        }
        const steps=player.step(dt,{distance:x,yaw,wind,splash:pending,pickup,walk:el('gait').value,voiceTime:voice.time});
        landings+=steps.length;
        if(pending) ++splashes;
        if(!initial) peakFoam=bay.advance(dt,id,x,steps,pending);
        pending=false;
        if(score===targets.length){
            finished=true;keys.clear();voice.stop();controls();notice('');
        }
        if(clock.timeS>noticeUntil)el('notice').textContent='';
    }
    function publish() {
        Object.assign(page.dataset,{ready:'yes',score,total:targets.length,distance:x,tick:clock.tick,landings,splashes,
            peakFoam,view,state:finished?'finished':'playing',paused:paused?'yes':'no',speaking:voice.time===undefined?'no':'yes',
            bones:player.bones,...player.peaks});
    }
    function resized(){
        const w=innerWidth,h=innerHeight;
        renderer.setPixelRatio(Math.min(1.7,devicePixelRatio));renderer.setSize(w,h,false);
        camera.aspect=w/h;camera.updateProjectionMatrix();last=null;
    }
    function draw(){
        const head=player.draw();bay.draw(x,score);
        light.target.position.set(0,.82,-x);light.position.set(3.75,5.1,-x-3.8);
        if(view==='portrait'){
            const angle=yaw+(yaw>Math.PI/2?-.2:.2);
            const r=mode()?1.02:.756;
            camera.position.set(head[0]+r*Math.sin(angle),head[1]+.045,head[2]-r*Math.cos(angle));
            camera.lookAt(head[0],head[1]-.038,head[2]);
        }else{
            const r=mode()?4.42:3.34;
            camera.position.set(.9*r,1.27,-x-.64*r);
            camera.lookAt(0,mode()?.77:.84,-x-(mode()?.08:.25));
        }
        renderer.render(scene,camera);publish();
    }
    function frame(ms){
        try{
            if(!paused&&!finished){
                const elapsed=last==null?0:Math.max(0,(ms-last)/1000);
                last=ms;
                clock.advance(elapsed,update);
                draw();
            }
            requestAnimationFrame(frame);
        }catch(e){fail(e);}
    }
    document.querySelector('.boats').innerHTML=icon.repeat(targets.length);
    for (const name of motionWalks) el('gait').add(new Option(name.replace(/([a-z])([A-Z])/g,'$1 $2'),name));
    el('gait').value='Natural';
    el('gait').onchange=()=>el('gait').blur();
    // A pointer click must not make the next Space reactivate the last button.
    // Leave Tab and keyboard activation alone, including the help dialog.
    document.addEventListener('click', e=>{
        const button=e.target.closest('button');
        if(e.detail>0 && button && document.activeElement===button) button.blur();
    },true);
    el('splash').onclick=()=>{pending=true;};
    el('pause').onclick=()=>pause(!paused);
    el('camera').onclick=portrait;
    el('voice').onclick=()=>voice.open();
    el('audio').onchange=async e=>{
        const file=e.target.files[0];e.target.value='';
        if (!file) return;
        try {await voice.play(file);if(view!=='portrait')portrait();}
        catch {notice('Choose a readable speech clip under 12 MiB and 30 seconds.',5);}
    };
    el('help').onclick=()=>{wasPaused=paused;pause(true);guide.showModal();};
    el('close').onclick=()=>guide.close();
    guide.onclose=()=>pause(wasPaused);
    for(const [name,code] of [['left','ArrowLeft'],['right','ArrowRight']]){
        const button=el(name);
        button.onpointerdown=e=>{button.setPointerCapture(e.pointerId);keys.add(code);};
        button.onlostpointercapture=button.onpointercancel=button.onpointerup=()=>keys.delete(code);
    }
    window.addEventListener('keydown',e=>{
        if(guide.open || e.altKey || e.ctrlKey || e.metaKey)return;
        if(e.code==='Escape'&&!e.repeat){pause(!paused);return;}
        if(paused||finished||e.target===el('gait'))return;
        if(['ArrowRight','ArrowLeft','KeyD','KeyA'].includes(e.code)){keys.add(e.code);e.preventDefault();}
        if(e.code==='Space'&&!e.repeat && e.target.tagName!=='BUTTON'){pending=true;e.preventDefault();}
        if(e.code==='KeyV'&&!e.repeat)portrait();
    });
    window.addEventListener('keyup',e=>keys.delete(e.code));
    window.addEventListener('blur',()=>keys.clear());
    document.addEventListener('visibilitychange',()=>{if(document.hidden)pause(true);});
    window.addEventListener('resize',()=>{resized();if(paused||finished)draw();});
    canvas.addEventListener('webglcontextlost',e=>{e.preventDefault();pause(true);notice('Graphics paused. Resume when the display returns.',4);});
    canvas.addEventListener('webglcontextrestored',()=>{draw();});
    el('restart').onclick=()=>{reset();draw();};
    resized();reset();draw();document.querySelector('footer').hidden=false;
    requestAnimationFrame(frame);
}
start().catch(fail);
