// An invisible biped for an existing first-person controller. This never moves the camera or ticks water.
import {createMotion} from './AfterformMotion.mjs';
import {createFrame} from './AfterformRender.mjs';

export async function createFootsteps({frame=createFrame(), floorAt, rig, style, seed}={}) {
    if (floorAt!==undefined && typeof floorAt!=='function') throw new TypeError('Expected a floor height sampler');
    const terrain=floorAt && ((forward,right)=>{
        const [x,,z]=frame.toWorld([forward,right,0]);
        return frame.toSimulation([x,floorAt(x,z),z])[2];
    });
    const actor=await createMotion({terrain,rig,style,seed});
    let last=null, busy=false;
    function step(dt,{floor,yaw=0,walk='Natural'}={}) {
        if (busy) throw Error('A floor sampler cannot advance its own actor');
        busy=true;
        try {
            const follow=frame.toSimulation(floor);
            const heading=frame.heading(yaw);
            const rebased=!last || Math.hypot(...follow.map((x,i)=>x-last.at[i]))>1.5*actor.legLength;
            if(!last) actor.reset(follow,heading);
            const pose=actor.step(dt,{position:follow,yaw:heading,walk});
            const landings=[];
            const current={at:follow.slice()};
            for(const side of ['left','right']) {
                const foot=pose.feet[side];
                current[side]=foot.grounded;
                if(!rebased && foot.grounded && !last[side]) {
                    // Motion sampled both endpoints before committing the gait.
                    const point=foot.contact.slice();
                    landings.push({side,point,world:frame.toWorld(point)});
                }
            }
            last=current;
            // Return packets, never write. Aggregate all actors' packets and tick the sea once.
            function impacts(water) {
                const events=[];
                for(const {point} of landings) {
                    const [x,y,z]=point;
                    const sample=water.sample(x,y,z);
                    if(sample.kind==='unknown') return null;
                    if(sample.kind!=='column' || z>sample.surfaceM+.006 || z<sample.surfaceM-sample.depthM-.006) continue;
                    if(sample.surfaceM-z>.38) continue; // not a splash at a distant surface above the foot
                    events.push({point:[x,y,sample.surfaceM],strength:.82,radius:.15});
                }
                return events;
            }
            return {follow,pose,landings,impacts,rebased};
        } finally {busy=false;}
    }
    function reset() {
        if(busy) throw Error('Cannot reset during a step');
        last=null;
    }
    return Object.freeze({step,reset,frame});
}
