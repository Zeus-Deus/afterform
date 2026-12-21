// An illustrated cross-section. The caller supplies the sphere; all displayed surface
// and bed heights are sampled from AfterformWater. Colour, particles and scenery are ours.
function harbour(canvas) {
    const ink='#102c35', ivory='#fff3d4', tau=2*Math.PI;
    const c=canvas.getContext('2d',{alpha:false});
    const back=document.createElement('canvas'), paper=document.createElement('canvas');
    let w=0,h=0,scale=0,ratio=0,mid=0,water=0;
    const fill=(g,path,col)=>{g.fillStyle=col;g.fill(path);};
    function shape(g,points,col) {
        const p=new Path2D();for(const [x,y] of points)p.lineTo(x,y);p.closePath();fill(g,p,col);
    }
    function disk(g,x,y,r,col,yr=r) {
        g.fillStyle=col;g.beginPath();g.ellipse(x,y,r,yr,0,0,tau);g.fill();
    }
    function line(g,x,y,u,v,col,size=1) {
        g.strokeStyle=col;g.lineWidth=size;g.beginPath();g.moveTo(x,y);g.lineTo(u,v);g.stroke();
    }
    function gradient(g,y0,y1,stops) {
        const paint=g.createLinearGradient(0,y0,0,y1);
        for (const [pos,col] of stops) paint.addColorStop(pos,col);
        return paint;
    }
    function backdrop() {
        let seed=1271;
        const random=()=>{seed=(1664525*seed+1013904223)>>>0;return seed/4294967296;};
        for(const target of [back,paper,canvas]) {
            target.width=Math.round(w*ratio);target.height=Math.round(h*ratio);
            // Fractional CSS extents round to whole backing pixels. Cover the last
            // pixel, too, or successive paused redraws keep blending into that edge.
            target.getContext('2d').setTransform(target.width/w,0,0,target.height/h,0,0);
        }
        const g=back.getContext('2d');
        const sky=gradient(g,0,.37*h,[[0,'#83bcbd'],[.47,'#e4d8ac'],[1,'#ffb57d']]);
        g.fillStyle=sky;g.fillRect(0,0,w,h);
        const sunX=w*.672,sunY=h*.218,rad=Math.min(w*.092,h*.115);
        disk(g,sunX,sunY,rad*1.72,'#ffe0ab39');disk(g,sunX,sunY,rad,'#ffefbb');
        // Broad paper-cut clouds, then smaller dragged brush marks.
        for(let i=0;i<22;i++) {
            const x=random()*w,y=(.03+.25*random())*h,length=w*(.034+random()*.185);
            if(x<w*.31 || (i%2 && x>w*.73))continue;
            const thickness=(.0015+random()*.007)*h;
            shape(g,[[x-length,y],[x,y-thickness],[x+.23*length,y],[x-.42*length,y+thickness*.5]],'#fff4cd77');
            for (let j=0;j<4;j++) {
                const k=y+random()*thickness*2;line(g,x-random()*length,k,x,k,'#ffeece44',.6);
            }
        }
        const horizon=h*.367;
        for(let i=0;i<3;i++) {
            const path=new Path2D();path.moveTo(0,horizon);
            for(let x=0;x<=w+4;x+=3) {
                const f=x/w;
                const amplitude=(.015+.009*i)+Math.pow(Math.abs(f-.60),1.32)*(.137-.021*i);
                const crest=amplitude* Math.max(.02,.58+.28*Math.sin(f*25+i*1.9)+.13*Math.sin(f*47+2.7*i)+.055*Math.cos(f*151+i)+.045*random());
                path.lineTo(x,horizon-h*crest+(i*.007*h));
            }
            path.lineTo(w,horizon);path.closePath();fill(g,path,['#af8275aa','#8e786fbd','#657574'][i]);
        }
        g.fillStyle='#70a59c';g.fillRect(0,horizon,w,h-horizon);
        for (let j=0;j<680;j++) {
            const x=random()*w,y=horizon+random()*h*.18;
            const shine=Math.abs(x-sunX)<rad*(.58+random()*.52);
            line(g,x,y,x+w*(.002+random()*.026),y,shine?'#fff1b7bb':(j%3?'#d1d8b260':'#24747a82'),.5+random()*1.7);
        }
        // Low offshore islands, breakwater and an operational red-and-cream light.
        for(const side of [0,1]) {
            g.save();if(side){g.translate(w,0);g.scale(-1,1);}
            const a=(side?.315:.23)*w;
            for(let i=0;i<3;i++) {
                const base=h*(.373+i*.019), extent=a*(1-i*.20);
                const z=h*(side?.12:.08)*(1-i*.14);
                const p=new Path2D();p.moveTo(0,base);
                for(let j=0;j<=32;j++) {
                    const u=j/32;
                    let k=Math.min(1,1.3*(1-u))*(.79+.1*Math.sin(u*19+i)+.10*random());
                    if (side && i===0 && u>=.29 && u<.56)k=.75;
                    p.lineTo(u*extent,base-z*k);
                }
                p.closePath();fill(g,p,['#38575a','#274c51','#153b43'][i]);
                for(let j=0;j<18;j++) {
                    let u=random()*.75,x=extent*u,y=base-z*random()*.35*(1-u);
                    shape(g,[[x,y],[x+.03*extent,y+4],[x-.032*extent,base]],'#e5ba7a30');
                }
            }
            g.restore();
        }
        g.save();g.translate(.856*w,.285*h);const unit=Math.min(w/810,h/390);g.scale(unit,unit);
        g.fillStyle=ink;g.fillRect(-21,-7,42,10);g.fillStyle=ivory;g.fillRect(-19,-8,38,7);
        shape(g,[[-22,-8],[0,-15],[22,-8]],'#993f2e');
        shape(g,[[-9,0],[-5.5,-47],[5.5,-47],[9,0]],'#fff3cb');
        shape(g,[[-7.6,-16],[-6.4,-32],[6.4,-32],[7.6,-16]],'#d35437');
        shape(g,[[1,0],[2,-47],[5.5,-47],[9,0]],'#50394154');
        g.fillStyle=ink;g.fillRect(-9,-47,18,3);g.fillRect(-6,-58,12,11);g.fillRect(-2,-7,4,7);g.fillRect(-1,-39,2,4);
        g.fillStyle='#fced9a';g.fillRect(-4,-56,8,7);line(g,0,-56,0,-49,ink);
        shape(g,[[-8,-58],[0,-65],[8,-58]],'#a7412e');line(g,0,-62,0,-70,ink);disk(g,0,-70,1.4,ink);
        for(const k of [-8,-5,5,8])line(g,k,-47,k,-51,ink,.8);line(g,-8,-51,8,-51,ink,.8);g.restore();
        for (const [f,y,k] of [[.375,.364,1],[.305,.37,.53]]) {
            const r=Math.min(w*.026,h*.039)*k;const x=w*f,b=h*y;
            shape(g,[[x,b-r*1.21],[x,b-2],[x-r*.76,b-2]],ivory);
            shape(g,[[x+r*.1,b-r*.83],[x+r*.1,b-2],[x+r*.6,b-2]],'#db6540');
            shape(g,[[x-r,b],[x+r*.91,b],[x+r*.64,b+2.6],[x-r*.69,b+2.6]],ink);
        }
        for (const [f,y,k] of [[.596,.111,10],[.535,.148,7],[.48,.21,5],[.712,.082,5]]) {
            if(w<780 && f<.53) continue;
            const x=w*f,a=y*h,r=k*Math.min(1,w/760);g.lineWidth=1.4;g.strokeStyle=ink;g.beginPath();g.moveTo(x-r,a);
            g.quadraticCurveTo(x-r*.31,a-2.5,x,a+2.2);g.quadraticCurveTo(x+r*.35,a-2.6,x+r,a-2);g.stroke();
        }
        // A single seeded film grain. No unclocked flicker in paused photos.
        const layer=paper.getContext('2d'), data=layer.createImageData(paper.width,paper.height);
        for(let i=0;i<data.data.length;i+=4) {
            const v=random()>.52?255:0;
            data.data[i]=data.data[i+1]=data.data[i+2]=v;data.data[i+3]=Math.floor(random()*18);
        }
        layer.putImageData(data,0,0);
    }
    function ball(y,r) {
        c.save();c.translate(mid,y);c.scale(r,r);
        // Eyesplice, cast collar and the enamel sphere. Radius matches the pontoon exactly.
        disk(c,0,-1.12,.166,ink);disk(c,0,-1.12,.086,'#cb8e53');
        c.fillStyle=ink;c.fillRect(-.225,-1.05,.45,.16);
        const sphere=new Path2D();sphere.arc(0,0,1,0,tau);
        c.save();c.clip(sphere);
        const a=c.createRadialGradient(.39,-.6,.01,.25,-.32,1.38);
        for (const [i,col] of [[0,'#fff6b8'],[.12,'#ffbc5f'],[.38,'#ff7b32'],[.64,'#df4425'],[.84,'#952b22'],[1,'#3f2528']])a.addColorStop(i,col);
        fill(c,sphere,a);
        const band=new Path2D('M-1.1 -.51 Q0 -.21 1.1 -.51L1.1 -.14Q0 .12 -1.1 -.14Z');
        const glaze=c.createLinearGradient(-1,0,1,0);glaze.addColorStop(0,'#a89675');glaze.addColorStop(.4,'#ffefc9');glaze.addColorStop(.85,'#fff9ce');glaze.addColorStop(1,'#eed598');fill(c,band,glaze);
        const seam=new Path2D('M-1.1 .2 Q0 .41 1.1 .2');c.strokeStyle='#5e251a98';c.lineWidth=.024;c.stroke(seam);
        for(let i=-4;i<=4;i++)disk(c,i*.217,.30-.088*(i/4)**2,.027,'#692823');
        disk(c,.39,-.61,.12,'#fff7ca92',.068);disk(c,.23,-.76,.04,ivory);
        c.restore();c.lineWidth=.022;c.strokeStyle='#623d2e';c.stroke(sphere);c.restore();
    }
    function loads({water:lift,weight},y,r) {
        // Both arrows have the same scale. Size the pair together during fast entries
        // so neither label nor arrow leaves the view, even on a narrow phone.
        const k=Math.min(h*.15/Math.max(500,Math.abs(lift),weight),.24);
        const shift=Math.min(w*.24,Math.max(34,r+15));
        c.save();c.lineCap='round';c.lineJoin='round';c.textAlign='center';
        for (const [name,N,side,col] of [['Water',lift,-1,'#82f8db'],['Weight',-weight,1,'#ffc075']]) {
            const x=mid+side*shift, tip=y-N*k;
            const dir=Math.sign(N),head=Math.min(8,Math.abs(N*k)*.55);
            line(c,mid+side*(r+4),y,x,y,'#113039b3',1.8);
            for(const [color,thickness] of [[ink,7],[col,3]]) {
                line(c,x,y,x,tip,color,thickness);
                if(head>1)for(const edge of [-1,1])line(c,x,tip,x+edge*head*.66,tip+dir*head,color,thickness);
                disk(c,x,y,thickness*.64,color);
            }
            const narrow=w<510,box=narrow?70:92,ht=narrow?39:47;
            const edge=narrow ? 9 : 6;
            const pos=Math.max(box/2+edge,Math.min(w-box/2-edge,x+side*(box/2+12)));
            // On narrow screens the tags share a line between 0 and −0.5 m,
            // clear of the ruler, while the two arrows continue to track the sphere.
            const cy=narrow?water+.25*scale:Math.min(h*.83,Math.max(h*.31,(tip+y)/2));
            c.fillStyle='#0c2e38ef';c.beginPath();c.roundRect(pos-box/2,cy-ht/2,box,ht,5);c.fill();
            c.font=(narrow?'11':'13')+'px "Liberation Sans",sans-serif';c.fillStyle=ivory;
            c.fillText(name,pos,cy-4);
            c.font='bold '+(narrow?'12':'15')+'px "Liberation Mono",monospace';c.fillStyle=col;
            c.fillText(Math.round(Math.abs(N))+' N',pos,cy+(narrow?11:15));
        }
        c.restore();
    }
    function draw(pool,obj) {
        const b=canvas.getBoundingClientRect(),d=Math.min(2,window.devicePixelRatio||1);
        if(!b.width || !b.height)return;
        if (w!==b.width || h!==b.height || ratio!==d) {
            w=b.width;h=b.height;ratio=d;mid=w*.513;water=h*.459;scale=h*.363;backdrop();
        }
        const t=pool.timeS,r=obj.radius*scale,y=water-obj.z*scale;
        const pixelWidth=Math.max(scale,w/8.9);
        const position=u=>obj.x+(u-mid)/pixelWidth;
        const surface=new Path2D(), bottom=new Path2D();
        const N=Math.max(60,Math.min(190,Math.ceil(w/5)));
        for (let j=0;j<=N;j++) {
            const u=j*w/N, x=position(u),q=pool.sample(x,0,0,{wake:true});
            if(q.kind!=='column')throw Error('Missing harbour sample');
            const top=water-q.surfaceM*scale;
            surface.lineTo(u,top);bottom.lineTo(u,top+q.depthM*scale);
        }
        const wet=new Path2D(surface);wet.lineTo(w,h);wet.lineTo(0,h);wet.closePath();
        const floor=new Path2D(bottom);floor.lineTo(w,h);floor.lineTo(0,h);floor.closePath();
        c.drawImage(back,0,0,w,h);
        c.save();c.clip(wet);
        c.fillStyle=gradient(c,.40*h,h,[[0,'#69ccbe'],[.2,'#299e9c'],[.54,'#126174'],[.93,'#103b4c'],[1,ink]]);
        c.fillRect(0,0,w,h);
        for(let i=0;i<15;i++) {
            const u=(i*.081+.02*Math.sin(t*.43+i))*w;
            shape(c,[[u,water-.11*h],[u+w*.042,water-.11*h],[u-.19*w,h],[u-.24*w,h]],i%2?'#f4ffc60a':'#d6fbb913');
        }
        for(let i=0;i<84;i++) {
            const u=w*((i*.654321+t*.004)%1),v=water+h*(.003+(i*.271931%1)*.34)+3*Math.sin(i+t*.53);
            disk(c,u,v,.53+(i%4)*.26,'#d1edd855');
        }
        for(let j=0;j<8;j++) {
            const k=(j*.087+.036*t)%1.3, u=w*(k-.19),v=h*(.607+.09*Math.sin(j*1.4+t*.6));
            const a=Math.min(w*.008,h*.014)*(1+.2*(j%3));
            if(Math.abs(u-mid)<2.1*r)continue;
            disk(c,u,v,a,'#103b4b92',a*.34);shape(c,[[u-a*.7,v],[u-a*1.47,v-a*.47],[u-a*1.47,v+a*.47]],'#103b4b92');
        }
        c.restore();
        fill(c,floor,'#123844');c.save();c.clip(floor);
        for(let i=0;i<155;i++) {
            const u=w*(i*.230981%1),v=h*(.75+(i*.76884%1)*.24),s=h*(.004+(i%9)*.0029);
            disk(c,u,v,s,i%3?'#23505a':'#487066',.52*s);
        }
        c.fillStyle=gradient(c,.8*h,h,[[0,'#0a293000'],[1,'#071f2deb']]);c.fillRect(0,0,w,h);c.restore();
        c.lineWidth=1.3;c.strokeStyle='#70a18e';c.stroke(bottom);
        const floorY=water-obj.bed*scale;
        disk(c,mid,floorY+1,r*1.18,'#071b28a1',r*.088);
        ball(y,r);
        c.save();c.clip(wet);
        c.fillStyle=gradient(c,water-.03*h,h,[[0,'#1b857b28'],[.72,'#063b5088'],[1,'#132b3366']]);c.fillRect(0,0,w,h);
        for(let i=0;i<19;i++) {
            const u=w*(.677+.089*Math.sin(i*1.66+t*.41)),v=water+5+i*2.7+3*Math.sin(i+t);
            line(c,u,v,u+Math.sin(7*i)*r*.9,v,'#fff4bf3e',1.45);
        }
        c.restore();c.strokeStyle='#efffd4e8';c.lineWidth=2.1;c.stroke(surface);
        // Water-entry flecks use a clocked analytic arc. They do not add another impulse.
        const age=t-obj.hitTime;
        if (age>=0 && age<.47)for(let i=0;i<25;i++) {
            const dz=(.75+1.54*(i*.733%1))*age-4.9033*age*age;
            if(dz<0)continue;
            const dx=(i%2?-1:1)*(.055+age*(.5+(i*.317%1)));
            disk(c,mid+dx*pixelWidth,water-dz*scale,1.05+(i%4)*.38,ivory);
        }
        for (let side=0;side<2;side++) for(let i=0;i<29;i++) {
            const left=w*(side?1:0),dir=side?-1:1,u=left+dir*(i*.161%1)*w*.19;
            const y0=water+h*(.323+.085*Math.cos(i*1.37)),a=Math.sin(i*3.46+t*.53)*9;
            c.beginPath();c.moveTo(u,h);c.quadraticCurveTo(u+dir*11,h*.898,u+a,y0);c.quadraticCurveTo(u+a+dir*14,h*.903,u+dir*11,h);c.fillStyle=i%2?'#142d37':'#17404a';c.fill();
        }
        // Scale is fixed in world metres even when the viewport changes.
        const ruler=w-(w<570?15:31);c.textAlign='right';c.font=(w<570?'10':'12')+'px "Liberation Mono",monospace';
        for(let i=0;i<=10;i++) {
            const u=water+i*.1*scale;
            line(c,ruler-(i%5?5:12),u,ruler,u,'#fff6daac',i%5?1:1.55);
            if(i%5===0){
                const label=i===0?'0 m':'−'+(i*.1).toFixed(1);
                c.lineWidth=3;c.strokeStyle='#103341bb';c.strokeText(label,ruler-17,u+3);
                c.fillStyle=ivory;c.fillText(label,ruler-17,u+3);
            }
        }
        c.drawImage(paper,0,0,w,h);
        if(obj.loads) loads(obj.loads,y,r);
        return {cx:mid,cy:y,diameter:2*r,pxPerM:scale};
    }
    return {draw};
}
