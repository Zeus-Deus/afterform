import * as T from 'three';
import { createEnvironment } from './AfterformEnvironment.mjs';

const side=81,span=4.8, level=.061;
// RGBA32F linear filtering is optional in WebGL 2. Interpolate the simulation explicitly on every GPU.
const waterLookup=`
vec4 readWater(sampler2D patchTex,vec2 coord) {
    vec2 gridPos=clamp(coord*81.-.5,0.,80.);
    vec2 uv0=(floor(gridPos)+.5)/81., f=fract(gridPos);
    vec2 dx=vec2(1./81.,0.);
    return mix(mix(texture2D(patchTex,uv0),texture2D(patchTex,uv0+dx),f.x),
               mix(texture2D(patchTex,uv0+dx.yx),texture2D(patchTex,uv0+dx+dx.yx),f.x),f.y);
}`;
const vertex=waterLookup+`
varying vec3 vWorld;
varying vec2 patchUV;
uniform sampler2D wakeMap;
uniform float centerX;
void main(){
    vec3 p=(modelMatrix*vec4(position,1.)).xyz;
    patchUV=vec2(.5)+vec2(-p.z-centerX,p.x)/4.86;
    float fade=smoothstep(.0,.06,.5-max(abs(patchUV.x-.5),abs(patchUV.y-.5)));
    p.y+=fade*(readWater(wakeMap,patchUV).r-.061);
    vWorld=p;
    gl_Position=projectionMatrix*viewMatrix*vec4(p,1.);
}`;
const fragment=waterLookup+`
varying vec3 vWorld;
varying vec2 patchUV;
uniform float time;
uniform float centerX;
uniform sampler2D wakeMap;
uniform sampler2D skyMap;
float hash(vec2 p){ vec3 p3=fract(p.xyx*.1031);p3+=dot(p3,p3.yzx+33.33);return fract((p3.x+p3.y)*p3.z); }
float noise(vec2 p){vec2 b=floor(p),f=fract(p); f=f*f*(3.-2.*f);return mix(mix(hash(b),hash(b+vec2(1,0)),f.x),mix(hash(b+vec2(0,1)),hash(b+1.),f.x),f.y);}
float chop(vec2 p){
    float t=time*.52;
    return noise(p*vec2(9.,3.)+t)+.58*noise(p*vec2(23.,10.)-vec2(t*1.2,-t))+.25*noise(p*vec2(60.,27.)+1.6*t);
}
void main(){
    vec2 p=vWorld.xz;
    vec3 V=normalize(cameraPosition-vWorld);
    float dist=length(cameraPosition-vWorld);
    float rim=1.-smoothstep(.2,.48,max(abs(patchUV.x-.5),abs(patchUV.y-.5)));
    vec4 field=readWater(wakeMap,patchUV);
    float h=chop(p);
    float fine=1.-smoothstep(4.,24.,dist);
    vec2 gradient=vec2(chop(p+vec2(.012,0.))-h,chop(p+vec2(0.,.012))-h)*mix(.17,.30,fine);
    gradient+=vec2(field.b,-field.g)*rim*1.8;
    vec3 n=normalize(vec3(gradient.x,1.,gradient.y));
    vec3 r=reflect(-V,n);
    vec2 uv=vec2(atan(r.z,r.x)*.15915494+.5,asin(clamp(r.y,-1.,1.))*.31830989+.5);
    vec3 sky=texture2D(skyMap,uv).rgb;
    float edge=clamp(1.-dot(n,V),0.,1.);
    float f=.18+.69*pow(edge,3.);
    vec2 bed=p+gradient*.12;
    float sand=noise(bed*4.)+.36*noise(bed*13.)+.18*noise(bed*80.);
    float sun=pow(max(0.,dot(n,normalize(vec3(0.06,1.,.04)))),240.);
    vec3 base=mix(vec3(.026,.20,.205),vec3(.14,.37,.31),sand*.78);
    base+=sun*vec3(.046,.032,.011)*fine;
    base*=1.-.6*exp(-dot(vec2(p.x*1.7,(p.y+centerX)*2.5),vec2(p.x*1.7,(p.y+centerX)*2.5)));
    vec3 water=mix(base,sky*1.12,f);
    water+=vec3(.85,.68,.39)*pow(max(0.,dot(r,normalize(vec3(-.84,.32,.43)))),550.);
    float air=field.a*rim;
    float bubble=noise(p*148.+time*.32)+.41*noise(p*36.+time*.53);
    float foam=smoothstep(.04,.40,air)*smoothstep(.42,.89,bubble+air*.3);
    water=mix(water,vec3(.91,.97,.94),foam);
    water=mix(water,vec3(.53,.69,.72),smoothstep(11.,110.,dist)*.55);
    gl_FragColor=vec4(water,1.);
    #include <tonemapping_fragment>
    #include <colorspace_fragment>
}`;

