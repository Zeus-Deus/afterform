// Local coordinates: the usual right-handed +Y up, -Z forward game to +X forward, +Y right, +Z up.
function finite(x) {
    if (!Number.isFinite(x)) throw new TypeError('Expected finite coordinates');
    return x;
}
function tuple(v, n) {
    if (!(Array.isArray(v) || ArrayBuffer.isView(v)) || v.length !== n) throw new TypeError(`Expected ${n} components`);
    return Array.from({length:n}, (_,i)=>finite(v[i]));
}
function rotation(v, reverse) {
    const [x,y,z,w] = tuple(v,4);
    const n = Math.hypot(x,y,z,w);
    if (!(n>1e-10 && Number.isFinite(n))) throw new RangeError('Degenerate rotation');
    // Rotations are axial, so their vector part changes sign under the reflection.
    return reverse ? [z/n,-x/n,-y/n,w/n] : [-y/n,-z/n,x/n,w/n];
}
export function createFrame({origin=[0,0,0], unitsPerMetre=1}={}) {
    const [ox,oy,oz] = tuple(origin,3);
    const k=finite(unitsPerMetre);
    if (k<1e-12 || k>1e12) throw new RangeError('Invalid world scale');
    return Object.freeze({
        unitsPerMetre:k,
        toSimulation(p) {const [x,y,z]=tuple(p,3);return [(oz-z)/k,(x-ox)/k,(y-oy)/k];},
        toWorld(p) {const [x,y,z]=tuple(p,3);return [ox+y*k,oy+z*k,oz-x*k];},
        direction(p) {const [x,y,z]=tuple(p,3);return [y,z,-x];},
        inverseDirection(p) {const [x,y,z]=tuple(p,3);return [-z,x,y];},
        heading(yaw) {return -finite(yaw);},
        toWorldRotation(q) {return rotation(q,false);},
        toSimulationRotation(q) {return rotation(q,true);},
        positions(src, dst, owners) {
            if (!(Array.isArray(src)||ArrayBuffer.isView(src)) || src.length%3!==0) throw new TypeError('Expected xyz triples');
            const length = owners===undefined ? src.length : owners.length*3;
            dst ??= new Float32Array(length);
            if (!(dst instanceof Float32Array || dst instanceof Float64Array) || length!==dst.length) throw new RangeError('Wrong output size');
            // Gathered UV corners can read the original vertex more than once. Also handle overlapping views.
            if (src.buffer===dst.buffer && (src!==dst || owners!==undefined)) src=src.slice();
            if (owners?.buffer===dst.buffer) owners=owners.slice();
            for (let i=0; i<length; i+=3) {
                const j=owners===undefined ? i : owners[i/3]*3;
                if (!Number.isInteger(j) || j<0 || j%3!==0 || j>=src.length) throw new RangeError('Unknown position owner');
                const x=finite(src[j]), y=finite(src[j+1]), z=finite(src[j+2]);
                dst[i]=ox+y*k;dst[i+1]=oy+z*k;dst[i+2]=oz-x*k;
            }
            return dst;
        },
    });
}

function grid(world, {width=81,height=81,cellM=.06,wake=true}, size) {
    if (typeof world?.field!=='function') throw new TypeError('Expected an Environment');
    if (![width,height].every(x=>Number.isInteger(x)&&x>0&&x<=Math.min(1024,size)) ||
        !(finite(cellM)>=.0001 && cellM<=1000) || typeof wake!=='boolean') {
        throw new RangeError('Invalid water grid');
    }
    const pixels=new Float32Array(width*height*4);
    function sample(centre) {
        const [x,y]=tuple(centre,2);
        const origin=[x-(width-1)*cellM/2,y-(height-1)*cellM/2];
        world.field({origin,width,height,cellM,wake},pixels);
        return pixels;
    }
    return {width,height,cellM,sample};
}

