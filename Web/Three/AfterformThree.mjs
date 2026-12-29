// Structural Three.js adapter. Use the same Object3D / math types as the game, never a second Three build.
import { createFrame } from './AfterformRender.mjs';

const plain = name => name.toLowerCase().split(':').pop().replace(/[^a-z0-9]/g,'').replace(/^mixamorig\d*/, '');
function below(child, parent) {
    for (let b=child?.parent; b; b=b.parent) if (b===parent) return true;
    return false;
}
function unitScale(bone) {
    const s=bone.getWorldScale(bone.position.clone());
    if (!(s.x>0 && Math.abs(s.x-s.y)<s.x*1e-4 && Math.abs(s.y-s.z)<s.x*1e-4)) {
        throw new RangeError(`A positive uniform scale is required at ${bone.name}`);
    }
}
function sides(name, short, long) {
    return [...short.flatMap(base=>[base+name[0],name[0]+base]), ...long.map(base=>name+base)];
}
function discover(root, overrides) {
    const bones=[];
    root.traverse(b=>{ if(b.isBone) bones.push(b); });
    function find(key, aliases, optional=false) {
        const asked=overrides[key];
        if (asked===null && optional) return null;
        for (const n of asked===undefined ? aliases : [asked]) {
            const hits=bones.filter(b=>asked===undefined ? plain(b.name)===n : b===n || b.name===n);
            if (hits.length>1) throw Error(`Ambiguous ${key} bone; select one rig or supply a bone reference`);
            if (hits.length) return hits[0];
        }
        if (optional && asked===undefined) return null;
        throw Error(`Missing ${key} bone`);
    }
    const pelvis=find('pelvis',['pelvis','hips','hip']), spine=find('spine',['spine01','spine','spine1']);
    const head=find('head',['head']);
    const limbs=['left','right'].map(side=>{
        const get=(key,short,long,optional)=>find(`${side}.${key}`,sides(side,short,long),optional);
        return {
            hip:get('hip',['thigh','upperleg','upleg','leg'],['upleg','upperleg','thigh']),
            knee:get('knee',['calf','shin','lowerleg'],['leg','lowerleg','calf','shin']),
            ankle:get('ankle',['foot','ankle'],['foot','ankle']),
            ball:get('ball',['ball','toe','toebase'],['toebase','ball','toes','toe'],true),
            shoulder:get('shoulder',['upperarm','arm'],['arm','upperarm']),
            elbow:get('elbow',['lowerarm','forearm'],['forearm','lowerarm']),
            hand:get('hand',['hand','wrist'],['hand','wrist']),
        };
    });
    let chest=overrides.chest===undefined ? limbs[0].shoulder.parent : find('chest',[]);
    if (overrides.chest===undefined) {
        while(chest && !(chest.isBone && below(limbs[1].shoulder,chest) && below(head,chest))) chest=chest.parent;
    }
    if (!chest || !below(spine,pelvis) || !below(chest,spine) || !below(head,chest)) {
        throw Error('Expected a pelvis → spine → chest → head chain');
    }
    for (const s of limbs) {
        if (!(below(s.hip,pelvis) && below(s.knee,s.hip) && below(s.ankle,s.knee) &&
            below(s.shoulder,chest) && below(s.elbow,s.shoulder) && below(s.hand,s.elbow) && (!s.ball || below(s.ball,s.ankle)))) {
            throw Error('Arm or leg hierarchy is inconsistent');
        }
    }
    return {pelvis,spine,chest,head,limbs};
}