function paperBoat(i) {
    const g=new T.Group();
    const colors=[0xff8238,0xffcb55,0xf75839,0xffaa38,0xed6944];
    const paper=new T.MeshStandardMaterial({color:colors[i],side:T.DoubleSide,roughness:.88});
    const light=new T.MeshStandardMaterial({color:0xfff0c2,side:T.DoubleSide,roughness:.82});
    const tri=(a,b,c,material)=>{
        const geom=new T.BufferGeometry();
        geom.setAttribute('position',new T.Float32BufferAttribute([...a,...b,...c],3));
        geom.computeVertexNormals();g.add(new T.Mesh(geom,material));
    };
    for (const s of [-1,1]) {
        const a=[0,.16,-.31*s],b=[.102*s,0,-.13*s],c=[.102*s,0,.13*s],d=[0,.16,.31*s];
        tri(a,b,c,paper);tri(c,d,a,paper);
        tri([0,.058,-.15*s],[.064*s,.058,0],[0,.32,0],light);
        tri([0,.058,.15*s],[.064*s,.058,0],[0,.32,0],light);
        tri(a,[0,.12,0],b,light);
    }
    g.scale.setScalar(.73);
    return g;
}

function pier(scene) {
    // Sections in the middle distance make travel visible against the panorama.
    const wood=new T.MeshStandardMaterial({color:0x72594a,roughness:.88});
    const stone=new T.MeshStandardMaterial({color:0xc5ac88,roughness:.92});
    const marker=new T.MeshStandardMaterial({color:0xfdd39b});
    const unit=new T.BoxGeometry();
    function beam(x,y,z,w,h,d,m) {
        const part=new T.Mesh(unit,m);
        part.scale.set(w,h,d);part.position.set(x,y,z);scene.add(part);
    }
    const pile=new T.CylinderGeometry(.113,.14,1.6,14);
    for(let i=0;i<12;i++){
        const x=-5.4-.2*Math.cos(i),z=5-i*2.7;
        const p=new T.Mesh(pile,wood);p.position.set(x,.12,z);p.rotation.z=Math.sin(i)*.055;scene.add(p);
        const band=new T.Mesh(new T.CylinderGeometry(.12,.124,.125,14),marker);
        band.position.set(x-.63*Math.sin(p.rotation.z),.74,z);scene.add(band);
        if(i>0) {
            const rope=new T.CatmullRomCurve3([new T.Vector3(x,.66,z),new T.Vector3(-5.3,.39,z+1.35),
                new T.Vector3(-5.4-.2*Math.cos(i-1),.66,z+2.7)]);
            scene.add(new T.Mesh(new T.TubeGeometry(rope,16,.014,5,false),stone));
        }
    }
    beam(-15,.31,-7,11,.22,1.6,wood);
    for(let i=0;i<6;i++)beam(-10-i*2,.24,-6.4,.15,1.25,.15,stone);
}

