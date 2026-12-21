const $ = id=>document.getElementById(id);
const clamp=(v,a,b)=>Math.max(a,Math.min(v,b));
const fail=err=>{ $('error').hidden=false; $('error').textContent='The water station stopped. '+String(err); };
window.addEventListener('error',e=>fail(e.message));

// Keep A–B and its horizontal metre scale fixed. Fit the vertical span within
// the sampled patch while keeping the float in frame even on short screens.
const mapWidth=9.2;
const span=({width,height})=>[mapWidth,clamp(mapWidth*height/width,2.4,9.25)];

// Shallows owns coverage (piecewise constant depth, 1 mm wet threshold). The
// 9.6 m wake grid has nodes on both edges, not cell centres. Mask a display
// copy before filtering and check coverage again at the destination; never
// write into the solver or infer water from a displaced level or wet sand.
const wetDepth=.001;
function snapshot(e,waves){
    const w=e.width(),h=e.height(),n=e.side(),addr=e.pixels(),ripples=e.ripples();
    if(!addr||!ripples)throw Error('No simulation snapshot');
    const pixels=new Float32Array(e.memory.buffer,addr,w*h*4);
    waves.set(new Float32Array(e.memory.buffer,ripples,n*n*3));
    let peak=0;
    // The last wake row is at y=+4.8, the excluded upper face of the shore.
    waves.fill(0,3*n*(n-1));
    for(let j=0,k=0;j<n-1;j++){
        const row=Math.floor(j*h/(n-1))*w;
        for(let i=0;i<n;i++,k+=3){
            const cell=row+Math.floor(i*w/(2*(n-1)));
            if(pixels[4*cell+1]<wetDepth)waves[k]=waves[k+1]=waves[k+2]=0;
            else peak=Math.max(peak,Math.abs(waves[k]));
        }
    }
    return {w,h,n,pixels,waves,peak,seconds:e.seconds(),heave:e.buoy()};
}

function surface(canvas){
    const gl=canvas.getContext('webgl2',{alpha:false,antialias:false,preserveDrawingBuffer:false});
    if(!gl || !gl.getExtension('OES_texture_float_linear'))return null;
    function shader(which,src){
        const s=gl.createShader(which); gl.shaderSource(s,src);gl.compileShader(s);
        if(!gl.getShaderParameter(s,gl.COMPILE_STATUS))throw Error(gl.getShaderInfoLog(s));
        return s;
    }
    const program=gl.createProgram();
    const points=`#version 300 es
    out vec2 uv;
    void main(){ uv=vec2((gl_VertexID<<1)&2,gl_VertexID&2); gl_Position=vec4(2.*uv-1.,0.,1.); }`;
    gl.attachShader(program,shader(gl.VERTEX_SHADER,points));
    gl.attachShader(program,shader(gl.FRAGMENT_SHADER,surfaceSource));
    gl.linkProgram(program);
    if(!gl.getProgramParameter(program,gl.LINK_STATUS))throw Error(gl.getProgramInfoLog(program));
    gl.useProgram(program);
    const uniforms={};
    for (const n of ['diagnostic','seconds','extent','markerScale','rough','heave'])uniforms[n]=gl.getUniformLocation(program,n);
    let unit=0;
    function texture(name, wrap=gl.CLAMP_TO_EDGE){
        const id=gl.createTexture();gl.activeTexture(gl.TEXTURE0+unit);gl.bindTexture(gl.TEXTURE_2D,id);
        gl.uniform1i(gl.getUniformLocation(program,name),unit++);
        for(const parm of [gl.TEXTURE_WRAP_S,gl.TEXTURE_WRAP_T])gl.texParameteri(gl.TEXTURE_2D,parm,wrap);
        for(const parm of [gl.TEXTURE_MAG_FILTER,gl.TEXTURE_MIN_FILTER])gl.texParameteri(gl.TEXTURE_2D,parm,gl.LINEAR);
        return id;
    }
    const sea=texture('coast'),wake=texture('ripple');texture('grain',gl.REPEAT);
    let seed=90327, w=-1;
    const noise=new Uint8Array(256*256*4);
    for(let i=0;i<noise.length;i++) {seed=(Math.imul(seed,1664525)+1013904223)>>>0;noise[i]=seed>>>24;}
    gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,256,256,0,gl.RGBA,gl.UNSIGNED_BYTE,noise);
    const draw=(m,extent,field)=>{
        const fresh=w!==m.w;
        w=m.w;
        gl.viewport(0,0,canvas.width,canvas.height);
        gl.activeTexture(gl.TEXTURE0);gl.bindTexture(gl.TEXTURE_2D,sea);
        if(fresh)gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA32F,m.w,m.h,0,gl.RGBA,gl.FLOAT,m.pixels);
        else gl.texSubImage2D(gl.TEXTURE_2D,0,0,0,m.w,m.h,gl.RGBA,gl.FLOAT,m.pixels);
        gl.activeTexture(gl.TEXTURE1);gl.bindTexture(gl.TEXTURE_2D,wake);
        if(fresh)gl.texImage2D(gl.TEXTURE_2D,0,gl.RGB32F,m.n,m.n,0,gl.RGB,gl.FLOAT,m.waves);
        else gl.texSubImage2D(gl.TEXTURE_2D,0,0,0,m.n,m.n,gl.RGB,gl.FLOAT,m.waves);
        gl.uniform1i(uniforms.diagnostic,field?1:0);
        for(const name of ['seconds','rough','heave'])gl.uniform1f(uniforms[name],m[name]);
        const ratio=canvas.width*extent[1]/(canvas.height*extent[0]);
        gl.uniform2f(uniforms.markerScale,Math.max(1,ratio),Math.max(1,1/ratio));
        gl.uniform2fv(uniforms.extent,extent);gl.drawArrays(gl.TRIANGLES,0,3);
    };
    return {draw,name:'WebGL 2'};
}

