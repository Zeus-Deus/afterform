// An actual Three consumer, including game-owned WebGL renderer objects.
import { Group, BufferGeometry, type WebGLRenderer } from 'three';
import { createFrame, createPalette, createWaterTexture, bindSkeleton, bindMorphs, updateGeometry,
    createMotion, createEnvironment, createFace, createCloth, createDynamics, seatBindings, seatSamples } from './Afterform.mjs';

export async function connect(group:Group, renderer:WebGLRenderer, geometry:BufferGeometry, pattern:Uint8Array) {
    const frame=createFrame();
    const player=bindSkeleton(group,{frame});
    const actor=await createMotion({rig:player.rig});
    const face=await createFace();
    const morph=bindMorphs(group);
    const sea=await createEnvironment();
    const gl=renderer.getContext();
    if (!(gl instanceof WebGL2RenderingContext)) throw Error('Expected WebGL 2');
    const map=createWaterTexture(gl,sea);
    const poncho=await createCloth({pattern});
    const paletteFor=createPalette(poncho.bones,actor.rig,{forward:'y'});
    const body=await createDynamics({regions: seatBindings()});
    return (dt:number)=>{
        const pose=actor.step(dt);
        body.step(dt,{regions:seatSamples(pose.joints)});
        player.apply(pose);
        morph.apply(face.step(dt).weights);
        updateGeometry(geometry,poncho.step(dt,{palette:paletteFor(pose)}).positions,{owners:poncho.owners});
        const gpu:WebGLTexture=map.update([0,0]);
        return gpu;
    };
}
