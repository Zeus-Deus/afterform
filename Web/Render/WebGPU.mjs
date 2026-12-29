// WebGPU consumer: sample in a compute pass, then read the result, not the JavaScript upload buffer.
import { createWebGPUWaterTexture } from './AfterformRender.mjs';
import { createEnvironment } from './AfterformEnvironment.mjs';

export async function verify() {
    const adapter = await navigator.gpu?.requestAdapter({powerPreference:'high-performance'});
    if (!adapter) throw Error('WebGPU adapter unavailable');
    const device = await adapter.requestDevice();
    const errors = [];
    device.addEventListener('uncapturederror', e => errors.push(e.error.message));
    device.pushErrorScope('validation');
    const world = await createEnvironment({wakes:'grid'});
    const view = createWebGPUWaterTexture(device,world,{width:19,height:17});
    const src = device.createBuffer({size:16,usage: GPUBufferUsage.STORAGE|GPUBufferUsage.COPY_SRC});
    const dst = device.createBuffer({size:16,usage: GPUBufferUsage.COPY_DST|GPUBufferUsage.MAP_READ});
    const compute = device.createShaderModule({code:`
        @group(0) @binding(0) var patchMap:texture_2d<f32>;
        @group(0) @binding(1) var<storage, read_write> cell:vec4f;
        @compute @workgroup_size(1) fn main() { cell = textureLoad(patchMap, vec2i(9,8), 0); }
    `});
    const layout = device.createBindGroupLayout({entries:[
        {binding:0,visibility:GPUShaderStage.COMPUTE,texture:{sampleType:'unfilterable-float'}},
        {binding:1,visibility:GPUShaderStage.COMPUTE,buffer:{type:'storage'}},
    ]});
    const pipe = await device.createComputePipelineAsync({layout:device.createPipelineLayout({bindGroupLayouts:[layout]}),
        compute:{module:compute, entryPoint:'main'}});
    const texture = view.update([0,0]);
    const group = device.createBindGroup({layout, entries:[{binding:0,resource:texture.createView()},
        {binding:1,resource:{buffer:src}}]});
    async function read() {
        const encoder = device.createCommandEncoder(), pass=encoder.beginComputePass();
        pass.setPipeline(pipe); pass.setBindGroup(0,group); pass.dispatchWorkgroups(1); pass.end();
        encoder.copyBufferToBuffer(src,0,dst,0,16);
        device.queue.submit([encoder.finish()]);
        await dst.mapAsync(GPUMapMode.READ);
        const values = Array.from(new Float32Array(dst.getMappedRange()));
        dst.unmap();
        return values;
    }
    const before = await read();
    if (!world.step(1/60,{impacts:[{point:[0,0,0],strength:1}]})) throw Error('step refused');
    if (view.update([0,0])!==texture || Math.abs(world.timeS-1/60)>1e-6) throw Error('texture lifecycle');
    const after=await read();
    const current=world.sample(0,0,0,{wake:true});
    if (!(before[0]===0 && before[3]===0 && after[0]>.01 && after[3]>.8 && Math.abs(after[0]-current.surfaceM)<1e-6))
        throw Error('Missing GPU wake');
    view.dispose(); view.dispose();
    let rejected=false;
    try {view.update([0,0]);} catch {rejected=true;}
    if (!rejected || view.texture!==null) throw Error('texture disposal');
    const error=await device.popErrorScope();
    src.destroy();dst.destroy();device.destroy();
    if (error || errors.length) throw Error([error?.message,...errors].join('; '));
    const info=adapter.info;
    return {before,after,vendor:info.vendor,architecture:info.architecture,software:info.isFallbackAdapter};
}
