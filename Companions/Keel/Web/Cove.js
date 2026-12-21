// An illustrated profile. Only the sky, distant water, light flecks and birds are decorative.
// The two circles, rail and near waterline use the same local metres as the game.
function drawCove(canvas, handle) {
    const ctx=canvas.getContext('2d',{alpha:false}), plate=document.createElement('canvas');
    const sky=plate.getContext('2d',{alpha:false});
    let width=0,height=0,ratio=1,scale=1,mid=0,line=0,pose=null;
    const tau=Math.PI*2,ink='#143c3f',iron='#224c4d',shell='#ffeed0',sun='#fff2b6',orange='#d95725';
    const points=[]; // Keep the painted, wake-inclusive profile for paddle hits.
    let g=sky;
    function poly(points,fill,edge=null,lw=1){
        g.beginPath();for(let i=0;i<points.length;i+=2)g.lineTo(points[i],points[i+1]);
        if(fill){g.closePath();g.fillStyle=fill;g.fill()}
        if(edge){g.lineWidth=lw;g.strokeStyle=edge;g.stroke()}
    }
    function rect(x,y,w,h,fill,r=0){g.fillStyle=fill;if(!r){g.fillRect(x,y,w,h);return}g.beginPath();g.roundRect(x,y,w,h,r);g.fill()}
    function ellipse(x,y,rx,ry,c){g.fillStyle=c;g.beginPath();g.ellipse(x,y,rx,ry,0,0,tau);g.fill()}
    function stroke(x,y,u,v,c,t=1){poly([x,y,u,v],null,c,t)}
    function gradient(y,end,pairs){const b=g.createLinearGradient(0,y,0,end);for(const [k,c] of pairs)b.addColorStop(k,c);return b}
    function rand(i) {const r=Math.sin(i*42.361+5.3571)*45673.287;return r-Math.floor(r)}
    function hill(horizon,profile,fill,amp,seed){
        const pts=[0,horizon+2];
        for(let i=0;i<profile.length-2;i+=2){
            const x=profile[i],y=profile[i+1],w=profile[i+2]-x,h=profile[i+3]-y;
            const n=Math.max(2,Math.round(w*width/4));
            for(let j=0;j<n;j++){
                let a=j/n,noise=amp*(Math.sin((x+a*w)*87+seed)*.35+rand(j+seed+i*17)-.5);
                pts.push((x+a*w)*width,horizon-(y+a*h)*height+noise);
            }
        }
        pts.push(width,horizon-profile.at(-1)*height,width,horizon+2);poly(pts,fill);
    }
    function landscape(){
        g=sky;g.setTransform(ratio,0,0,ratio,0,0);g.lineCap='round';g.lineJoin='round';
        const w=width,h=height,far=h*.44,px=w*.75;
        rect(0,0,w,h,gradient(0,far,[[0,'#a8cdca'],[.46,'#e1d7b6'],[.82,'#ffc586'],[1,'#ffb075']]));
        const sunR=Math.min(.108*h,.086*w);
        ellipse(px,.257*h,sunR,sunR,sun);
        for(let k=0;k<15;k++){
            const x=w*rand(k+5),y=h*(.12+rand(2*k+3)*.255),size=(.035+rand(k+51)*.12)*w;
            poly([x-size,y,x-.25*size,y-1.6,x+.08*size,y-1.5,x+.3*size,y-3,x+size,y,x+.05*size,y+1],'#fff4cd68');
        }
        hill(far,[0,.145,.12,.195,.18,.127,.21,.157,.29,.136,.37,.056,.44,.113,.52,.063,.63,.089,.73,.027,.8,.075,.9,.119,1,.082],'#98a99a',2.2,45);
        hill(far,[0,.058,.17,.13,.24,.082,.32,.11,.4,.055,.43,.075,.5,.006,.56,.035,.61,.022,.73,.012,.82,.057,.92,.097,1,.095],'#74948b',2.9,19);
        hill(far,[0,.083,.061,.071,.11,.118,.165,.086,.2,.05,.22,.031,.265,.022,.32,-.008,.55,-.02,.76,-.003,.82,.014,.88,.056,.93,.062,1,.113],'#436e67',3.3,1);
        // The landmark has its own metre-independent scale: it sits on the far headland.
        const towerH=Math.min(h*.137,w*.09);
        g.save();g.translate(w*.114,h*.337);g.scale(towerH,towerH);
        rect(-.24,-.035,.62,.128,'#273f3f');rect(.092,-.26,.28,.27,'#f9d492');poly([.054,-.24,.16,-.37,.357,-.35,.44,-.24],'#9c492c');
        poly([-.134,.019,-.074,-.74,.07,-.74,.143,.019],'#ffedbf');poly([-.134,.019,-.074,-.74,0,-.74,.01,.019],'#c38f6a');
        poly([-.11,-.26,-.097,-.43,.101,-.43,.114,-.26],'#b54423');
        rect(-.125,-.764,.25,.044,ink);rect(-.078,-.927,.156,.162,ink);rect(-.043,-.887,.09,.08,sun);poly([-.127,-.925,0,-1.018,.126,-.925],ink);
        stroke(0,-1,0,-1.133,ink,.021);rect(-.03,-.103,.054,.126,ink);g.restore();
        for(let i=0;i<100;i++){
            const k=i*.033;let f=rand(i+182);let x=w*(i<49?f*.07:.888+.115*f),yr=far-h*(i<49?.06:.048+.062*f);
            let heightTree=h*(.017+.054*rand(i+823));poly([x-heightTree*.17,yr+5,x,yr-heightTree,x+heightTree*.17,yr+5],'#365f5b');
        }
        hill(far,[0,.072,.062,.047,.107,.04,.16,.022,.212,.013,.259,-.01,.75,-.01,.846,.012,.91,.022,1,.068],'#2d5954',2.4,8);
        rect(0,far,w,h-far,gradient(far,line+3,[[0,'#76a89b'],[.52,'#438e88'],[1,'#227772']]));
        for(let k=0;k<450;k++){
            const near=rand(k+105),x=rand(k+274)*w,y=far+near*(line-far),q=.1+near*.9;
            const glow=Math.abs(x-px)<sunR*(.15+1.6*rand(451+k));
            rect(x,y,(2+rand(k+641)*31)*q,.5+q*.5,glow?'#ffdb8bb8':k%4===0?'#26665c80':'#c3d5ab71');
        }
        // Fixed fine paper grain; independent of simulation ticks and retained across repaints.
        for(let i=0;i<Math.floor(w*h/48);i++)rect(w*rand(i),line*rand(i+606),.8,.85,i%2?'#303c3812':'#fff5cf25');
        g=ctx;
    }
    function fit(){
        const b=canvas.getBoundingClientRect();const d=Math.min(2,devicePixelRatio||1);
        const w=Math.max(1,Math.round(b.width)),h=Math.max(1,Math.round(b.height));
        if(width===w&&height===h&&ratio===d)return;
        width=w;height=h;ratio=d;mid=w/2;line=.658*h;scale=Math.max(.1,Math.min(w/4.25,h*.43));
        plate.width=canvas.width=Math.max(1,Math.round(w*d));plate.height=canvas.height=Math.max(1,Math.round(h*d));
        landscape();
    }
    function gull(x,y,s,phase){
        const a=s*(.25+.13*Math.cos(phase));g.beginPath();g.moveTo(x-s,y-a);g.quadraticCurveTo(x-.26*s,y-a,x,y);g.quadraticCurveTo(x+.26*s,y-a,x+s,y-a);g.lineWidth=Math.max(.9,s*.12);g.strokeStyle='#2d5250';g.stroke();
    }
    function float(x){
        const r=ferry.radiusM;
        g.save();g.translate(x,0);
        ellipse(0,0,r,r,'#0c353b');ellipse(0,0,r-.021,r-.021,'#a3b8a5');ellipse(0,0,r-.044,r-.044,'#365655');
        ellipse(0,0,r-.064,r-.064,gradient(-r,r,[[0,'#f7cf71'],[.49,'#eba743'],[.52,'#e69a36'],[1,'#ca6928']]));
        // Painted capacity marks, canvas cradle and a high fill cap instead of wheel-like hubs.
        for(const side of [-1,1]){
            const u=side*.216;
            poly([u-.024,-.298,u+.024,-.298,u+.024,.293,u-.024,.293],'#72562e');
            stroke(u,-.282,u,.28,'#ebc56b',.019);
            rect(u-.036,-.168,.072,.054,ink,.008);rect(u-.022,-.154,.044,.022,shell,.004);
        }
        ellipse(.1,-.162,.045,.045,iron);ellipse(.1,-.162,.032,.032,'#f3d87c');
        for(let i=-3;i<=3;i++)stroke(-.108,.047*i,-.108+(i%2?.052:.088),.047*i,'#654c26',.012);
        g.beginPath();g.arc(0,0,.279,-2.61,-1.48);g.strokeStyle='#ffdc87';g.lineWidth=.016;g.stroke();
        g.restore();
    }
    function craft(reading,target){
        const phi=reading.angle;
        g.save();g.translate(mid,line-reading.heave*scale);g.scale(scale,scale);g.rotate(phi);
        for(const side of [-1,1]){
            const x=side*ferry.arm;
            rect(x-.205,-.436,.41,.193,iron,.018);rect(x-.145,-.414,.29,.152,'#88a79b');
            poly([side*.18,-.368,side*.44,-.368,x,-.056,x,-.006,side*.81,-.006],ink);
            stroke(side*.31,-.34,x,-.026,'#5d8076',.018);
            float(x);
        }
        rect(-1.357,-.513,2.714,.146,ink,.032);rect(-1.32,-.491,2.64,.077,'#ae5c36',.013);
        rect(-1.319,-.491,2.638,.025,'#e89b59');
        for(let i=-6;i<=6;i++){stroke(i*.194-.005,-.484,i*.194-.005,-.422,'#743b25',.006);ellipse(i*.194+.028,-.452,.008,.008,shell)}
        rect(-1.29,-.536,2.58,.032,'#102f33',.012);rect(-1.285,-.542,2.57,.013,'#e6cd9c');
        for(const j of [-1,1]){
            const x=j*1.252;rect(x-.047,-.663,.094,.137,ink,.011);rect(x-.051,-.668,.102,.037,shell,.008);
            poly([x-.046,-.563,x+.046,-.625,x+.046,-.583,x-.046,-.526],orange);
            rect(1.34*j-.05,-.517,.1,.23,'#133037',.036);rect(1.34*j-.035,-.476,.07,.07,'#98a69a',.017);
        }
        if(Math.abs(target-reading.offset)>.025){
            stroke(target,-.52,target,-.353,'#f8f2cd',.017);poly([target-.062,-.345,target+.062,-.345,target,-.282],shell);
            if(Math.abs(target-reading.offset)>.26){
                g.save();g.setLineDash([.038,.036]);g.strokeStyle='#6d3626';g.lineWidth=.012;
                rect(target-.22,-.92,.44,.38,'#ffb86762',.018);g.stroke();g.restore();
            }
        }
        // Cargo is modelled as a point mass at the physical centre of the moving crate.
        g.translate(reading.offset,-ferry.height);
        const cw=.437, ch=.37;
        rect(-cw/2-.012,-ch/2-.012,cw+.024,ch+.024,'#763821',.026);
        rect(-cw/2,-ch/2,cw,ch,'#e65a22',.019);
        rect(-cw/2+.011,-ch/2+.004,cw-.022,.04,'#ff9850',.009);
        rect(-cw/2+.004,ch/2-.04,cw-.008,.04,'#ba411a',.009);
        for(const i of [-1,1]){rect(.15*i-.018,-ch/2,.037,ch,'#833c2d');rect(.15*i-.014,-ch/2,.021,ch,'#f1bc72');}
        rect(-.105,-.111,.21,.184,'#b73816',.014);
        for(let i=-1;i<2;++i)stroke(-.066,-.018+i*.041,.066,-.018+i*.041,'#ffefc5',.014);
        for(const i of [-1,1])poly([.288*i,-.039,.335*i,0,.288*i,.039],shell,ink,.006);
        g.restore();
        const cx=mid+scale*(reading.offset*Math.cos(phi)+ferry.height*Math.sin(phi));
        const cy=line+scale*(-reading.heave+reading.offset*Math.sin(phi)-ferry.height*Math.cos(phi));
        handle.style.left=cx+'px';handle.style.top=cy+'px';handle.style.width=(cw+.04)*scale+'px';handle.style.height=(ch+.05)*scale+'px';
        handle.style.transform=`translate(-50%,-50%) rotate(${phi}rad)`;
    }
    function paint(water,reading,target){
        points.length=0;
        fit();if(width<2||height<2)return;
        g=ctx;g.setTransform(1,0,0,1,0,0);g.drawImage(plate,0,0);g.setTransform(ratio,0,0,ratio,0,0);g.lineCap='round';g.lineJoin='round';
        const t=reading.timeS;pose=reading;
        const span=Math.min(width,height*1.7),d=Math.min(1,width/600);
        gull(width*.3+Math.sin(.19*t)*d*24,.21*height+Math.sin(.95*t)*3,8.2*d,3*t);
        gull(width*.35+Math.sin(.21*t)*d*32,.176*height+Math.cos(.9*t)*3,5.6*d,3*t+.9);
        gull(width*.269+Math.sin(.15*t)*d*25,.168*height+Math.cos(.7*t)*5,5*d,2*t+1.25);
        for(let k=0;k<48;++k){const p=rand(k+53),x=width*rand(k+417)+d*4*Math.sin(t*p*2+k);stroke(x,line-height*(.032+p*.18),x+d*(12+10*Math.sin(t*2+k)),line-height*(.032+p*.18),'#d0e9ce88',.78)}
        const n=Math.max(48,Math.min(290,Math.ceil(width/3.75)));
        for(let i=0;i<=n;i++){
            const x=i/n*width,s=water.sample((x-mid)/scale,0,0,{wake:true});
            if(s.kind!=='column')throw Error('Missing water surface in this profile');
            points.push(x,line-scale*s.surfaceM);
        }
        craft(reading,target);
        g.save();g.beginPath();g.moveTo(0,height);for(let i=0;i<points.length;i+=2)g.lineTo(points[i],points[i+1]);g.lineTo(width,height);g.closePath();g.clip();
        rect(0,0,width,height,gradient(line-height*.18,height,[[0,'#178b8594'],[.4,'#0e827bb9'],[1,'#0b4648fa']]));
        for(let i=0;i<20;i++){
            let x=(i/18-.05)*width+Math.cos(t*.32+i)*d*8;
            poly([x,line-height*.19,x+span*.046,line-height*.19,x-span*.066,height,x-span*.08,height],'#94dbb412');
        }
        for(let j=0;j<175;j++){
            let x=width*rand(j+701)+Math.sin(t*.51+j)*4,y=line+height*(.343*rand(j+93)+.006*Math.sin(t*.42+j));
            ellipse(x,y,.51+d*rand(j+22),.6+rand(j+311)*.65,'#d7f0c84b');
        }
        // Submerged rims remain visible through the tint. Arrows mark the two vertical reactions.
        const da=reading.angle;
        for(let i=0;i<2;i++){
            const side=i*2-1, x=mid+scale*ferry.arm*side*Math.cos(da),y=line+scale*(side*ferry.arm*Math.sin(da)-reading.heave);
            const idx=Math.round(x/width*n), surface=points[2*idx+1];
            const tip=Math.max(surface+Math.max(7,scale*.055),y+.08*scale);
            const head=Math.max(4,scale*.043);
            const len=scale*.31*Math.min(2,Math.max(0,reading.points[i].upN/(reading.weightN*.5)));
            if(len<2)continue;
            const end=Math.min(height-5,tip+len+head);
            stroke(x,end,x,tip+head,'#143e43',Math.max(4,scale*.038));stroke(x,end,x,tip+head,'#ffe4a0',Math.max(2.1,scale*.018));
            poly([x,tip,x-head,tip+head*1.72,x+head,tip+head*1.72],'#fff0bb','#70552c',.7);
        }
        g.restore();
        poly(points,null,'#19554f',3);poly(points,null,'#f1edbf',1.45);
        for(let i=2;i<points.length-2;i+=2){
            const x=points[i],y=points[i+1],foam=Math.abs(points[i+1]-points[i-1]);
            if(foam>1.3 || Math.sin(i*.59+t*1.5)>.84)stroke(x,y+3,x+Math.min(width*.018,11),y+3,'#c6ead290',1);
        }
    }
    function targetAt(clientX,clientY){
        const box=canvas.getBoundingClientRect(),phi=pose?.angle||0;
        const x=(clientX-box.left-mid)/scale,y=(clientY-box.top-line)/scale+(pose?.heave||0);
        return x*Math.cos(phi)+y*Math.sin(phi);
    }
    function waterAt(clientX,clientY){
        const box=canvas.getBoundingClientRect();
        if(!points.length||!box.width||!box.height)return null;
        const x=(clientX-box.left)*canvas.width/(box.width*ratio);
        const y=(clientY-box.top)*canvas.height/(box.height*ratio);
        if(x<0||x>width||y<0||y>height)return null;
        const n=points.length/2-1, i=2*Math.min(n-1,Math.floor(x/width*n));
        const t=(x-points[i])/(points[i+2]-points[i]);
        const surface=points[i+1]+t*(points[i+3]-points[i+1]);
        return y<surface ? null : (x-mid)/scale;
    }
    return {paint,targetAt,waterAt};
}
