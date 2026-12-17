"""Short, tapered fibres over the existing skinned cards. All dimensions in cm.
A front-to-crown chart avoids the whorl singularity, and a second chart follows
both temples. Ray queries fit every strand individually to the actual hairstyle.
"""
import numpy as np
from scipy.ndimage import gaussian_filter1d
from embreex.rtcore_scene import EmbreeScene
from embreex.mesh_construction import TriangleMesh


def layers(name,p,faces,mat,emit):
    is_mira=name=='Mira'
    eye=158.837 if is_mira else 172.235
    centre=np.array([0.,-5.0 if is_mira else -5.47,eye+1.1])
    rng=np.random.default_rng(12801 if is_mira else 12802)
    t=np.linspace(0,1,8)[None,:]
    envelope=np.sin(np.pi*t)
    def unit(a):return a/np.maximum(np.linalg.norm(a,axis=-1,keepdims=True),1e-8)
    def cast(tris):
        world=EmbreeScene(); mesh=TriangleMesh(world,p.astype('f'),tris.astype('i'))
        def hit(axes):
            v=axes.reshape(-1,3)
            _=mesh # preserve buffers until the final query
            dist=world.run((centre+23.*v).astype('f'),(-v).astype('f'),query='DISTANCE')
            return (23.-dist).reshape(axes.shape[:-1])
        return hit
    scalp,cut=[cast(faces[mat==k]) for k in (0,4)]

    def generate(region,groups,copies,sign=1.):
        total=groups*copies
        def group(low,high):return np.repeat(rng.uniform(low,high,(groups,1)),copies,axis=0)
        def noise(s):return rng.normal(0,s,(total,1))
        def turn(a,b):
            a,b=np.deg2rad(a),np.deg2rad(b)
            if region=='temple':
                return np.stack((np.sin(a)*np.cos(b),-np.cos(a)*np.cos(b),np.sin(b)),axis=-1)
            return np.stack((np.sin(a),-np.cos(a)*np.cos(b),np.cos(a)*np.sin(b)),axis=-1)
        # The guide is coherent for the locks in a group, but the individual
        # departures, heights, parting and width are independent.
        if region=='temple':
            a=group(49.8 if is_mira else 54.,79.)+noise(.93)
            b=group(-12.,22.5)+noise(1.05)
            da=group(9.,23.)+noise(1.6)
            db=group(2.,12.)+noise(1.9)
            a=sign*(a+t*da+envelope*(group(-2.,1.4)+noise(.48)))
            b=b+t*db+envelope*(group(-1.,2.)+noise(.57))
            lift=group(.055,.218 if is_mira else .24)
            width=group(.0061,.0135)
        else:
            if region=='frontal':
                a=group(-31.,32.5)+noise(.84)
                b=group(46.,61.)+noise(.97) if is_mira else group(29.,53.)+noise(.75)
            else:
                a=group(-49.,48.)+noise(1.24)
                b=group(55.,103.)+noise(1.32)
            if is_mira:
                da=.29*a+group(-2.,3.)+noise(1.43)
                db=group(16.,28.4)+noise(1.28)
            else:
                da=group(-18.,-7.5)+.113*a+noise(1.74)
                db=group(7.,20.2)+noise(2.19)
            a=a+t*da+envelope*(group(-2.2,2.1)+noise(.64))
            b=b+t*db+envelope*(group(-2.1,2.4)+noise(.58))
            lift=group(.08,.255 if is_mira else .31)
            width=group(.009,.021)
        frizz=(rng.random((total,1))>.93)
        # Low-amplitude strays follow the guide for most of their length.
        a+=envelope*np.sin(2.4*np.pi*t+noise(1.6))*(.175+.395*frizz)
        b+=envelope*np.sin(1.6*np.pi*t+noise(1.8))*(.13+.34*frizz)
        v=turn(a,b)
        card=cut(v); skin=scalp(v)
        ok=(card>6.35).all(1)&(skin>5.85).all(1)&(card>skin-.12).all(1)
        ok&=(card-skin).max(1)<3.15
        path=np.maximum(card,skin)
        radius=gaussian_filter1d(path,.69,axis=1,mode='nearest')
        lift=(lift+noise(.032)+frizz*.22).clip(.032,.475)
        radius=radius+lift*envelope**.81+.024
        # Both ends terminate inside supporting cards. Do not bridge deep
        # notches between locks; those produce floating lines at grazing angles.
        radius[:,0]=card[:,0]-.064
        radius[:,-1]=card[:,-1]-.072
        line=centre+radius[:,:,None]*v
        q=line[:,0];above=q[:,2]-eye
        if region=='temple':
            ok&=(abs(q[:,0])>6.25)&(q[:,1]>-8.94)&(line[:,-1,1]>q[:,1]+.35)
            ok&=(line[:,:,2].min(1)>eye-1.94)
        else:
            ok&=(above>5.44)&((q[:,1]>-8.9)|(above>(8.63 if is_mira else 5.79)))
        seg=np.diff(line,axis=1);dist=np.linalg.norm(seg,axis=2)
        ok&=(dist.max(1)<1.17)&(dist.min(1)>.069)
        ok&=(np.sum(unit(seg[:,1:])*unit(seg[:,:-1]),axis=2).min(1)>.52)
        ok&=(line[:,:,2].max(1)<(171.91 if is_mira else 186.85))
        ok&=(radius-path).max(1)<.627
        basis=unit(np.cross(v,np.gradient(line,axis=1)))
        widths=np.clip(width+noise(.002),.0056,.022)
        for k in np.flatnonzero(ok):emit(line[k],basis[k],float(widths[k,0]))
        print(name,region,sign,'accepted',int(ok.sum()),'of',total)
    generate('frontal',310,4)
    generate('crown',210,4)
    for side in (-1.,1.):generate('temple',112,4,side)
