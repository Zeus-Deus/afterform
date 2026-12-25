# 100STYLE walks -> what the solver calls a Manner, per frame, against its own step phase.
import os,zipfile,numpy as np,re,csv,io,sys
from scipy.spatial.transform import Rotation as R
from scipy.ndimage import gaussian_filter1d as G,median_filter
Z=zipfile.ZipFile(os.environ.get('WALKS_ZIP','100STYLE.zip'));cuts={r['STYLE_NAME']:r for r in csv.DictReader(io.StringIO(Z.read([n for n in Z.namelist() if n.endswith('Frame_Cuts.csv') and 'MACOSX' not in n][0]).decode()))}
def bvh(style,take):
    t=Z.read(f'100STYLE/{style}/{style}_{take}.bvh').decode();h,m=t.split('MOTION');names,off,par,order=[],[],[],[];st=[];end=False
    for l in h.split('\n'):
        w=l.split()
        if not w:continue
        if w[0] in('ROOT','JOINT'):names.append(w[1]);par.append(st[-1] if st else -1);cur=len(names)-1;off.append(None);order.append(None)
        elif w[0]=='End':cur=None
        elif w[0]=='{':st.append(cur)
        elif w[0]=='}':st.pop()
        elif w[0]=='OFFSET' and st[-1] is not None:off[st[-1]]=[float(x) for x in w[1:]]
        elif w[0]=='CHANNELS':order[st[-1]]=''.join(x[0] for x in w[2:] if x.endswith('rotation')).upper()
    L=m.strip().split('\n');dt=float(L[1].split()[-1]);D=np.array([np.fromstring(x,sep=' ') for x in L[2:]]);return names,np.array(par),np.array(off),order,dt,D
def fk(b):
    n,par,off,order,dt,D=b;T=len(D);P=np.zeros((T,len(n),3));Q=[None]*len(n)
    for i in range(len(n)):
        k=6+3*(i-1) if i else 3;q=R.from_euler(order[i],D[:,k:k+3],degrees=True)
        if par[i]<0:P[:,i]=D[:,:3];Q[i]=q
        else:P[:,i]=P[:,par[i]]+Q[par[i]].apply(off[i]);Q[i]=Q[par[i]]*q
    return P,Q
