// A moored two-pontoon ferry. X runs across the deck; +pitch about Y lowers the right side.
// This client owns its mechanics. The generic water module knows nothing about cargo or drawing.
export function basin() {
    return {kind:'column',surfaceM:0,depthM:3};
}
export function swell(x,y,z,t) {
    // Two prescribed travelling components, not a depth solver. Supply velocity and slope together.
    const a=1.31*x-3.57*t, b=2.49*x+4.94*t+.34;
    const surfaceM=.106*Math.sin(a)+.045*Math.sin(b);
    const slope=.106*1.31*Math.cos(a)+.045*2.49*Math.cos(b);
    const norm=Math.hypot(slope,1);
    const ea=.106*3.57*Math.exp(1.31*Math.min(0,z));
    const eb=.045*4.94*Math.exp(2.49*Math.min(0,z));
    return {kind:'column',surfaceM,depthM:3+surfaceM,normal:[-slope/norm,0,1/norm],
        velocityMS:[ea*Math.sin(a)-eb*Math.sin(b),0,-ea*Math.cos(a)+eb*Math.cos(b)]};
}
export function newSea(createKeel,wakes='rings') {
    return createKeel({source:basin,wakes});
}

const dt=1/60, g=9.80665, radiusM=.38, arm=.94;
const cargo=92, height=.73;
// In still fresh water a centred load puts both spheres at half volume.
const mass=1000*(4/3)*Math.PI*radiusM**3, inertia=118;
const clamp=(x,lo,hi)=>Math.max(lo,Math.min(x,hi));
export const ferry=Object.freeze({arm,radiusM,cargo,height,mass});

export function makeTender(water) {
    if (water.timeS!==0 || water.densityKgM3!==1000) throw RangeError('Start from a fresh freshwater world');
    let t=0,z=0,v=0,angle=0,rate=0,x=0,slide=0,goal=0;
    function pontoons() {
        return [-arm,arm].map(side=>({armM:[side*Math.cos(angle),0,-side*Math.sin(angle)],radiusM}));
    }
    function forces() {
        return water.hull([0,0,z],pontoons(),{velocityMS:[0,0,v],omegaRadS:[0,rate,0],wake:true});
    }
    let reading=forces();
    if (!reading) throw Error('Missing initial coverage');
    let recordedTorque=reading.torqueNm[1];
    function tick() {
        if(water.timeS!==t/60) throw Error('The ferry must be the only owner of the water clock');
        const f=forces();
        if (!f) return false;
        // Acceleration-limited cargo rail. Coupled mass matrix for heave and pitch, with
        // centre X constrained. The gravity torque of the moving weight is applied once.
        const c=Math.cos(angle), s=Math.sin(angle);
        const X=c*x+s*height, Z=-s*x+c*height;
        const a=clamp(54*(goal-x)-15*slide,-3.6,3.6);
        const slideNext=clamp(slide+a*dt,-1.05,1.05);
        const acceleration=(slideNext-slide)/dt;
        const normal=f.forceN[2]-mass*g-1080*v+cargo*(Z*rate*rate+2*c*rate*slide+s*acceleration);
        const torque=f.torqueNm[1]+cargo*g*X-835*rate-cargo*(2*x*rate*slide+height*acceleration);
        const spin=inertia+cargo*(x*x+height*height),coupled=cargo*X;
        const determinant=mass*spin-coupled*coupled;
        const vNext=v+dt*(spin*normal+coupled*torque)/determinant;
        const rateNext=rate+dt*(coupled*normal+mass*torque)/determinant;
        if (!(determinant>0 && Number.isFinite(vNext+rateNext))) throw Error('Invalid load or geometry');
        water.step();
        x+=slideNext*dt; slide=slideNext;
        v=vNext; z+=dt*v; rate=rateNext; angle+=dt*rate;
        reading=f; recordedTorque=torque; ++t;
        return true;
    }
    return Object.freeze({
        tick,
        get angle(){return angle;}, get offset(){return x;}, get timeS(){return t/60;},
        setCargo(metres){
            if(!Number.isFinite(metres)||Math.abs(metres)>1) throw RangeError('Track runs from −1 to +1 metre');
            goal=metres;return true;
        },
        use(source){return water.replace(source,pontoons().map(({armM:[u,,w]})=>[u,0,z+w]));},
        // A broad paddle wash on the scale of a pontoon, not another force on the craft.
        splash(at){return water.splash(at,0,1.8,radiusM);},
        // Reactions describe the beginning of the last accepted step; pose is the result at its end.
        read(){
            return {tick:t,timeS:t/60,heave:z,angle,offset:x,velocity:v,rate,
                loadN:reading.forceN[2],momentNm:recordedTorque,weightN:mass*g,
                points:reading.probes.map(p=>({immersed:p.immersed,upN:p.forceN[2]}))};
        }
    });
}
