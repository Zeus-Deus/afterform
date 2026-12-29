// Real esbuild consumer, independent of the SDK build. Requires a WebGL 2 canvas, not an Unreal player.
import {Vector3, Quaternion, REVISION} from 'three';
import {createFrame, createWaterTexture} from './AfterformRender.mjs';
import {createEnvironment} from './AfterformEnvironment.mjs';
import {createClock} from './AfterformExtensions.mjs';
import {verify} from './RigClient.mjs';

const check=(v,m)=>{if(!v) throw Error(m);};
const near=(v,w)=>v.distanceTo(w)<1e-6;
export async function play(canvas) {
    // Y-up scene, a small playable world inside a larger one. Don't put the scale into physics.
    const frame=createFrame({origin:[103,4.2,-80],unitsPerMetre:.05});
    const point=new Vector3(103.2,4.25,-80.35);
    const local=frame.toSimulation(point.toArray());
    check(near(new Vector3(...local),new Vector3(7,4,1)),'metres and axes');
    check(near(new Vector3(...frame.toWorld(local)),point),'inverse point');
    const q=new Quaternion(...frame.toWorldRotation([0,0,Math.SQRT1_2,Math.SQRT1_2]));
    check(near(new Vector3(0,0,-1).applyQuaternion(q),new Vector3(1,0,0)),'turn sign');
    check(frame.heading(-.5)===.5 && frame.direction([1,0,0])[2]===-1,'heading');
    const packed = new Float32Array([0,0,0,7,4,1]);
    check(frame.positions(packed, packed)===packed && Math.abs(packed[3]-103.2)<.00001,'in-place mapping');
    for (const bad of [()=>createFrame({unitsPerMetre:0}),()=>frame.toSimulation([1]),()=>frame.toWorldRotation([0,0,0,0])]) {
        let failed=false;try{bad();}catch {failed=true;} check(failed,'invalid transform accepted');
    }
    const gl=canvas.getContext('webgl2',{preserveDrawingBuffer:true});
    if (!gl) throw Error('WebGL 2 unavailable');
    const vs=`#version 300 es
    void main(){gl_Position=vec4(gl_VertexID==1?3.:-1.,gl_VertexID==2?3.:-1.,0.,1.);}`;
    const fs=`#version 300 es
    precision highp float;uniform highp sampler2D water;out vec4 color;
    void main(){ vec4 w=texelFetch(water,ivec2(8,8),0); color=vec4(.25+10.*w.r,w.a,.2,1.); }`;
    const program=gl.createProgram();
    for (const [kind,source] of [[gl.VERTEX_SHADER,vs],[gl.FRAGMENT_SHADER,fs]]) {
        const shader=gl.createShader(kind);gl.shaderSource(shader,source);gl.compileShader(shader);
        check(gl.getShaderParameter(shader,gl.COMPILE_STATUS),gl.getShaderInfoLog(shader));gl.attachShader(program,shader);
        gl.deleteShader(shader);
    }
    gl.linkProgram(program);check(gl.getProgramParameter(program,gl.LINK_STATUS),gl.getProgramInfoLog(program));
    gl.useProgram(program);
    const world=await createEnvironment({wakes:'grid'});
    const clock=createClock(), prior=gl.createTexture(), buffer=gl.createBuffer();
    gl.activeTexture(gl.TEXTURE3);
    gl.bindTexture(gl.TEXTURE_2D,prior);
    gl.bindBuffer(gl.PIXEL_UNPACK_BUFFER,buffer);
    gl.pixelStorei(gl.UNPACK_ROW_LENGTH,42);gl.pixelStorei(gl.UNPACK_SKIP_PIXELS,1);gl.pixelStorei(gl.UNPACK_SKIP_ROWS,3);
    gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, true);gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL,true);
    const view=createWaterTexture(gl,world,{width:17,height:17,cellM:.06});
    function draw(){
        const t=world.timeS;
        const texture=view.update([0,0]);
        check(t===world.timeS && texture===view.texture && gl.isTexture(texture),'texture read changed clock');
        check(gl.getParameter(gl.TEXTURE_BINDING_2D)===prior && gl.getParameter(gl.ACTIVE_TEXTURE)===gl.TEXTURE3 &&
            gl.getParameter(gl.PIXEL_UNPACK_BUFFER_BINDING)===buffer && gl.getParameter(gl.UNPACK_ROW_LENGTH)===42 &&
            gl.getParameter(gl.UNPACK_SKIP_PIXELS)===1 && gl.getParameter(gl.UNPACK_SKIP_ROWS)===3 &&
            gl.getParameter(gl.UNPACK_FLIP_Y_WEBGL) && gl.getParameter(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL),'changed renderer state');
        gl.activeTexture(gl.TEXTURE0);gl.bindTexture(gl.TEXTURE_2D,texture);gl.drawArrays(gl.TRIANGLES,0,3);
        const rgba=new Uint8Array(4);gl.readPixels(0,0,1,1,gl.RGBA,gl.UNSIGNED_BYTE,rgba);gl.activeTexture(gl.TEXTURE3);
        check(gl.getError()===gl.NO_ERROR,'WebGL error');return Array.from(rgba);
    }
    const before=draw();
    clock.advance(1/60,(dt,id)=>world.step(dt,{id,impacts:[{point:[0,0,0],strength:1}]}));
    const after=draw();
    check(after[0]>before[0]+15 && after[1]>200 && before[1]===0,'no visible effect');
    const texture=view.texture;
    view.dispose();view.dispose();
    check(!gl.isTexture(texture) && gl.getError()===gl.NO_ERROR,'leaked GPU texture');
    gl.deleteBuffer(buffer);gl.deleteTexture(prior);gl.deleteProgram(program);
    const ext=gl.getExtension('WEBGL_debug_renderer_info');
    const renderer=gl.getParameter(ext?.UNMASKED_RENDERER_WEBGL ?? gl.RENDERER);
    return {before,after,tick:clock.tick,three:REVISION,renderer,...await verify()};
}