# BVH: Y up, Z forward, X left -> module +X forward, +Y right, +Z up
C=np.array([[0,0,1],[-1,0,0],[0,1,0]],float)
def conv(q):M=q.as_matrix();return np.einsum('ij,tjk,lk->til',C,M,C) # reflects handedness; kept as a matrix acting on module vectors
def six(M):return np.concatenate([M[:,:,0],M[:,:,2]],1) # forward and up axes
def take(style,which='FW'):
    b=bvh(style,which);n=b[0];P,Q=fk(b);ix=n.index;c=cuts[style];a,z=int(c[which+'_START']),int(c[which+'_STOP']);P=P@C.T
    hz=round(1/b[4]);leg=np.linalg.norm(b[2][ix('LeftKnee')])+np.linalg.norm(b[2][ix('LeftAnkle')])
    # Facing: the path of the hips, smoothed over a full step cycle; falls back to hip line when slow.
    hip=P[:,0];hl=P[:,ix('RightHip')]-P[:,ix('LeftHip')];f=np.stack([hl[:,1],-hl[:,0]],1);f/=np.linalg.norm(f,axis=1,keepdims=True);f=G(f,hz*.45,axis=0);f/=np.linalg.norm(f,axis=1,keepdims=True)
    v=np.gradient(G(hip[:,:2],hz*.25,axis=0),axis=0)*hz;speed=np.linalg.norm(v,axis=1);yaw=np.arctan2(f[:,1],f[:,0]);turn=np.gradient(np.unwrap(yaw))*hz
    Y=np.zeros((len(P),3,3));Y[:,0,0]=Y[:,1,1]=np.cos(yaw);Y[:,0,1]=-np.sin(yaw);Y[:,1,0]=np.sin(yaw);Y[:,2,2]=1;inv=np.transpose(Y,(0,2,1));L=lambda x:np.einsum('tij,tj->ti',inv,x)
    # Contacts from ankle/toe height and speed, then a phase that runs from one left strike to the next.
    con=[]
    for s in('Left','Right'):
        q=P[:,ix(s+'Toe')];an=P[:,ix(s+'Ankle')];sp=np.minimum(np.linalg.norm(np.gradient(G(q,2,axis=0),axis=0),axis=1),np.linalg.norm(np.gradient(G(an,2,axis=0),axis=0),axis=1))*hz
        con.append(median_filter((sp<np.maximum(18,.35*speed)).astype(np.uint8),int(hz*.13)|1)>0)
    st=[np.where(~k[:-1]&k[1:])[0]+1 for k in con];ph=np.full(len(P),np.nan);duty=[]
    for s in range(2):
        for i,j in zip(st[s][:-1],st[s][1:]):
            o=st[1-s][(st[1-s]>i)&(st[1-s]<j)]
            if s==0 and .5*hz<j-i<2.2*hz and len(o)==1:
                ph[i:o[0]]=np.linspace(0,.5,o[0]-i,endpoint=False);ph[o[0]:j]=np.linspace(.5,1,j-o[0],endpoint=False);duty.append(con[0][i:j].mean())
    # The centre of the two feet is where the solver thinks the body is.
    low=np.minimum(P[:,ix('LeftToe'),2],P[:,ix('RightToe'),2]);floor=np.percentile(low[a:z],5)
    mid=G((P[:,ix('LeftAnkle')]+P[:,ix('RightAnkle')])/2,hz*.33,axis=0);pel=hip-mid;pel[:,2]=hip[:,2]-floor
    M=lambda j:np.einsum('tij,tjk->tik',inv,conv(Q[ix(j)]));chest=M('Chest4')
    arm=[]
    for s in('Left','Right'):
        sh,el,wr=(P[:,ix(s+x)] for x in('Shoulder','Elbow','Wrist'));ci=np.transpose(chest,(0,2,1))
        for d in(el-sh,wr-el):d=L(d);d=np.einsum('tij,tj->ti',ci,d);arm.append(d/np.linalg.norm(d,axis=1,keepdims=True))
    rest=b[2][ix('LeftHip')];stand=leg+abs(rest[1])
    y=np.concatenate([L(np.stack([pel[:,0],pel[:,1],np.zeros(len(P))],1))[:,:2]/leg,((pel[:,2]-stand)/leg)[:,None],six(M('Hips')),six(chest),six(M('Head')),*arm],1)
    lat=np.abs(np.einsum('ti,ti->t',P[:,ix('LeftAnkle'),:2]-P[:,ix('RightAnkle'),:2],np.stack([-f[:,1],f[:,0]],1)));lift=P[:,ix('LeftAnkle'),2]-np.percentile(P[a:z,ix('LeftAnkle'),2],10)
    ok=np.zeros(len(P),bool);ok[a:z]=1;ok&=~np.isnan(ph)&(np.abs(turn)<1.6)
    step=[np.linalg.norm(hip[j,:2]-hip[i,:2])/leg/2 for i,j in zip(st[0][:-1],st[0][1:]) if a<i<z and .5*hz<j-i<2.2*hz];per=[(j-i)/hz for i,j in zip(st[0][:-1],st[0][1:]) if a<i<z and .5*hz<j-i<2.2*hz]
    info=dict(hz=hz,leg=leg,speed=float(np.median(speed[ok])/leg) if ok.any() else 0,duty=float(np.mean(duty)) if duty else 0,step=float(np.median(step)) if step else 0,period=float(np.median(per)) if per else 0,width=float(np.median(lat[ok])/leg) if ok.any() else 0,lift=float(np.percentile(lift[ok],97)/leg) if ok.any() else 0,frames=int(ok.sum()))
    return ph[ok],speed[ok]/leg,y[ok],info
if __name__=='__main__':
    S=sys.argv[1:]
    for s in S:
        p,v,y,i=take(s);print(s,{k:(round(x,2) if isinstance(x,float) else x) for k,x in i.items()},'z %.2f'%y[:,2].mean(),'hip fwd',y[:,3:6].mean(0).round(2),'chest up',y[:,12:15].mean(0).round(2),'headfwd',y[:,15:18].mean(0).round(2),'armL',y[:,21:24].mean(0).round(2),'armR',y[:,27:30].mean(0).round(2))