// A CPU-only plotting path for machines without float textures. This does not change the simulation.
function plotRenderer(canvas){
    const ctx=canvas.getContext('2d',{alpha:false});
    const temp=document.createElement('canvas'), b=temp.getContext('2d',{alpha:false});
    temp.width=320;temp.height=320;const image=b.createImageData(320,320);
    function draw(m,[W,H],field){
        for(let v=0,k=0;v<320;v++)for(let u=0;u<320;u++){
            const x=((u+.5)/320-.5)*W, y=((v+.5)/320-.5)*H;
            const j=4*(Math.floor((y+4.8)/9.6*m.h)*m.w+Math.floor((x+4.8)/19.2*m.w));
            const l=3*(Math.round((y+4.8)/9.6*(m.n-1))*m.n+Math.round((x+4.8)/9.6*(m.n-1)));
            const d=m.pixels[j+1],wet=m.pixels[j+2],w=d>=wetDepth;
            const z=m.pixels[j]+(w?m.waves[l]*.01:0);
            const air=w?clamp(2.15*m.pixels[j+3]+.82*m.waves[l+2],0,1):0;
            const h=field?clamp(.65-z*3.4,0,1):Math.min(1,d*1.14-z*.51);
            const light=Math.max(.0,1-h);
            const i=image.data;
            i[k++]=(w?11+(field?25:174)*light*light:232-75*wet)+135*air;
            i[k++]=(w?94+110*light:211-66*wet)+120*air;
            i[k++]=(w?114+71*light:174-59*wet)+106*air;i[k++]=255;
        }
        b.putImageData(image,0,0);ctx.drawImage(temp,0,0,canvas.width,canvas.height);
        ctx.beginPath();ctx.arc((.5+1.35/W)*canvas.width,(.5-.85/H)*canvas.height,
            .125*Math.min(canvas.width/W,canvas.height/H),0,2*Math.PI);
        ctx.fillStyle='#ff7525';ctx.fill();ctx.strokeStyle='#fff0c1';ctx.lineWidth=2;ctx.stroke();
    }
    return {draw,name:'Canvas 2D'};
}

