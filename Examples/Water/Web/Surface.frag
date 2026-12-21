#version 300 es
precision highp float;
precision highp sampler2D;
in vec2 uv;
out vec4 color;
uniform sampler2D coast, ripple, grain;
uniform vec2 extent, markerScale;
uniform float seconds, heave, rough;
uniform bool diagnostic;
const vec3 sand=vec3(.915,.835,.677);
vec2 beachUV(vec2 p){return (p+4.8)/vec2(19.2,9.6);}
// Match the solver's containing cell, not linearly filtered depth or past wetness.
bool covered(vec2 p){
    ivec2 cell=ivec2(beachUV(p)*vec2(textureSize(coast,0)));
    return texelFetch(coast,cell,0).y>=.001;
}
vec3 wake(vec2 p){
    if(!covered(p))return vec3(0.);
    float r=1./float(textureSize(ripple,0).x);
    return textureLod(ripple,(p/9.6+.5)*(1.-r)+r*.5,0.).rgb;
}
vec3 noise3(vec2 p){return texture(grain,p).xyz;}
vec4 surface(vec2 p){return textureLod(coast,beachUV(p),0.);}
float level(vec2 p){return surface(p).x+.01*wake(p).x;}
float heightColor(float h){return .5+.5*tanh(h*7.);}
void main(){
    vec2 p=vec2(uv.x-.5,.5-uv.y)*extent;
    vec4 s=surface(p);
    vec3 impact=wake(p);
    float t=seconds;
    float h=s.x+impact.x*.01;
    // Filtering a wet neighbour must not put water or foam on known terrain.
    bool water=covered(p);
    float depth=water?max(0.,s.y+impact.x*.01):0.;
    float wet=s.z;
    float turb=water?s.w:0.;
    vec3 col;
    if(diagnostic){
        vec3 elev=mix(vec3(.015,.16,.28),vec3(.085,.72,.675),heightColor(h));
        float topo=1.-smoothstep(.0,.06,abs(fract(h*20.+.5)-.5));
        vec3 bed=mix(vec3(.89,.71,.46),vec3(.50,.37,.25),wet);
        col=mix(bed,elev,smoothstep(.001,.008,depth));
        col+=topo*vec3(.13,.135,.10);
        col=mix(col,vec3(1,.97,.76),clamp(turb*3.+impact.b,0.,1.));
    }else{
        vec2 drift=vec2(t*.012,t*.004);
        vec3 n=noise3(p*.053), detail=noise3(p*.48), fines=noise3(p*2.15);
        float patches=.66*n.g+.25*detail.r+.09*fines.r;
        vec3 beach=sand*(.87+.28*patches+.13*(detail.b-.5)+.07*(fines.z-.5));
        beach*=1.-.33*wet;
        // The large surface is measured. Wind streaks and caustics are optical detail only.
        vec2 dir=mat2(.96,-.28,.28,.96)*p;
        vec3 a=noise3(dir*vec2(.040,.012)+drift*.64),b=noise3(dir*vec2(.10,.024)+drift.yx*.9),c=noise3(dir*.28-.6*drift);
        vec2 lines=vec2(sin(dir.x*24.+3.28*t+a.z*2.7+.3*sin(6.*dir.y)),sin(p.x*39.-4.7*t+dir.y*14.5+2.9*b.r));
        vec2 micro=rough*((a.xy-.5)*.107+(b.zy-.5)*.046+(c.xz-.5)*.019+lines*vec2(.024,.012));
        vec2 u=vec2(.046,0.);
        vec2 grad=water?vec2(level(p+u)-level(p-u),level(p+u.yx)-level(p-u.yx))/.092:vec2(0.);
        vec2 normal=grad+micro;
        vec2 q=p+normal*depth*.39;
        vec3 rock=noise3(q*.015),shell=noise3(q*.148), grit=noise3(.38*q);
        float seeds=.55*rock.x+.24*shell.y+.15*grit.y+.06*shell.z;
        float shoals=smoothstep(.55,.79,seeds)*smoothstep(.03,.25,depth);
        float sparkle=smoothstep(.51,.68,shell.r*.58+grit.r*.42);
        vec3 bottom=mix(sand*vec3(.96,.96,.93),vec3(.155,.225,.175),shoals);
        bottom*=.91+.14*grit.b+.08*sparkle;
        float focus=abs(noise3(q*.036+micro*.043-drift*.26).x-noise3(q*.079+micro*.052+drift*.51).z);
        bottom*=1.+rough*(.29*exp(-focus*19.)-.044)*smoothstep(.015,.31,depth);
        vec3 trans=exp(-depth*vec3(3.12,1.04,1.24));
        vec3 sea=mix(vec3(.0,.26,.34),vec3(.02,.50,.54),(1.-smoothstep(.2,.9,depth)));
        sea=sea*(1.-trans)+bottom*trans;
        float small=.39*n.x+.34*detail.g+.27*fines.r;
        sea+=vec3(.005,.033,.040)*small;
        sea=mix(sea,vec3(.05,.70,.70),.15+.18*smoothstep(.12,.42,depth));
        float sheen=clamp(.035+max(0.,-normal.y)*.28+.065*a.z,0.,.26);
        sea=mix(sea,vec3(.71,.95,1.),sheen);
        vec2 sun=vec2(.024,-.067)+p*vec2(.0065,.011);
        float dot2=dot(normal-sun,normal-sun);
        sea+=rough*vec3(1.,.945,.84)*(.51*exp(-dot2*6800.)+.054*exp(-dot2*440.));
        float edgeDepth=depth+(.014*(n.x-.5)+.009*(detail.g-.5)+.004*(fines.g-.5))*min(1.,depth*117.);
        col=mix(beach,sea,smoothstep(.001,.019,edgeDepth));
        float waterEdge=smoothstep(.0008,.013,edgeDepth)*(1.-smoothstep(.011,.081,edgeDepth));
        float bubbles=noise3(p*.45+drift*2.+normal*.04).r*.5+fines.r*.32+detail.z*.18;
        float white=rough*waterEdge*.68+min(1.,turb*3.8)+impact.b*.82;
        float lather=smoothstep(.62,1.,bubbles+.62*white)*smoothstep(.002,.006,depth);
        col=mix(col,vec3(.948,.991,.935),clamp(.39*white+.86*lather*min(1.,white*3.),0.,1.));
        float separation=abs(grad.x)+abs(grad.y);
        col+=rough*vec3(.11,.12,.08)*smoothstep(.25,.68,separation)*detail.g;
        col*=1.-.045*dot(uv-.5,uv-.5);
    }
    // The marker is circular even when the map is fitted non-uniformly.
    vec2 delta=(p-vec2(1.35,-.85))*markerScale;
    float dist=length(delta);
    float radius=.125+.015*clamp(heave,-.2,.25);
    float aa=max(fwidth(dist),.003);
    vec2 shadow=delta+vec2(.055,-.081)+vec2(heave*.09,-heave*.08);
    col*=1.-.46*exp(-dot(shadow,shadow)*65.);
    col+=.13*exp(-pow(abs(dist-.147)/.014,2.));
    vec3 ball=normalize(vec3(delta/radius,sqrt(max(0.,1.-pow(dist/radius,2.)))));
    vec3 light=normalize(vec3(.33,-.55,.91));
    vec3 paint=mix(vec3(1.,.325,.047),vec3(1.,.905,.689),1.-smoothstep(.06,.13,abs(ball.x+ball.y*.47-.21)));
    paint*=.42+.69*max(dot(ball,light),0.);
    paint+=.5*pow(max(0.,dot(ball,normalize(light+vec3(0,0,1)))),38.);
    col=mix(col,paint,1.-smoothstep(radius-aa,radius+aa,dist));
    color=vec4(clamp(col,0.,1.),1.);
}