export async function lake(scene, maps, targets) {
    const water=await createEnvironment({wakes:'grid',depth:level,origin:[0,0,level],patch:{side,width:span,foamDecay:2.7,damping:1.24}});
    const pixels=new Float32Array(side*side*4);
    const grid=new T.DataTexture(pixels,side,side,T.RGBAFormat,T.FloatType);
    grid.minFilter=grid.magFilter=T.NearestFilter;
    const sky=maps.sky;
    sky.wrapS=T.RepeatWrapping;
    const sphere=new T.SphereGeometry(160,96,44);
    sphere.scale(-1,1,1);
    const skybox=new T.Mesh(sphere,new T.MeshBasicMaterial({map:sky,fog:false}));scene.add(skybox);
    const uniforms={wakeMap:{value:grid},skyMap:{value:sky},time:{value:0},centerX:{value:0}};
    const shader=new T.ShaderMaterial({uniforms,vertexShader:vertex,fragmentShader:fragment});
    const local=new T.PlaneGeometry(6,6,104,104);
    local.rotateX(-Math.PI/2);
    const surface=new T.Mesh(local,shader);surface.position.y=level;scene.add(surface);
    const ocean=new T.Mesh(new T.PlaneGeometry(249,249).rotateX(-Math.PI/2),shader);
    ocean.position.y=level-.003;scene.add(ocean);
    const shadow=new T.Mesh(new T.PlaneGeometry(6,6).rotateX(-Math.PI/2),new T.ShadowMaterial({opacity:.34}));
    shadow.position.y=level+.002;shadow.receiveShadow=true;scene.add(shadow);
    pier(scene);
    const boats=targets.map((_,i)=>paperBoat(i));
    scene.add(...boats);
    // Finite droplet pool; all flight samples come from the same ballistic helper as the native renderer.
    const count=200, drops=Array(count), positions=new Float32Array(3*count);
    const sprayGeo=new T.BufferGeometry();sprayGeo.setAttribute('position',new T.BufferAttribute(positions,3));
    const stampCanvas=document.createElement('canvas');stampCanvas.width=stampCanvas.height=48;
    const ctx=stampCanvas.getContext('2d');
    const gradient=ctx.createRadialGradient(20,18,0,24,24,22);
    gradient.addColorStop(0,'#fff');gradient.addColorStop(.36,'#efffffdd');
    gradient.addColorStop(.74,'#b3ecff91');gradient.addColorStop(1,'#a8cded00');
    ctx.fillStyle=gradient;ctx.fillRect(0,0,48,48);
    const spray=new T.Points(sprayGeo,new T.PointsMaterial({map:new T.CanvasTexture(stampCanvas),
        color:0xeeffff,size:.028,transparent:true,opacity:.94,depthWrite:false}));
    spray.frustumCulled=false;scene.add(spray);
    let cursor=0,peakFoam=0;
    function stamp(point,big) {
        for(let i=0;i<(big?100:23);++i){
            const a=i*2.39996+cursor,r=(.52+.55*Math.sin(i*1.42)**2)*(big?1.85:.76);
            drops[cursor]={start:water.timeS,position:[point[0],point[1],level+.025],
                velocity:[Math.sin(a)*r,Math.cos(a)*r,(big?3.7:1.55)*(.42+.58*Math.cos(i*3.71)**2)]};
            cursor=(cursor+1)%count;
        }
    }
    function advance(dt,id,x,steps,splash) {
        const impacts=steps.map(point=>({point,strength:.82,radius:.15}));
        if(splash) impacts.push({point:[x+.2,.22,level],strength:1.85,radius:.25});
        if(!water.step(dt,{id,follow:[x,0,0],impacts})) throw Error('Water tick was rejected');
        for(const impact of impacts){
            const at=water.sample(...impact.point,{wake:true});
            if(at.kind==='column')peakFoam=Math.max(peakFoam,at.aeration);
            stamp(impact.point,impact.strength>1);
        }
        return peakFoam;
    }
    function draw(x,score) {
        const t=water.timeS;
        surface.position.z=shadow.position.z=-x;
        skybox.position.z=-x;
        uniforms.centerX.value=x;
        uniforms.time.value=t;
        water.field({origin:[x-span/2,-span/2],width:side,height:side,cellM:span/(side-1),wake:true},pixels);
        grid.needsUpdate=true;
        for(const [i,boat] of boats.entries()) {
            boat.visible=i>=score;
            if(!boat.visible)continue;
            const a=targets[i],b=-.29+.035*Math.sin(1.5*t+2*i);
            const s=water.sample(a,b,level,{wake:true});
            boat.position.set(b,s.surfaceM+.018*Math.sin(t*2.8+3*i),-a);
            boat.rotation.set(.07*Math.cos(2*t+i),.29+.18*Math.sin(t+i),.08*Math.sin(2*t+i));
        }
        let j=0;
        for(let i=0;i<count;++i) if(drops[i]){
            const d=drops[i];
            const {position:p}=water.spray({position:d.position,velocity:d.velocity,age:t-d.start,drag:.36});
            if(p[2]<level){drops[i]=null;continue;}
            positions[j++]=p[1];positions[j++]=p[2];positions[j++]=-p[0];
        }
        sprayGeo.setDrawRange(0,j/3);sprayGeo.attributes.position.needsUpdate=true;
    }
    return {advance,draw,reset(){water.reset();drops.fill(null);cursor=peakFoam=0;}};
}
