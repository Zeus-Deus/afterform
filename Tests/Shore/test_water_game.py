"""Run the portable game module with no DOM, no renderer, and no server."""

import argparse
import base64
import math
import os
import shutil
from pathlib import Path

from playwright.sync_api import sync_playwright

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("module", type=Path)
args = parser.parse_args()
if not __debug__:
    parser.error("Assertions must be enabled")
assert args.module.is_file(), "Missing standalone AfterformWater.mjs"
payload = args.module.read_text()
assert "LLVM Exceptions" in payload and "musl as a whole is licensed" in payload, "Missing runtime notices"
url = "data:text/javascript;base64," + base64.b64encode(payload.encode()).decode()
with sync_playwright() as pw:
    browser = pw.chromium.launch(
        executable_path=os.getenv("CHROMIUM") or shutil.which("chromium"),
        headless=True,
        args=["--disable-background-networking", "--disable-extensions", "--no-first-run", "--disable-gpu"],
    )
    page = browser.new_page(offline=True)
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on(
        "request",
        lambda req: errors.append(req.url[:100]) if req.url.startswith(("http:", "https:")) else None,
    )
    # The *caller* integrates its own object: one floating load, no automatic ticks.
    result = page.evaluate(
        """async url=>{
        const {createShoal,apiVersion}=await import(url);
        if(apiVersion!==1)throw Error('wrong API version');
        const a=await createShoal({sea:'calm',detail:'low'}),b=await createShoal({sea:'calm',detail:'high'});
        const test=(cond,why)=>{if(!cond)throw Error(why)};
        test(!a.marker && !b.marker,'Ghost buoy requested in game mode');
        test(a.timeS===0 && a.grid.width===64 && b.grid.width===144,'independent shapes');
        test(a.sample(-5,0).kind==='unknown' && a.sample(-4.3,0).kind==='dry','wrong coverage');
        test(a.sample(-4.8,0).kind==='dry' && a.sample(.4,-4.8).kind==='column' && a.sample(14.4,0).kind==='unknown','grid edges');
        // Classification must precede conversion to float centimetres. A wrong cell can
        // still give a plausible force, so give adjacent cells distinct exact depths.
        const flat=await createShoal({detail:'low',sea:'calm',bed:()=>-1});
        const outside=flat.sphere(-4.8000001,0,-.4,.1),inside=flat.sphere(14.3999999,0,-.4,.1);
        test(outside.kind==='unknown' && outside.forceN.every(x=>x===0) &&
             inside.kind==='column' && inside.forceN[2]>40,'half-open loads: '+JSON.stringify([outside,inside]));
        function adjacent(x,direction){
            if(x===0)return direction*Number.MIN_VALUE;
            const value=new Float64Array([x]);
            new BigUint64Array(value.buffer)[0]+=BigInt(Math.sign(x)*direction);
            return value[0];
        }
        for(const detail of ['low','medium','high']){
            const lake=await createShoal({detail,sea:'calm',bed:(x,y)=>-1-(x+y)/32});
            const {width,height,cellM}=lake.grid;
            for(const vertical of [false,true]){
                const count=vertical?height:width;
                const at=p=>vertical?lake.sample(0,p):lake.sample(p,0);
                for(let i=0;i<=count;i++){
                    // Faces in metres, rounded once (not accumulated from the lower bound).
                    const face=(i-width/4)*96/(5*width);
                    for(const p of [adjacent(face,-1),face,adjacent(face,1)]){
                        const j=p<face?i-1:i, sample=at(p);
                        const expected=j<0||j>=count ? 'unknown' : at((j+.5-width/4)*cellM).depthM;
                        test((sample.depthM??sample.kind)===expected,`${detail} ${vertical?'y':'x'}=${p} expected ${expected}`);
                    }
                }
            }
            test(lake.timeS===0,'edge reads advanced clock');
        }
        const shore=await createShoal({detail:'low',sea:'calm'});
        const land=adjacent(-2.4,-1);
        test(shore.sample(land,.2).kind==='dry' && !shore.splash(land,.2) && !shore.drag(land,.2),'dry side admitted');
        test(shore.sample(-2.4,.2).kind==='column' && shore.splash(-2.4,.2) && shore.drag(-2.4,.2),'wet face rejected');
        shore.step();
        test(shore.sample(-2.4,.2,0,{wake:true}).surfaceM>.02,'face wake moved away from its world position');
        // A held paddle must stay on the selected side even when the location
        // rounds onto a wall in float centimetres at the next solver tick.
        const pier=await createShoal({detail:'low',sea:'calm',bed:x=>x<0?-1:null});
        const beside=adjacent(0,-1);
        test(!pier.drag(0,0) && pier.drag(beside,0) && pier.drag(beside,.1),'paddle crossed wall');
        pier.step();
        test(pier.sample(-.2,.2,0,{wake:true}).surfaceM>0,'paddle lost at wall on tick');
        const first=a.sample(.45,.1,-.12), air=a.sample(.45,.1,.4), bed=a.sample(.45,.1,-2);
        test(first.kind==='column' && first.inside && !air.inside && !bed.inside,'air/water/ground');
        test(first.depthM>.25 && first.depthM<.5 && Math.abs(first.surfaceM)<1e-6,'SI height');
        test(first.normal[2]>.9999 && Math.abs(first.immersionM-.12)<1e-5,'normal/head');
        const half=a.sphere(.45,.1,0,.1), dry=a.sphere(-4.3,0,0,.1);
        test(half.immersed===.5 && dry.kind==='dry' && dry.forceN.every(x=>x===0),'sphere wet fraction');
        test(a.sphere(.45,.1,0,.1,{vx:1}).forceN[0]<0,'drag sign');
        test(a.sphere(.4,0,-.12,.00001).immersed===1,'minimum valid metre radius lost at cm conversion');
        test(a.timeS===0 && b.timeS===0,'read advanced clock');
        const saved=JSON.stringify(first);
        test(!a.splash(-4.3,0) && a.splash(.4,0,1.8),'wet-only impact');
        a.step();
        const base=a.sample(.4,0),wake=a.sample(.4,0,0,{wake:true});
        test(Math.abs(base.surfaceM)<1e-6 && wake.surfaceM>.002 && wake.velocityMS[2]>0, 'overlay not isolated');
        test(a.sphere(.4,0,0,.1,{wake:true}).forceN[2]>half.forceN[2], 'wake did not reach gameplay');
        test(b.timeS===0 && JSON.stringify(first)===saved && a.timeS===1/60,'memory leak across instances');
        let z=.12,v=0,highest=-Infinity,lowest=Infinity;
        const mass=500*(4/3)*Math.PI*.1**3;
        for(let i=0;i<360;i++){
            const f=b.sphere(.4,0,z,.1,{vz:v});
            v+=(f.forceN[2]/mass-9.80665-2*v)/60;z+=v/60;
            lowest=Math.min(z,lowest);highest=Math.max(z,highest);b.step();
        }
        test(lowest<-.025 && highest>.09 && Math.abs(z)<.0015 && a.timeS===1/60,'body did not settle independently');
        test(b.timeS===6 && b.sample(.4,0,0,{wake:true}).surfaceM===0,'unrequested mooring wake');
        let invalid=0;
        for(const call of [()=>a.step(-1),()=>a.step(1.5),()=>a.step(121),()=>a.step(0),()=>a.sample(NaN,0),
               ()=>a.sphere(.4,0,0,-.1),()=>a.sphere(0,0,0,.1,{vy:Infinity}),()=>createShoal({detail:'oops'}),
               ()=>createShoal({marker:1}),()=>createShoal({sea:'storm'}),()=>a.splash(0,0,NaN)]){
            try{await call()}catch(error){if(error instanceof RangeError||error instanceof TypeError)invalid++;else throw error}
        }
        test(invalid===11 && a.timeS===1/60,'invalid data changed a station');
        let calls=0;
        const pond=await createShoal({sea:'calm',detail:'low',bed:(x,y)=>{
            calls++;return x>0&&y>0?null:y<0?-.75:-.4;
        }});
        test(calls===64*32 && pond.sample(-4.3,1).kind==='column','ignored project-owned terrain');
        test(pond.sample(.6,.5).kind==='dry' && !pond.splash(.6,.5),'solid cell became a disturbance');
        const centre=pond.sample(.6,-.5,-.4);
        test(centre.depthM===.75 && centre.inside && Math.abs(centre.surfaceM)<1e-5,'custom bed units or axes');
        pond.step(120);
        test(calls===64*32 && Math.abs(pond.sample(.6,-.5).surfaceM)<1e-5,'callback escaped setup or lake drifted');
        let blocked=0;
        for(const bed of [false,()=>NaN,()=>Infinity,()=>1e8,()=>({}),()=>null]){
            try{await createShoal({sea:'calm',marker:true,bed})}catch(err){blocked++}
        }
        test(blocked===6,'accepted bad terrain or a dry buoy mount');
        async function stroke(stride){
            const lake=await createShoal({detail:'medium',sea:'calm'});
            test(lake.splash(-1.5,0,1.7) && lake.drag(-1.5,0),'no water under the paddle');
            for(let t=stride;t<=24;t+=stride){
                test(lake.drag(-1.5+.041*t,0),'missed wet stroke');
                lake.step(stride);
            }
            lake.lift();
            test(lake.timeS===.4,'stroke timing');
            return Array.from({length:61},(_,i)=>lake.sample(-2+.03*i,0,0,{wake:true}).surfaceM);
        }
        const high=await stroke(1);
        test(Math.max(...high)>.02 && Math.min(...high)<-.01,'weak reference stroke');
        for(const stride of [2,3,4,6]){
            const slow=await stroke(stride);
            test(high.every((v,i)=>Math.abs(v-slow[i])<.00002),'wake changed with input cadence: '+stride);
        }
        const c=await createShoal({marker:true});c.step(120);
        test(c.timeS===2 && Number.isFinite(c.marker.z) && Math.abs(c.marker.z)>.0001,'explicit marker');
        return [half.forceN[2],first.pressurePa,lowest,z,wake.surfaceM];
    }""",
        url,
    )
    assert not errors, errors[:2]
    browser.close()
assert math.isclose(result[0], 1000 * 9.80665 * 2 / 3 * math.pi * 0.1**3, rel_tol=1e-5)
assert math.isclose(result[1], 1000 * 9.80665 * 0.12, rel_tol=1e-5)
print(
    "PASS offline game: isolated clocks, query coverage and SI loads, wake opt-in; half N / pressure Pa / low m / final m / crest m",
    result,
)