// Own one float texture, no render loop or shaders. Never select a texture unit for the game.
export function createWaterTexture(gl, world, options={}) {
    if (!gl?.texStorage2D) throw new TypeError('Expected a WebGL 2 context');
    const {width,height,cellM,sample}=grid(world,options,gl.getParameter(gl.MAX_TEXTURE_SIZE));
    const unpack=[gl.UNPACK_ROW_LENGTH,gl.UNPACK_SKIP_PIXELS,gl.UNPACK_SKIP_ROWS,gl.UNPACK_FLIP_Y_WEBGL,gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL];
    let texture=null, disposed=false;
    function update(centre) {
        if (disposed || gl.isContextLost()) throw Error('Water texture is disposed or the context is lost');
        const pixels=sample(centre);
        const previous=gl.getParameter(gl.TEXTURE_BINDING_2D), buffer=gl.getParameter(gl.PIXEL_UNPACK_BUFFER_BINDING);
        const state=unpack.map(key=>gl.getParameter(key));
        try {
            if (buffer) gl.bindBuffer(gl.PIXEL_UNPACK_BUFFER,null);
            unpack.forEach((key,i)=>{if (state[i]) gl.pixelStorei(key,0);});
            if (!texture || !gl.isTexture(texture)) {
                texture=gl.createTexture();
                if (!texture) throw Error('Cannot create a water texture');
                gl.bindTexture(gl.TEXTURE_2D,texture);
                gl.texStorage2D(gl.TEXTURE_2D,1,gl.RGBA32F,width,height);
                gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MAG_FILTER,gl.NEAREST);
                gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.NEAREST);
                gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_S,gl.CLAMP_TO_EDGE);
                gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_T,gl.CLAMP_TO_EDGE);
            } else gl.bindTexture(gl.TEXTURE_2D,texture);
            gl.texSubImage2D(gl.TEXTURE_2D,0,0,0,width,height,gl.RGBA,gl.FLOAT,pixels);
            return texture;
        } finally {
            gl.bindTexture(gl.TEXTURE_2D,previous);
            unpack.forEach((key,i)=>{if (state[i]) gl.pixelStorei(key,state[i]);});
            if (buffer) gl.bindBuffer(gl.PIXEL_UNPACK_BUFFER,buffer);
        }
    }
    return Object.freeze({width,height,cellM, get texture(){return texture;},update,
        dispose() { if (texture) gl.deleteTexture(texture);texture=null;disposed=true; },
    });
}
// CPU simulation, GPU presentation. Pass a device obtained by the game. No adapter request here.
export function createWebGPUWaterTexture(device, world, options={}) {
    if (!device?.queue?.writeTexture || !device?.createTexture) throw new TypeError('Expected a GPUDevice');
    const {width,height,cellM,sample}=grid(world,options,device.limits.maxTextureDimension2D);
    const size={width,height};
    const usage=GPUTextureUsage.COPY_DST | GPUTextureUsage.TEXTURE_BINDING;
    let texture=null, disposed=false;
    return Object.freeze({width,height,cellM,
        get texture(){return texture;},
        update(centre){
            if(disposed) throw Error('Water texture is disposed');
            const pixels=sample(centre);
            texture ??= device.createTexture({label:'Afterform water',size,format:'rgba32float',usage});
            device.queue.writeTexture({texture},pixels,{bytesPerRow:width*16},size);
            return texture;
        },
        dispose(){ texture?.destroy(); texture=null; disposed=true; },
    });
}
// Fill column-major, rest-to-current matrices in AFW1 bone order. A garment authored
// facing Blender -Y has its front on +Y after export. Rotate its rest points *once*,
// before applying the already canonical Motion delta and joint translation.
export function createPalette(bones, rig, {names={},forward='x'}={}) {
    if (!Array.isArray(bones) || !bones.length || bones.length>256 || !['x','y'].includes(forward)) {
        throw new RangeError('Expected AFW1 bone names and a +X or +Y forward basis');
    }
    const slots=bones.map(name=>{
        const key=Object.hasOwn(names,name) ? names[name] : name;
        if(typeof key!=='string' || !Object.hasOwn(rig,key)) throw Error(`Missing bind joint for ${name}`);
        return {key,rest:tuple(rig[key],3)};
    });
    const size=slots.length*16, tmp=new Float32Array(size);
    let busy=false;
    function fill(pose,out) {
        if (!(out instanceof Float32Array) || out.length!==size) throw new RangeError('Wrong palette length');
        let i=0;
        for (const {key,rest} of slots) {
            const joint=pose.joints?.[key];
            if(!joint) throw Error(`Missing posed joint ${key}`);
            const [px,py,pz]=tuple(joint.position,3);
            const q=tuple(joint.rotation,4), n=Math.hypot(...q);
            if (!(n>1e-10 && Number.isFinite(n))) throw new RangeError('Degenerate rotation');
            const [x,y,z,w]=q.map(v=>v/n);
            const a=1-2*(y*y+z*z), b=2*(x*y+w*z), c=2*(x*z-w*y);
            const d=2*(x*y-w*z), e=1-2*(x*x+z*z), f=2*(y*z+w*x);
            const g=2*(x*z+w*y), h=2*(y*z-w*x), k=1-2*(x*x+y*y);
            const [u,v,t]=rest;
            if (forward==='y') tmp.set([-d,-e,-f,0,a,b,c,0],i);
            else tmp.set([a,b,c,0,d,e,f,0],i);
            tmp.set([g,h,k,0, px-a*u-d*v-g*t,py-b*u-e*v-h*t,pz-c*u-f*v-k*t,1],i+8);
            i+=16;
        }
        if (!tmp.every(Number.isFinite)) throw new RangeError('Palette outside float range');
        Float32Array.prototype.set.call(out,tmp);
        return out;
    }
    return function palette(pose,out=new Float32Array(size)) {
        if (busy) throw Error('Palette is busy');
        busy=true;
        try { return fill(pose,out); } finally { busy=false; }
    };
}
