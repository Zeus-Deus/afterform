// The host owns the skeleton, buffers, contacts, and materials. No engine objects enter Wasm.
import * as T from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { createMotion } from './AfterformMotion.mjs';
import { createFace } from './AfterformFace.mjs';
import { createHair } from './AfterformHair.mjs';
import { createCloth } from './AfterformCloth.mjs';
import { createInteraction, createDynamics, seatBindings, seatSamples } from './AfterformDynamics.mjs';
import { createCore } from './AfterformCore.mjs';
import { createFrame } from './AfterformRender.mjs';
import { bindSkeleton, bindMorphs, updateGeometry } from './AfterformThree.mjs';

const frame = createFrame(), N = 18, W = 6;
const clamp = T.MathUtils.clamp;

// The mesh's original coordinate system is centimetres, +X left, −Y forward and +Z up.
async function model(scene, data, maps) {
    const bytes=Uint8Array.from(atob(data), c=>c.charCodeAt(0));
    const stream=new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'));
    const buffer=await new Response(stream).arrayBuffer();
    const mesh=(await new GLTFLoader().parseAsync(buffer,'')).scene;
    scene.add(mesh);
    mesh.traverse(o=>{
        if (!o.isSkinnedMesh) return;
        o.frustumCulled=false;
        o.castShadow=true;
        const name=o.material.name;
        const cut=['Mira_Eyes','Mira_Eyelashes','Mira_Eyebrows','Mira_Hair'].includes(name);
        const color={Teeth:0xc9beb0,Gums:0x782d2b,BackTeeth:0x5c413a}[name] ?? 0xffffff;
        const map=maps[name] ?? null;
        if(map) map.flipY=false;
        o.material=new T.MeshStandardMaterial({color,map,roughness:name==='Mira_Eyes'?.26:.77,
            side:cut?T.DoubleSide:T.FrontSide,alphaTest:cut?.32:0});
        // Blender gives every primitive every channel. Don't allocate GPU layers for all-zero deltas.
        const attrs=o.geometry.morphAttributes.position, names=Object.keys(o.morphTargetDictionary);
        const used=names.filter(k=>attrs[o.morphTargetDictionary[k]].array.some(v=>v!==0));
        o.geometry.morphAttributes.position=used.map(k=>attrs[o.morphTargetDictionary[k]]);
        o.morphTargetDictionary=Object.fromEntries(used.map((name,i)=>[name,i]));
        o.morphTargetInfluences=used.map(()=>0);
        if(!used.length) delete o.geometry.morphAttributes.position;
    });
    return mesh;
}

// Pinned silk streamer on a shoulder. The garment solver owns the moving end, not the skeleton.
function scarfGeometry() {
    const positions=[],indices=[],uv=[],pins=[],leashes=[];
    for (let j=0;j<=N;++j) for (let i=0;i<=W;++i) {
        const t=j/N, across=i/W-.5;
        positions.push(-.055-.385*t, .087+.115*t+across*(.065+.066*t), -.134-.28*t-.019*Math.cos(3*Math.PI*i/W)*t);
        uv.push(i/W,t);
        pins.push(j===0?1:0);
        leashes.push(.235*t+.006);
        if (j&&i) {
            const v=j*(W+1)+i;
            indices.push(v-W-2,v-W-1,v,v,v-1,v-W-2);
        }
    }
    return {positions,indices,uv,pins,leashes,material:'shell',follow:32,drag:5,thickness:.0025,bend:.22};
}