function section(canvas,m){
    const cw=canvas.clientWidth,ch=canvas.clientHeight,scale=Math.min(devicePixelRatio,2);
    if(canvas.width!==Math.round(cw*scale) || canvas.height!==Math.round(ch*scale)){
        canvas.width=Math.max(1,Math.round(cw*scale)); canvas.height=Math.max(1,Math.round(ch*scale));
    }
    const c=canvas.getContext('2d');c.setTransform(scale,0,0,scale,0,0);c.clearRect(0,0,cw,ch);
    const x0=38,x1=cw-12, px=x=>x0+(.5+x/mapWidth)*(x1-x0), py=y=>7+(.59-y)*(ch-25)/1.53;
    c.font='11px "Liberation Mono",monospace';c.lineWidth=1;c.textAlign='right';c.fillStyle='#566c6b';
    for(const level of [.5,0,-.5]){
        let y=py(level);c.beginPath();c.moveTo(x0,y);c.lineTo(x1,y);c.strokeStyle=level===0?'#acbfbb':'#d7ded6';c.stroke();
        c.fillText(level===0?'0 m':level.toFixed(1),x0-7,y+3);
    }
    // At y=0 the even shore grid straddles A–B; the odd wake grid has a node on it.
    const row=m.w*(m.h>>1);
    const centre=k=>.5*(m.pixels[k]+m.pixels[k-4*m.w]);
    const curve=(x,channel)=>{
        const u=(x+4.8)*m.w/19.2-.5, a=Math.floor(u),f=u-a, k=(row+a)*4+channel;
        return centre(k)*(1-f)+centre(k+4)*f;
    };
    const lifted=x=>{
        const u=(x+4.8)*(m.n-1)/9.6, a=Math.floor(u), f=u-a, i=3*((m.n>>1)*m.n+a);
        return .01*(m.waves[i]*(1-f)+m.waves[i+3]*f);
    };
    const bed=[],top=[];
    for(let i=0;i<=260;i++){
        const x=mapWidth*(i/260-.5),depth=curve(x,1),base=curve(x,0);
        bed.push([px(x),py(base-depth)]);
        const cell=row+Math.floor((x+4.8)*m.w/19.2);
        if(m.pixels[4*cell+1]>=wetDepth)top.push([px(x),py(base+lifted(x))]);
    }
    function drawLine(points,line,fill){
        if(!points.length)return;
        c.beginPath(); points.forEach(([x,y],i)=>{if(!i)c.moveTo(x,y);else c.lineTo(x,y);});
        c.strokeStyle=line; c.lineWidth=1.6;c.stroke();c.lineTo(x1,ch-17);c.lineTo(points[0][0],ch-17);c.closePath();c.fillStyle=fill;c.fill();
    }
    drawLine(top,'#07716c','#b2dad5cc');drawLine(bed,'#9b815b','#e6dac1');
    c.textAlign='center';c.fillStyle='#526765';
    for(const i of [-4,-2,0,2,4])c.fillText(i+' m',px(i),ch-3);
}

