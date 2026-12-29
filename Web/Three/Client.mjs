// Exercise a real Three skeleton with nontrivial bind orientation/scale and a skinned vertex.
import {Bone,BufferAttribute,BufferGeometry,Group,MeshBasicMaterial,Quaternion,Skeleton,SkinnedMesh,Vector3} from 'three';
import {bindSkeleton,bindMorphs,updateGeometry} from './AfterformThree.mjs';
import {createMotion} from './AfterformMotion.mjs';
import {createFrame} from './AfterformRender.mjs';
const check = (v, m) => {if (!v) throw Error(m);};
function dummy() {
    const group = new Group(); group.scale.setScalar(.05); group.position.set(6,1,-2);group.rotation.y=.35;
    function joint(parent,name,x,y,z) {
        const bone=new Bone();bone.name='mixamorig:'+name;bone.position.set(x,y,z);parent.add(bone);return bone;
    }
    const hip=joint(group,'Hips',0,.92,0), low=joint(hip,'Spine',0,.12,0),chest=joint(low,'Spine2',0,.21,0);
    const neck=joint(chest,'Neck',0,.17,0), head=joint(neck,'Head',0,.13,-.01);
    for (const [prefix,s] of [['Left',-1],['Right',1]]) {
        const thigh=joint(hip,prefix+'UpLeg',s*.095,-.02,0);
        const knee=joint(thigh,prefix+'Leg',0,-.4,-.01);
        const foot=joint(knee,prefix+'Foot',0,-.42,.01);
        joint(foot,prefix+'ToeBase',0,-.06,-.12);
        const clavicle=joint(chest,prefix+'Shoulder',s*.09,.14,0);
        const arm=joint(clavicle,prefix+'Arm',s*.09,0,0);
        const elbow=joint(arm,prefix+'ForeArm',s*.09,-.24,0);
        joint(elbow,prefix+'Hand',s*.04,-.2,-.08);
    }
    head.rotation.x=.1;
    const geometry=new BufferGeometry();
    const attr=(name,array,k)=>geometry.setAttribute(name,new BufferAttribute(array,k));
    attr('position',new Float32Array([0,1.55,-.01, .1,1.55,-.01, 0,1.65,-.01]),3);
    attr('skinIndex',new Uint16Array(12),4);
    attr('skinWeight',new Float32Array([1,0,0,0,1,0,0,0,1,0,0,0]),4);
    geometry.morphAttributes.position=['jawOpen','eyeBlinkLeft','other'].map((name,i)=>{
        const a=new BufferAttribute(geometry.attributes.position.array.slice(),3);a.name=name;a.setY(0,1.55-.05*(i+1));return a;
    });
    const mesh=new SkinnedMesh(geometry,new MeshBasicMaterial());group.add(mesh);
    group.updateMatrixWorld(true);
    mesh.bind(new Skeleton([head,hip]));
    return {group,mesh,hip,low,chest,neck,head};
}
function verifyWeights(joints) {
    const {group,mesh,hip,low,chest,neck,head}=dummy();
    const frame=createFrame({origin:group.position.toArray(),unitsPerMetre:.05});
    const binding=bindSkeleton(group,{frame});
    const loc=b=>b.getWorldPosition(new Vector3());
    const bones=[];
    group.traverse(b=>{if(b.isBone) bones.push(b);});
    const start=bones.map(loc);
    // Keep the group's bind heading and move the entire rig forward one world metre.
    const target={joints:{}};
    for (const key of Object.keys(joints)) {
        const offset=new Vector3(...frame.direction(binding.rig[key])).applyQuaternion(group.quaternion);
        target.joints[key]={position:frame.inverseDirection(offset.add(new Vector3(0,0,-1)).toArray()),
            rotation:frame.toSimulationRotation(group.quaternion.toArray())};
    }
    for (const weight of [0,1,.5]) {
        binding.restore();
        binding.apply(target,weight);
        const travel=[hip,low,chest,head].map(b=>(start[bones.indexOf(b)].z-loc(b).z)/frame.unitsPerMetre);
        check(travel.every(d=>Math.abs(d-weight)<1e-6),`expected ${weight} m at pelvis/spine/chest/head, got ${travel}`);
        for (const [i,b] of bones.entries()) {
            check(loc(b).distanceTo(start[i].clone().add(new Vector3(0,0,-weight*frame.unitsPerMetre)))<1e-7,
                `rigid blend stretched ${b.name}`);
        }
        check(mesh.localToWorld(mesh.getVertexPosition(0,new Vector3())).distanceTo(loc(head))<1e-7,'weighted skin');
    }
    // Compare against a full local solve with an animated, unmapped parent between chest and head.
    binding.restore();
    neck.rotation.z=.27; low.rotation.x=-.22; hip.position.x=.08;
    const snapshot=()=>bones.map(b=>[b.position.clone(),b.quaternion.clone()]);
    const source=snapshot();
    binding.apply({joints});
    const solved=snapshot();
    check(neck.quaternion.angleTo(source[bones.indexOf(neck)][1])<1e-6,'overwrote neck animation');
    bones.forEach((b,i)=>{b.position.copy(source[i][0]);b.quaternion.copy(source[i][1]);});
    binding.apply({joints},.35);
    bones.forEach((b,i)=>{
        check(b.position.distanceTo(source[i][0].lerp(solved[i][0],.35))<1e-7,`local position ${b.name}`);
        check(b.quaternion.angleTo(source[i][1].slerp(solved[i][1],.35))<1e-6,`local rotation ${b.name}`);
    });
}
export async function verify() {
    const {group,mesh,head,hip}=dummy();
    const frame=createFrame({origin:group.position.toArray(),unitsPerMetre:.05});
    const binding=bindSkeleton(group,{frame});
    const r=binding.rig;
    const walker=await createMotion({rig:r});
    let last;
    for (let i=0;i<120;++i) {
        last=walker.step(1/60,{position:[i/60,0,0],walk:'Proud'});
        binding.apply(last);
        const actual=head.getWorldPosition(new Vector3());
        check(actual.distanceTo(new Vector3(...frame.toWorld(last.joints.head.position)))<1e-6,'skinned solver head');
    }
    check(last.body[0]>1.8 && last.legError<.01,'motion on rig');
    verifyWeights(last.joints);
    binding.restore();
    const near=(a,b)=>a.distanceTo(b)<1e-6;
    const loc=b=>b.getWorldPosition(new Vector3());
    check(Math.abs(r.leftHip[1]+.095)<1e-6 && Math.abs(r.head[2]-1.55)<1e-6 && r.rightBall, 'bind pose');
    const make=([x,y,z])=>({position:[x+1,y,z],rotation:[0,0,0,1]});
    const pose={joints:{}};
    for (const name of Object.keys(last.joints)) pose.joints[name]=make(r[name]);
    const before=loc(head);
    binding.apply(pose);
    const expected=new Vector3(...frame.toWorld(pose.joints.head.position));
    check(near(loc(head),expected) && near(loc(hip),new Vector3(...frame.toWorld(pose.joints.pelvis.position))), 'parent-space transform');
    check(head.getWorldQuaternion(new Quaternion()).angleTo(new Quaternion().setFromAxisAngle(new Vector3(1,0,0),.1))<1e-6, 'bind orientation');
    const skinned=()=>mesh.localToWorld(mesh.getVertexPosition(0,new Vector3()));
    check(near(skinned(),expected),'skinned vertex did not follow joint');
    pose.joints.rightHand.position[2]=NaN;
    pose.joints.pelvis.position[0]=4;
    let failed=false;try {binding.apply(pose);} catch {failed=true;}
    check(failed && near(loc(head),expected),'partial mutation from invalid later bone');
    binding.restore();
    check(near(loc(head),before) && near(skinned(),before),'restore bind pose');
    mesh.morphTargetInfluences[2]=.35;
    const face=bindMorphs(group,{names:{lid:'eyeBlinkLeft'},required:['jawOpen','lid']});
    face.apply({jawOpen:.6,lid:.2});
    check(mesh.morphTargetInfluences.join() === '0.6,0.2,0.35' && skinned().distanceTo(before)>.002, 'morph drives geometry');
    face.restore();
    check(mesh.morphTargetInfluences.join()==='0,0,0.35','restore morphs');
    const geo=new BufferGeometry();geo.setAttribute('position',new BufferAttribute(new Float32Array(9),3));
    updateGeometry(geo,[0,0,0,1,0,0,0,1,0],{frame,owners:[0,2,1]});
    check(Math.abs(geo.boundingSphere.radius-.03535534)<1e-5 && geo.attributes.normal.count===3 && geo.attributes.position.version>0,'geometry update');
    const broken=dummy();broken.head.name='unexpected';
    failed=false; try{bindSkeleton(broken.group);}catch(e){failed=/head/i.test(e.message);}
    check(failed,'missing bone diagnostic');
    return {travel:before.distanceTo(expected)};
}
