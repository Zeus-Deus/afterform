// Renderer-free Shoal example. Generated module includes Runtime.js and an embedded Wasm reactor.
export const apiVersion=1;
let compiled;

// Each call shares compiled code, not linear memory, impulses or time.
export async function createShoal({detail='medium',sea='coast',marker=false,bed}={}) {
    const profile=['low','medium','high'].indexOf(detail);
    const mode=['calm','coast'].indexOf(sea);
    if (profile<0 || mode<0 || typeof marker!=='boolean')
        throw new TypeError('Expected detail: low/medium/high, sea: calm/coast and a boolean marker');
    compiled ??= compileStation(binary);
    const api=await openStation(await compiled);
    const width=api.columns(profile);
    const grid=Object.freeze({width,height:width/2,cellM:19.2/width,x0:-4.8,y0:-4.8});
    if (bed!==undefined) {
        if (typeof bed!=='function') throw new TypeError('Expected bed(x,y) in metres');
        const address=api.gameBed(profile);
        if (!address) throw Error('Could not allocate survey');
        const cells=new Float32Array(api.memory.buffer,address,2*grid.width*grid.height);
        for (let j=0,k=0; j<grid.height; j++) for (let i=0; i<grid.width; i++) {
            // Supply a height for a floodable cell, null for a closed wall.
            const z=bed(grid.x0+(i+.5)*grid.cellM,grid.y0+(j+.5)*grid.cellM);
            if (z!==null && (!Number.isFinite(z) || Math.abs(z)>20))
                throw new RangeError(`Bad bed at cell ${i},${j}: use metres within ±20 or null`);
            cells[k++]=z??0; cells[k++]=Number(z===null);
        }
    }
    if (!api.gameStart(profile,mode,Number(marker),Number(bed!==undefined)))
        throw Error('Check the terrain and keep an enabled mooring in open water');
    return Object.freeze({
        grid,
        get timeS() {return api.seconds();},
        get marker() {return marker ? {x:1.35,y:-.85,z:api.buoy()} : null;},
        step(count=1) {
            if (!Number.isInteger(count) || count<1 || count>120) throw new RangeError('Expected 1–120 ticks');
            if (!api.step(count)) throw Error('Station stopped; discard this instance');
            return api.seconds();
        },
        sample(x,y,z=0,{wake=false}={}) {
            return stationProbe(api,x,y,z,0,0,0,0,wake);
        },
        sphere(x,y,z,radius,{vx=0,vy=0,vz=0,wake=false}={}) {
            if (!(radius>=.00001 && radius<=1000)) throw new RangeError('Expected a positive radius in metres');
            return stationProbe(api,x,y,z,radius,vx,vy,vz,wake);
        },
        splash(x,y,strength=1.5) {
            if (![x,y,strength].every(Number.isFinite)) throw new TypeError('Invalid impact');
            return !!api.splash(x,y,strength);
        },
        drag(x,y) {
            if (![x,y].every(Number.isFinite)) throw new TypeError('Invalid paddle position');
            return !!api.drag(x,y);
        },
        lift() {api.lift();}
    });
}