async function run(){
    const e=await openStation(binary), body=document.body;
    const play=$('play'), quality=$('profile'), scenario=$('scenario');
    let canvas=$('ocean'),render=null;
    function fallback(){
        // A canvas that has acquired WebGL cannot switch context types in place.
        const alt=canvas.cloneNode(false);
        render=plotRenderer(alt);
        canvas.replaceWith(alt);canvas=alt;
    }
    if(location.hash!=='#canvas'){
        try{render=surface(canvas);}catch(err){console.warn('Switching to the CPU plot',err);}
    }
    if(!render)fallback();
    else canvas.addEventListener('webglcontextlost',()=>{
        const focused=document.activeElement===canvas;
        transport(false);release();
        fallback();bindPointer();
        if(focused)canvas.focus({preventScroll:true});
        $('prompt').textContent='Paused · switched to Canvas 2D';
        details();show();
    },{once:true});
    const timing=frameClock();
    let field=false,playing=false,frame=0,drops=0,dirty=true,activePointer=null,workScale=1,avgFrame=16;
    const text=(n,d=1)=>n.toFixed(d).replace(/^-0(?=\.0+$)/,'0');
    function transport(on){
        playing=on;play.setAttribute('aria-pressed',String(on));play.title=on?'Pause (space)':'Play (space)';
        body.dataset.playing=String(on);timing.reset();
    }
    let waves;
    function details(){
        body.dataset.renderer=render.name;
        $('details').textContent=`${e.width()} × ${e.height()} shore  /  ${e.side()} × ${e.side()} wakes  /  60 Hz  ·  ${render.name}`;
    }
    function reset(){
        if(!e.start(quality.selectedIndex,scenario.value==='coast'?1:0))throw Error('Station configuration rejected');
        waves=new Float32Array(e.side()*e.side()*3);
        release();frame=0;drops=0;timing.reset();dirty=true;
        body.dataset.profile=quality.value;body.dataset.mode=scenario.value;
        details();show();
    }
    function show(){
        const rect=canvas.getBoundingClientRect(),cssW=rect.width,cssH=rect.height;
        if(!cssW || !cssH)return;
        const scale=Math.min(devicePixelRatio||1,[1,1.35,1.7][quality.selectedIndex],Math.sqrt(2350000/(cssW*cssH)))*workScale;
        const width=Math.max(1,Math.round(cssW*scale)),height=Math.max(1,Math.round(cssH*scale));
        if(canvas.width!==width||canvas.height!==height){canvas.width=width;canvas.height=height;}
        const m=snapshot(e,waves);
        m.rough=scenario.value==='coast'?1:0;
        render.draw(m,span(rect),field);
        section($('profilePlot'),m); $('metre').style.width=(cssW/mapWidth)+'px';
        $('clock').textContent=text(m.seconds,2)+' s';$('front').textContent=text(e.front(),2)+' m';
        $('marker').textContent=text(100*m.heave)+' cm';$('peak').textContent=text(m.peak)+' cm';
        $('tag').textContent=field?'02  /  ELEVATION':'01  /  COAST';
        // Keep data-peak as raw solver telemetry for native comparisons.
        Object.assign(body.dataset,{step:frame,impacts:drops,peak:e.peak(),buoy:e.buoy(),view:field?'field':'coast'});
        dirty=false;
    }
    function advance(n){if(!e.step(n))throw Error('Invalid physical step');frame+=n;dirty=true;}
    function loop(now){
        if(playing&&!document.hidden){
            const n=timing.due(now),interval=timing.intervalMS;
            if(interval>0 && frame>8){
                avgFrame=avgFrame*.965+interval*.035;
                if(avgFrame>52 && workScale>.56){workScale=Math.max(.55,workScale*.82);avgFrame=23;dirty=true;}
            }
            if(n)advance(n);
        }
        if(dirty)show();
        requestAnimationFrame(loop);
    }
    function impact(x,y,strength){
        if(e.splash(x,y,strength)){
            drops++;$('prompt').textContent=playing?'Tap or drag across the water':'Step or play to see the wave';
        }else $('prompt').textContent='Try a point in the water';
        dirty=true;show();
    }
    function pointer(ev,first){
        const r=canvas.getBoundingClientRect();const u=(ev.clientX-r.left)/r.width-.5, v=(ev.clientY-r.top)/r.height-.5;
        const [W,H]=span(r);
        if(!(Math.abs(u)<=.5&&Math.abs(v)<=.5)){e.lift();return;}
        if(first)impact(u*W,v*H,1.7);
        // Sample the position only. The physical clock determines how much motion to apply.
        e.drag(u*W,v*H);
    }
    function release(ev){
        if(ev && ev.pointerId!==activePointer)return;
        const id=activePointer;activePointer=null;e.lift();
        if(id!==null&&canvas.hasPointerCapture(id))canvas.releasePointerCapture(id);
    }
    function bindPointer(){
        canvas.onpointerdown=ev=>{
            if(ev.button!==0||!ev.isPrimary||activePointer!==null)return;
            // A click on an already focused canvas otherwise retains the keyboard ring.
            if(canvas.matches(':focus-visible'))canvas.blur();
            canvas.setPointerCapture(ev.pointerId);activePointer=ev.pointerId;pointer(ev,true);
        };
        canvas.onpointermove=ev=>{if(ev.pointerId===activePointer)pointer(ev,false);};
        canvas.onpointerup=canvas.onlostpointercapture=canvas.onpointercancel=release;
    }
    bindPointer();
    window.addEventListener('blur',()=>release());
    play.onclick=()=>{transport(!playing);$('prompt').textContent='Tap or drag across the water';};
    $('next').onclick=()=>{transport(false);advance(1);show();};
    $('data').onclick=()=>{field=!field;$('data').setAttribute('aria-pressed',String(field));$('data').querySelector('span').textContent=field?'Coast view':'Field view';show();};
    $('reset').onclick=quality.onchange=scenario.onchange=()=>{workScale=1;avgFrame=16;$('prompt').textContent='Tap or drag across the water';reset();};
    document.addEventListener('keydown',ev=>{
        if(ev.ctrlKey||ev.altKey||ev.metaKey||ev.target.tagName==='SELECT')return;
        if(ev.key==='Escape'){transport(false);canvas.focus({preventScroll:true});}
        // Space belongs to a focused native button; elsewhere it is the play shortcut.
        else if(ev.code==='Space' && ev.target.tagName!=='BUTTON'){ev.preventDefault();if(!ev.repeat)play.click();}
        else if(ev.key==='.')$('next').click();
        else if(ev.key.toLowerCase()==='r'&&!ev.repeat)$('reset').click();
        else if(ev.key.toLowerCase()==='d')$('data').click();
        else if(ev.key==='Enter'&&ev.target===canvas)impact(.6,0,1.65);
    });
    new ResizeObserver(()=>{dirty=true;}).observe(canvas.parentElement);
    document.addEventListener('visibilitychange',()=>{release();timing.reset();});
    transport(!matchMedia('(prefers-reduced-motion: reduce)').matches);reset();requestAnimationFrame(loop);
}
run().catch(fail);