// Capture an upright bind pose before the mixer runs. World metres are converted once at the boundary.
export function bindSkeleton(root,{frame=createFrame(),bones={},floorY,heelLength,toeLength}={}) {
    const {pelvis,spine,chest,head,limbs}=discover(root,bones);
    root.updateWorldMatrix(true,true);
    const location=b=>b.getWorldPosition(b.position.clone());
    const right=location(limbs[1].hip).sub(location(limbs[0].hip));right.y=0;
    const k=frame.unitsPerMetre;
    if (!(right.length()>.02*k)) throw Error('Left and right hip joints overlap');
    right.normalize();
    const forward=right.clone().set(right.z,0,-right.x);
    const align=pelvis.quaternion.clone().setFromAxisAngle(right.clone().set(0,1,0),Math.atan2(right.z,right.x));
    const floor=location(pelvis);
    floor.y=floorY ?? location(root).y;
    if(!Number.isFinite(floor.y)) throw new TypeError('Expected a finite floor height');
    const toRest=b=>{
        const d=location(b).sub(floor);
        return [d.dot(forward)/k,d.dot(right)/k,d.y/k];
    };
    const slots=[];
    function link(b,key) {
        if (slots.some(s=>s.b===b)) throw Error(`Bone ${b.name} assigned twice`);
        unitScale(b);
        if (!b.parent || !b.matrixAutoUpdate) throw Error(`Expected an attached, auto-updating bone: ${b.name}`);
        const bind=b.getWorldQuaternion(b.quaternion.clone()).premultiply(align);
        slots.push({b,key,bind,position:b.position.clone(),quaternion:b.quaternion.clone(),
            point:b.position.clone(),turn:b.quaternion.clone(),inverse:b.quaternion.clone(),
            blendedPoint:b.position.clone(),blendedTurn:b.quaternion.clone()});
        return toRest(b);
    }
    const rig={pelvis:link(pelvis,'pelvis'),spine:link(spine,'spine'),chest:link(chest,'chest'),head:link(head,'head')};
    const hasBall=limbs.every(s=>s.ball);
    for (let i=0;i<2;++i) {
        const p=limbs[i], side=i===0?'left':'right';
        for (const name of ['hip','knee','ankle','shoulder','elbow','hand','ball']) {
            if(name==='ball' && !hasBall) continue;
            const key=side+name[0].toUpperCase()+name.slice(1);
            rig[key]=link(p[name],key);
        }
        const leg=(location(p.hip).distanceTo(location(p.knee))+location(p.knee).distanceTo(location(p.ankle)))/k;
        const [x,y,z]=rig[side+'Ankle'];
        let dx=1,dy=0,length=.235*leg;
        if(hasBall) {
            dx=rig[side+'Ball'][0]-x;dy=rig[side+'Ball'][1]-y;
            const span=Math.hypot(dx,dy);
            if(!(dx>.25*span)) throw Error('Toes point backwards; check left and right bone names');
            dx/=span;dy/=span;length=span+.09*leg;
        }
        const low=floorY!==undefined || (z>.02*leg && z<.3*leg) ? 0 : z-.11*leg;
        const heel=heelLength ?? .07*leg, toe=toeLength ?? length;
        if(![heel,toe].every(x=>Number.isFinite(x) && x>0)) throw new RangeError('Expected positive shoe lengths');
        rig[side+'Heel']=[x-dx*heel,y-dy*heel,low];
        rig[side+'Toe']=[x+dx*toe,y+dy*toe,low];
    }
    // Parents must be committed before children. Unmapped joints keep their animation.
    const depth=b=>{let i=0;for(;b;b=b.parent) ++i;return i;};
    slots.sort((a,b)=>depth(a.b)-depth(b.b));
    function apply(pose, weight=1) {
        if(!Number.isFinite(weight) || weight<0 || weight>1) throw new RangeError('Weight must be 0–1');
        if(!weight) return;
        for(const s of slots) {
            const v=pose.joints?.[s.key];
            if(!v) throw Error(`Missing ${s.key} transform`);
            s.point.fromArray(frame.toWorld(v.position));
            s.turn.fromArray(frame.toWorldRotation(v.rotation)).multiply(s.bind);
        }
        for(const s of slots) {
            const b=s.b;
            b.parent.worldToLocal(s.point);
            b.parent.getWorldQuaternion(s.inverse).invert();
            s.turn.premultiply(s.inverse).normalize();
            // Descendants need the full target hierarchy, including animated unmapped joints.
            // Defer the blended locals or children will compensate for the missing parent motion.
            if(weight<1) {
                s.blendedPoint.copy(b.position).lerp(s.point,weight);
                s.blendedTurn.copy(b.quaternion).slerp(s.turn,weight);
            }
            b.position.copy(s.point);
            b.quaternion.copy(s.turn);
            b.updateMatrix();
        }
        if(weight<1) for(const {b,blendedPoint,blendedTurn} of slots) {
            b.position.copy(blendedPoint);
            b.quaternion.copy(blendedTurn);
        }
        root.updateWorldMatrix(true,true);
    }
    function restore() {
        for (const {b,position,quaternion} of slots) {
            b.position.copy(position);b.quaternion.copy(quaternion);b.updateMatrix();
        }
        root.updateWorldMatrix(true,true);
    }
    return Object.freeze({rig,apply,restore});
}

export function bindMorphs(root,{names={},required=[]}={}) {
    const targets = new Map(), saved=[];
    root.traverse(mesh=>{
        if (!mesh.morphTargetDictionary || !mesh.morphTargetInfluences) return;
        const weights=mesh.morphTargetInfluences;
        for(const [name,index] of Object.entries(mesh.morphTargetDictionary)) {
            if(!Number.isInteger(index)||index<0||index>=weights.length) throw Error(`Bad morph index for ${name}`);
            const slot={weights,index,initial:weights[index],owned:false};
            if(!targets.has(name)) targets.set(name,[]);
            targets.get(name).push(slot);saved.push(slot);
        }
    });
    const aliases=new Map(Object.entries(names));
    const get=key=>targets.get(aliases.get(key) ?? key);
    const missing=required.filter(key=>!get(key));
    if(missing.length) throw Error(`Missing morphs: ${missing.join(', ')}`);
    return Object.freeze({
        has(name) {return !!get(name);},
        apply(values) {
            const changes=[];
            for(const [key,value] of Object.entries(values)) {
                const slots=get(key);
                if(!slots) continue;
                if(!Number.isFinite(value)) throw new TypeError(`Bad morph weight: ${key}`);
                changes.push([slots,value]);
            }
            for(const [slots,value] of changes) for(const s of slots){s.weights[s.index]=value;s.owned=true;}
        },
        restore(){for(const s of saved) if(s.owned){s.weights[s.index]=s.initial;s.owned=false;}},
    });
}
export function updateGeometry(geometry, positions,{frame=createFrame(),owners,normals=true,bounds=true}={}) {
    const a=geometry.getAttribute('position');
    if(!a || a.itemSize!==3 || a.isInterleavedBufferAttribute) throw Error('Expected a packed xyz position attribute');
    frame.positions(positions,a.array,owners);
    a.needsUpdate=true;
    if(normals) geometry.computeVertexNormals();
    if(bounds) { geometry.computeBoundingBox(); geometry.computeBoundingSphere(); }
}