export async function makeRunner(scene, assets, maps) {
    const mesh=await model(scene,assets.model,maps);
    const rigged=bindSkeleton(mesh,{frame,floorY:0,heelLength:.056,toeLength:.183});
    const shapes=bindMorphs(mesh,{required:['jawOpen','eyeBlinkLeft','TailX','TissueLegRZ']});
    const scarf=scarfGeometry();
    const tail=[-.112,0,.048, -.125,0,-.013, -.139,0,-.087, -.132,0,-.151, -.128,0,-.223];
    const [walker,face,mass,pressure,cloth,hair,core]=await Promise.all([
        createMotion({rig:rigged.rig,seed:9}), createFace({seed:63}),
        createDynamics({regions:[...seatBindings({size:.5,heavy:.3}),{region:'belly'}],weight:.58}),
        createInteraction(),createCloth(scarf),createHair({rest:tail,pointsPerGuide:5}),createCore()
    ]);
    const geometry=new T.BufferGeometry();
    geometry.setAttribute('position',new T.BufferAttribute(new Float32Array(scarf.positions.length),3).setUsage(T.DynamicDrawUsage));
    geometry.setAttribute('uv',new T.Float32BufferAttribute(scarf.uv,2));
    geometry.setIndex(scarf.indices);
    maps.knit.wrapS=maps.knit.wrapT=T.RepeatWrapping;
    maps.knit.repeat.set(2,7);
    const silk=new T.Mesh(geometry,new T.MeshStandardMaterial({color:0xff6935,side:T.DoubleSide,roughness:.72}));
    silk.material.map=maps.knit;
    silk.material.emissive.set(0x641d03);
    silk.castShadow=true;
    scene.add(silk);
    const cap=new T.Mesh(new T.SphereGeometry(.042,16,10),silk.material);
    cap.scale.set(1.05,.8,1.35);
    scene.add(cap);
    const collar=new T.Mesh(new T.TorusGeometry(.098,.022,10,42),silk.material);
    collar.scale.set(1.02,1.14,1);collar.rotation.x=Math.PI/2;
    collar.castShadow=true;scene.add(collar);
    const clothFrame=cloth.frame(), rest=new Float32Array(tail.length), simHair=new Float32Array(tail.length);
    const guides=new Float32Array(scarf.positions.length);
    const last={left:true,right:true};
    const peaks={};
    const quality=core.quality(1).tier;
    let wet, fresh=true, reaction=0, head, first, lastPose;
    const v=new T.Vector3(),q=new T.Quaternion(),offset=new T.Vector3();
    function posed(source,out,bone) {
        q.fromArray(bone.rotation);offset.fromArray(bone.position);
        for (let i=0;i<source.length;i+=3) v.fromArray(source,i).applyQuaternion(q).add(offset).toArray(out,i);
    }
    function reset() {
        walker.reset();face.reset();mass.reset();pressure.reset();core.reset();hair.reset();cloth.reset(clothFrame);
        shapes.restore();rigged.restore();
        last.left=last.right=true;
        reaction=0;fresh=true;wet=undefined;
        Object.assign(peaks,{peakBody:0,peakFace:0,peakHair:0,peakCloth:0,peakJaw:0});
    }
    function step(dt,{distance,yaw,wind,splash,pickup,walk,voiceTime}) {
        if (splash || pickup) {
            reaction=1;
            if (splash) face.flinch(.69);
            else face.glance([-.22,-.27],.45);
        }
        reaction=Math.max(0,reaction-dt*.72);
        const expression=face.step(dt,{time:voiceTime,listener:[-.16,.015],mood:{joy:reaction*.72}});
        const pose=walker.step(dt,{position:[distance,0,0],yaw,walk,
            nod:[expression.headRoll,-expression.headPitch,-expression.headYaw]});
        const {joints}=pose;
        const steps=[];
        for (const side of ['left','right']) {
            const foot=pose.feet[side];
            if (foot.grounded&&!last[side]) steps.push(foot.contact);
            last[side]=foot.grounded;
        }
        const touch=pressure.step(dt,splash?{mode:'tap',restart:true,normal:[1,0,0],force:.55}:{});
        mass.hold(4,touch.drive);
        const samples=seatSamples(joints,Math.abs(walker.rig.leftHip[1]));
        samples.push({position:joints.spine.position,restToWorld:joints.spine.rotation});
        const body=mass.step(dt,{regions:samples});
        const weights=expression.weights;
        weights.Breath=.34*expression.breath;
        weights.SockFit=1;
        for (const [i,key] of ['HipL','LegL','HipR','LegR'].entries()) {
            const [x,y,z]=body[i].morph;
            weights[`Tissue${key}X`]=-y;
            weights[`Tissue${key}Y`]=-x;
            weights[`Tissue${key}Z`]=z;
        }
        weights.TissueBellyZ=body[4].morph[2];
        wet=core.film(dt,{...wet,material:'hair',spray:splash?1:0,airSpeed:Math.abs(wind)});
        posed(tail,rest,joints.head);
        posed(scarf.positions,guides,joints.head);
        if (fresh) {
            hair.reset(rest);
            cloth.rebase({guides},clothFrame);
            fresh=false;
        }
        hair.step(dt,{rest,quality,stiffness:153,wind:[-1,wind,0],wet:wet.moisture},simHair);
        const end=tail.length-3;
        v.fromArray(simHair,end).sub(offset.fromArray(rest,end)).applyQuaternion(q.invert());
        weights.TailX=clamp(-v.y/.063,-.85,.85);
        weights.TailZ=clamp(.05-v.x/.061,-.12,.8);
        cloth.step(dt,{guides,quality,wind:[-5,wind,splash?24:1.55],airSpeed:Math.abs(wind),
            contacts:[{a:joints.chest.position,b:joints.head.position,radius:.132},
                      {a:joints.rightShoulder.position,b:joints.rightElbow.position,radius:.059}]},clothFrame);
        peaks.peakBody=Math.max(peaks.peakBody,Math.hypot(...body[0].displacement));
        peaks.peakHair=Math.max(peaks.peakHair,v.length());
        peaks.peakFace=Math.max(peaks.peakFace,weights.mouthSmileLeft,weights.eyeBlinkLeft);
        peaks.peakJaw=Math.max(peaks.peakJaw,weights.jawOpen);
        const hem=guides.length-3;
        peaks.peakCloth=Math.max(peaks.peakCloth,v.fromArray(clothFrame.positions,hem).distanceTo(offset.fromArray(guides,hem)));
        lastPose=pose;
        head=frame.toWorld(joints.head.position);
        first=frame.toWorld(guides.subarray(9,12));
        shapes.apply(weights);
        return steps;
    }
    function draw() {
        rigged.apply(lastPose);
        cap.position.fromArray(first);
        collar.position.fromArray(head);collar.position.y-=.136;
        updateGeometry(geometry,clothFrame.positions,{frame});
        return head;
    }
    reset();
    return {step,draw,reset,peaks,face,bones:Object.keys(walker.rig).length-4};
}
