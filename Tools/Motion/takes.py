# Pose landmarks from one static-camera clip -> body directions and footwork the solver understands.
import numpy as np
from scipy.ndimage import gaussian_filter1d as G,median_filter
from scipy.interpolate import CubicSpline
HZ=30;C=np.array([[0,0,-1],[-1,0,0],[0,-1,0]],float) # camera -> +X towards the camera, +Y the image's left, +Z up
U=lambda v:v/np.maximum(np.linalg.norm(v,axis=-1,keepdims=True),1e-9)
def frame(f,u): # forward, right, up as columns
    f=U(f);r=U(np.cross(u,f));return np.stack([f,r,np.cross(f,r)],2)
def six(M):return np.concatenate([M[:,:,0],M[:,:,2]],1)
def take(name,face=None):
    d=np.load(name+'.npz');P=d['world']@C.T;I=d['image'];n=len(P);t=np.arange(n)/d['fps'];T=np.arange(0,t[-1],1/HZ)
    P=median_filter(P,(3,1,1));sig=np.full(33,.8);sig[13:23]=1.0;P=np.stack([G(P[:,j],sig[j],axis=0) for j in range(33)],1);I=np.stack([G(I[:,j],.7,axis=0) for j in range(33)],1)
    P=CubicSpline(t,P)(T);I=CubicSpline(t,I)(T);m=len(T)
    # Same subject throughout, so image height gives the scale of a pixel.
    leg=.5*np.mean(sum(np.linalg.norm(P[:,a]-P[:,b],axis=1) for a,b in((23,25),(25,27),(24,26),(26,28))))
    px=np.mean(np.linalg.norm(P[:,[11,12]].mean(1)-P[:,[27,28]].mean(1),axis=1))/np.mean(np.linalg.norm((I[:,[11,12]].mean(1)-I[:,[27,28]].mean(1))[:,:2],axis=1))
    # Contacts come from the picture itself: the camera does not move.
    down=[];lift=[]
    for a,h,q in((27,29,31),(28,30,32)):
        foot=I[:,[a,h,q],:2].mean(1);v=np.linalg.norm(np.gradient(G(foot,1.2,axis=0),axis=0),axis=1)*HZ*px
        y=I[:,[h,q],1].max(1);z=np.maximum(0,np.percentile(y,85)-y)*px;lift.append(z);down.append(median_filter(((v<.32)&(z<.045)).astype(np.uint8),5)>0)
    down=np.stack(down,1);lift=np.stack(lift,1)
    hl=P[:,24]-P[:,23];sl=P[:,12]-P[:,11]
    f=np.cross(hl+sl,[0,0,1.]);f=f[:,:2] if face is None else np.tile(face,(m,1)).astype(float);f=U(G(f,HZ*.6,axis=0)) if face is None else f
    Y=np.zeros((m,3,3));Y[:,0,0]=f[:,0];Y[:,0,1]=f[:,1];Y[:,1,0]=-f[:,1];Y[:,1,1]=f[:,0];Y[:,2,2]=1 # world -> body
    B=np.einsum('tij,tkj->tki',Y,P)
    return dict(B=B,I=I,px=px,leg=leg,down=down,lift=lift,T=T,yaw=np.unwrap(np.arctan2(f[:,1],f[:,0])),Y=Y)
def manner(k):
    B,leg=k['B'],k['leg'];hip=B[:,[23,24]].mean(1);sh=B[:,[11,12]].mean(1);up=U(sh-hip);z=np.array([0,0,1.])
    right=lambda a,b:U(B[:,b]-B[:,a])
    chest=frame(np.cross(right(11,12),up),up);hu=U(.45*up+.55*z);hips=frame(np.cross(right(23,24),hu),hu)
    ear=B[:,[7,8]].mean(1);hf=U(B[:,0]-ear);hr=right(7,8);head=frame(hf,np.cross(hf,hr))
    p=np.arcsin(np.clip(head[:,2,0],-1,1));c=np.median(p) # a nose sits below the ears: remove that, keep the nods
    Q=np.zeros_like(head);a=-c;axis=head[:,:,1];K=np.zeros((len(p),3,3));K[:,0,1]=-axis[:,2];K[:,0,2]=axis[:,1];K[:,1,0]=axis[:,2];K[:,1,2]=-axis[:,0];K[:,2,0]=-axis[:,1];K[:,2,1]=axis[:,0]
    def spin(a):return np.eye(3)+np.sin(a)*K+(1-np.cos(a))*(K@K)
    A,Bm=spin(a)@head,spin(-a)@head;head=A if abs(np.median(A[:,2,0]))<abs(np.median(Bm[:,2,0])) else Bm
    ci=np.transpose(chest,(0,2,1));arm=[]
    for s,e,w in((11,13,15),(12,14,16)):
        for x,y in((s,e),(e,w)):arm.append(U(np.einsum('tij,tj->ti',ci,B[:,y]-B[:,x])))
    return hips,chest,head,arm
if __name__=='__main__':
    for n,f in(('walk',None),('house',[1,0]),('salsa',[1,0])):
        k=take(n,f);h,c,hd,a=manner(k);print(n,'leg %.2f m, facing yaw %.0f..%.0f deg'%(k['leg'],*np.degrees([k['yaw'].min(),k['yaw'].max()])),'down L %.2f R %.2f'%tuple(k['down'].mean(0)),'chest up',c[:,:,2].mean(0).round(2),'chest fwd',c[:,:,0].mean(0).round(2),'head fwd',hd[:,:,0].mean(0).round(2),'arms',[x.mean(0).round(2).tolist() for x in a])
        lat=k['B'][:,27,1]-k['B'][:,28,1];fw=k['B'][:,27,0]-k['B'][:,28,0];print('   feet apart sideways %.2f..%.2f m, forward %.2f..%.2f'%(lat.min(),lat.max(),fw.min(),fw.max()));print('   L',''.join('_#'[int(x)] for x in k['down'][:,0]));print('   R',''.join('_#'[int(x)] for x in k['down'][:,1]))
