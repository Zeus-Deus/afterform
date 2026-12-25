import numpy as np,takes as K
from scipy.ndimage import gaussian_filter1d as G
from scipy.signal import find_peaks
def body(k):
    h,c,hd,a=K.manner(k);return h,np.concatenate([K.six(h),K.six(c),K.six(hd),*a],1)
def walk(name='walk'):
    k=K.take(name);B,leg=k['B'],k['leg'];_,o=body(k);fw=G(B[:,27,0]-B[:,28,0],1);pk,_=find_peaks(fw,distance=12,prominence=.25*np.ptp(fw));ph=np.full(len(B),np.nan)
    op,_=find_peaks(-fw,distance=12,prominence=.25*np.ptp(fw))
    for i,j in zip(pk[:-1],pk[1:]):
        m=op[(op>i)&(op<j)]
        if len(m)==1:ph[i:m[0]]=np.linspace(0,.5,m[0]-i,endpoint=False);ph[m[0]:j]=np.linspace(.5,1,j-m[0],endpoint=False)
    # On a treadmill the standing foot travels back at the belt's speed.
    vx=np.stack([np.gradient(G(B[:,j,0],1))*K.HZ for j in(27,28)],1);low=np.argmin(np.stack([B[:,31,2],B[:,32,2]],1),1);speed=-np.median(vx[np.arange(len(vx)),low]);period=np.median(np.diff(pk))/K.HZ
    # From the side, the body hides the far arm and the tracker guesses. Use the near arm, half a cycle later.
    vis=np.load(name+'.npz')['vis'];far,near=((21,27) if vis[:,[13,15]].mean()<vis[:,[14,16]].mean() else (27,21));good=~np.isnan(ph)
    w=2*np.pi*ph[good];H=np.stack([np.ones_like(w),np.sin(w),np.cos(w),np.sin(2*w),np.cos(2*w)],1);co=np.linalg.lstsq(H,o[good][:,near-3:near+3],rcond=None)[0]
    w=w+np.pi;H=np.stack([np.ones_like(w),np.sin(w),np.cos(w),np.sin(2*w),np.cos(2*w)],1);o[np.ix_(np.where(good)[0],range(far-3,far+3))]=(H@co)*np.array([1,-1,1,1,-1,1])
    foot=np.minimum(B[:,[29,31],2].min(1),B[:,[30,32],2].min(1));z=-G(foot,1);z=(z-np.mean(z))/leg
    ok=~np.isnan(ph);pel=np.stack([0*z,0*z,np.clip(z,-.05,.05)],1)
    lat=np.abs(B[:,27,1]-B[:,28,1]);lift=max(np.ptp(B[:,27,2]+z*leg),0)
    info=dict(speed=float(speed/leg),duty=.6,step=float(speed*period/2/leg),period=float(period),width=float(np.median(lat)/leg),lift=float(min(.16,.45*np.percentile(B[:,27,2]-np.percentile(B[:,27,2],10),97)/leg)),cycles=len(pk)-1)
    return ph[ok],np.full(ok.sum(),info['speed']),np.concatenate([pel,o],1)[ok],info
def dance(name):
    k=K.take(name,[1,0]);B,leg=k['B'],k['leg'];_,o=body(k);n=len(B)
    lat=G(np.linalg.norm((B[:,27]-B[:,28])[:,:2],axis=1),1.2);mn,_=find_peaks(-lat,distance=20,prominence=.3*np.ptp(lat));ph=np.full(n,np.nan)
    for i,j in zip(mn[:-1],mn[1:]):ph[i:j]=np.linspace(0,1,j-i,endpoint=False)
    # Before the first and after the last closing step, keep counting at the same tempo.
    per=np.median(np.diff(mn));a=np.arange(n);ph[:mn[0]]=((a[:mn[0]]-mn[0])/per)%1;ph[mn[-1]:]=((a[mn[-1]:]-mn[-1])/per)%1
    # The left foot stands throughout, so it is the fixed point in the room.
    hip=B[:,[23,24]].mean(1);pel=-(B[:,27]-hip);foot2=pel+(B[:,28]-hip);ctr=np.array([*np.median(pel[:,:2],0),0]);z=pel[:,2]
    p=np.stack([G(pel[:,0]-ctr[0],1.5),G(pel[:,1]-ctr[1],1.2),z-np.percentile(z,97)],1)/leg
    yaw=lambda h,t:np.unwrap(np.arctan2((B[:,t]-B[:,h])[:,1],(B[:,t]-B[:,h])[:,0]))
    F=[]
    for s,(an,h,t) in enumerate(((27,29,31),(28,30,32))):
        at=np.tile(-ctr[:2],(n,1)) if s==0 else G(foot2[:,:2]-ctr[:2],1.2,axis=0);y=yaw(h,t);y=np.full(n,np.median(y)) if s==0 else np.median(y)+np.clip(G(y-np.median(y),2),-.5,.5)
        l=0*y if s==0 else G(k['lift'][:,s],1);d=np.ones(n) if s==0 else G(k['down'][:,s].astype(float),1)
        F.append(np.stack([at[:,0]/leg,at[:,1]/leg,l/leg,y,d],1))
    info=dict(period=float(per/K.HZ),cycles=len(mn)-1,sway=float(np.ptp(p[:,1])),bounce=float(np.ptp(p[:,2])),reach=[float(np.ptp(F[1][:,0])),float(np.ptp(F[1][:,1]))])
    return ph,np.concatenate([p,o,*F],1),info
if __name__=='__main__':
    p,v,y,i=walk();print('walk',{a:round(b,2) for a,b in i.items()},y.shape)
    for d in('house','salsa'):p,y,i=dance(d);print(d,{a:np.round(b,2).tolist() for a,b in i.items()},y.shape,'nan',np.isnan(y).any(),'feet L',y[0,33:38].round(2),'R mean',y[:,38:43].mean(0).round(2))
