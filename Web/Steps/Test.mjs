// An existing controller stays in charge of movement. Test scaled and translated Y-up rooms, not just the origin.
import {createFrame} from './AfterformRender.mjs';
import {createEnvironment} from './AfterformEnvironment.mjs';
import {createFootsteps} from './AfterformSteps.mjs';
import {createClock} from './AfterformExtensions.mjs';
import {route} from './Route.mjs';

const check=(condition,why)=>{if(!condition)throw Error(why);};
async function verifySoleContacts() {
    const floorAt=(x,z)=>-z<.32 ? .12 : 0;
    const actor=await createFootsteps({floorAt});
    const sea=await createEnvironment({origin:[0,0,.015],depth:.015});
    const dry=await createEnvironment({source:()=>({kind:'dry'})});
    const missing=await createEnvironment({source:()=>({kind:'unknown'})});
    const hits=[];
    for(let i=0;i<100;++i) {
        const z=-i/60;
        const event=actor.step(1/60,{floor:[0,floorAt(0,z),z]});
        const impacts=event.impacts(sea);
        for(const {side,point,world} of event.landings) {
            const {toe,heel}=event.pose.feet[side];
            const [contact,raised]=i===84 ? [heel,toe] : [toe,heel];
            check(Math.abs(contact[2])<1e-6 && raised[2]>.021,`unexpected shoe pose at ${i}`);
            check(impacts.length===1,`missed shallow splash at ${i}: heel ${heel[2]}, toe ${toe[2]}`);
            check(point.every((v,k)=>v===contact[k]) && world.every((v,k)=>v===actor.frame.toWorld(contact)[k]),
                `wrong footprint at ${i}`);
            check(impacts[0].point[0]===contact[0] && impacts[0].point[1]===contact[1],`misplaced splash at ${i}`);
            check(!event.impacts(dry).length && event.impacts(missing)===null,'dry or missing water on descent');
            hits.push(i);
        }
    }
    check(hits.join()==='23,52,84',`descent contacts: ${hits}`);

    // A sampler can lose its terrain tile on the final sole query. Replay must
    // never double-advance the gait or report a stale landing on the next step.
    let loseTile=false, calls=0, stop=0;
    const sample=(x,z)=>{
        ++calls;
        if(loseTile && calls===stop) throw Error('tile unavailable');
        return floorAt(x,z);
    };
    const control=await createFootsteps({floorAt:sample});
    const faulty=await createFootsteps({floorAt:sample});
    const tick=(walker,i)=>walker.step(1/60,{floor:[0,floorAt(0,-i/60),-i/60]});
    for(let i=0;i<23;++i) { tick(control,i); tick(faulty,i); }
    calls=0;
    const landing=tick(control,23);
    stop=calls; calls=0; loseTile=true;
    let failure;
    try { tick(faulty,23); } catch (e) { failure=e; }
    check(stop>0 && failure?.message==='tile unavailable','did not exercise failed sole sample');
    loseTile=false;
    const retry=tick(faulty,23);
    check(retry.pose.phase===landing.pose.phase && JSON.stringify(retry.landings)===JSON.stringify(landing.landings),
        'failed final floor query advanced Motion');
    const next=tick(faulty,24);
    check(!next.landings.length && next.pose.phase===tick(control,24).pose.phase,'delayed footstep after retry');

    // On a downhill slope the lower point in world space can still be in the air.
    const frame=createFrame({origin:[15,3,7],unitsPerMetre:1/32});
    const hill=(x,z)=>3+.25*(z-7);
    const slope=await createFootsteps({frame,floorAt:hill});
    let heels=0;
    for(let i=0;i<100;++i) {
        const z=7-i*.4*frame.unitsPerMetre/60;
        const event=slope.step(1/60,{floor:[15,hill(15,z),z]});
        for(const {side,point} of event.landings) {
            const {toe,heel}=event.pose.feet[side];
            check(toe[2]<heel[2] && toe[2]+.25*toe[0]>.02 && Math.abs(heel[2]+.25*heel[0])<.006,'slope control');
            check(point.every((v,k)=>v===heel[k]),'chose airborne downhill toe');
            ++heels;
        }
    }
    check(heels===3,'missing downhill landings');
}
export async function test() {
    await verifySoleContacts();
    const all=[];
    for (const [scale,rate] of [[1,30],[.05,60],[8,120]]) {
        const origin=[18,4,-33];
        const frame=createFrame({origin,unitsPerMetre:scale});
        const sea=await createEnvironment({wakes:'grid',depth:.09,origin:[0,0,.06]});
        const actor=await createFootsteps({frame,floorAt:()=>4});
        const clock=createClock(), contacts=[];
        let peak=0;
        for (let i=0;i<rate*4;++i) {
            clock.advance(1/rate,(dt,id)=>{
                const pos=[18+id*scale*dt*1.15,4,-33];
                const step=actor.step(dt,{floor:pos,yaw:-Math.PI/2});
                check(Math.abs(step.follow[1]-id*dt*1.15)<1e-6,'input metres');
                const impacts=step.impacts(sea);
                check(impacts.length===step.landings.length,'missing wet footfalls');
                for(const foot of step.landings){
                    check(Math.abs(foot.world[1]-4)<scale*.005,'wrong floor height');
                    check(foot.world[0]>=17.99 && Math.abs(foot.world[2]+33)<scale*.4,'wrong facing');
                    contacts.push([id,foot.side]);
                }
                check(sea.step(dt,{id,impacts,follow:step.follow}),'clock and water ownership');
                for(const {point} of impacts) peak=Math.max(peak,sea.sample(...point,{wake:true}).aeration);
            });
        }
        check(contacts.length>4 && peak>.05,'no wet footsteps');
        check(contacts.every((a,i)=>!i || a[1]!==contacts[i-1][1]),'nonalternating contacts');
        all.push(contacts);
        const jumped=actor.step(1/60,{floor:[96,4,-33],yaw:.2});
        check(jumped.rebased && !jumped.landings.length && !jumped.impacts(sea).length,'portal left a ghost footfall');
        actor.reset();
        const dry=await createEnvironment({source:()=>({kind:'dry'})});
        const missing=await createEnvironment({source:()=>({kind:'unknown'})});
        let count=0;
        for(let i=0;i<100;++i) {
            const event=actor.step(1/60,{floor:[18,4,-33-scale*i/60],yaw:0});
            check(!event.impacts(dry).length,'dry floor splash');
            if(event.landings.length){
                check(event.impacts(missing)===null,'missing tile treated as dry');++count;
            }
        }
        check(count>1,'empty negative control');
        let retry=false;
        try{actor.step(1/60,{floor:[NaN,0,0]});}catch {retry=true;}
        check(retry,'invalid input');
    }
    check(all.every(route=>JSON.stringify(route)===JSON.stringify(all[0])),'display rate or scale changed contacts');
    return {landings:all[0].length,first:all[0][0][0],fastLandings:await route()};
}
