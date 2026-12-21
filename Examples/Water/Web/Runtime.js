// The WASI C runtime imports entropy for its stack guard. No filesystem, network, clock or user data.
async function openStation(blob) {
    const module=blob instanceof WebAssembly.Module ? blob : await compileStation(blob);
    for (const entry of WebAssembly.Module.imports(module)) {
        if(entry.kind !== 'function' || entry.module !== 'wasi_snapshot_preview1' || entry.name !== 'random_get'){
            throw Error(`Unexpected WebAssembly dependency: ${entry.module}.${entry.name}`);
        }
    }
    let memory;
    function random_get(offset,size){
        crypto.getRandomValues(new Uint8Array(memory.buffer,offset,size));
        return 0;
    }
    const api=(await WebAssembly.instantiate(module,{wasi_snapshot_preview1:{random_get}})).exports;
    memory=api.memory;
    api._initialize();
    return api;
}

function compileStation(blob) {
    return WebAssembly.compile(Uint8Array.from(atob(blob), c=>c.charCodeAt(0)));
}

// Values, not views into the growable Wasm heap. Reads never advance the water.
function stationProbe(api, x, y, z, radius, vx, vy, vz, wake) {
    if (![x,y,z,radius,vx,vy,vz].every(Number.isFinite) || typeof wake!=='boolean')
        throw new TypeError('Expected finite local metres, m/s and a boolean wake flag');
    const address=api.probe(x,y,z,radius,vx,vy,vz,Number(wake));
    if (!address) throw new RangeError('Water probe outside numeric limits');
    const s=new Float32Array(api.memory.buffer,address,18);
    const result={kind:['unknown','dry','column'][s[0]],inside:!!s[1]};
    if (s[0]===2) Object.assign(result,{
        surfaceM:s[2],depthM:s[3],immersionM:s[4],pressurePa:s[5],
        normal:[s[6],s[7],s[8]],velocityMS:[s[9],s[10],s[11]],aeration:s[17]
    });
    if (radius!==0) Object.assign(result,{
        immersed:s[12],displacedM3:s[13],forceN:[s[14],s[15],s[16]]
    });
    return result;
}
