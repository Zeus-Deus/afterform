import torch,numpy as np,json,time,sys
import walks as D
torch.manual_seed(7);torch.set_num_threads(10)
S=['Neutral','Drunk','Old','Depressed','Proud','Angry','Zombie','Rushed','Heavyset','Strutting','HandsInPockets','LimpLeft','March','Tiptoe','Robot','Crouched','ArmsFolded','LeanBack','WiggleHips','SwingShoulders','OnPhoneLeft','Stiff','Monk','Superman','Casual']
raw={};info={}
import clips
def load(s):
    if s!='Casual':return D.take(s,'FW')
    p,v,y,i=clips.walk();i.update(leg=1.,frames=len(p),hz=30);return p,v,y,i
for s in S:raw[s]=[load(s)];info[s]=raw[s][0][3]
from scipy.spatial.transform import Rotation as R
def mats(y,i):f=y[:,i:i+3];u=y[:,i+3:i+6];return np.stack([f,np.cross(u,f),u],2)
N=raw['Neutral'][0][2];hm=mats(N,15).mean(0);U,_,V=np.linalg.svd(hm);hm=U@V;z0=N[:,2].mean()+.006
B=[]
for k,s in enumerate(S):
    for p,v,y,_ in raw[s]:
        y=y.copy()
        if s=='Casual':B.append((np.full(len(p),k),p,v,y));continue
        m=mats(y,15)@hm.T;y[:,15:18]=m[:,:,0];y[:,18:21]=m[:,:,2];y[:,2]-=z0;y[:,0]-=0;B.append((np.full(len(p),k),p,v,y))
KN=36;W=4;off=0;ki=[];kf=[]
for b in B:
    t=np.arange(len(b[0]))/KN;ki.append(off+t.astype(int));kf.append(t%1);off+=int(t[-1])+2
ki=torch.tensor(np.concatenate(ki));kf=torch.tensor(np.concatenate(kf).astype('f'))[:,None]
K=np.concatenate([b[0] for b in B]);P=np.concatenate([b[1] for b in B]);SP=np.concatenate([b[2] for b in B]);Y=np.concatenate([b[3] for b in B]).astype('f')
# Hold out the last fifth of every take: same person and style, steps the network never saw.
test=np.zeros(len(K),bool)
for k in range(len(S)):i=np.where(K==k)[0];test[i[int(.8*len(i)):]]=1
mu=Y[~test].mean(0);sd=Y[~test].std(0)+.02
def feats(p,v):
    w=2*np.pi*p;return np.stack([np.sin(w),np.cos(w),np.sin(2*w),np.cos(2*w),np.sin(3*w),np.cos(3*w),v-1],1).astype('f')
X=torch.tensor(feats(P,SP));T=torch.tensor((Y-mu)/sd);Kt=torch.tensor(K);tr=torch.tensor(np.where(~test)[0]);te=torch.tensor(np.where(test)[0]);E=8
class Net(torch.nn.Module):
    def __init__(s):
        super().__init__();s.e=torch.nn.Parameter(.4*torch.randn(len(S),E));s.a=torch.nn.Linear(7+E+W,96);s.z=torch.nn.Parameter(.01*torch.randn(off,W));s.b=torch.nn.Linear(96,96);s.c=torch.nn.Linear(96,Y.shape[1])
    def code(s,b):return s.z[ki[b]]*(1-kf[b])+s.z[ki[b]+1]*kf[b]
    def forward(s,x,k,noise=0,z=None):
        e=s.e[k];e=e+noise*torch.randn_like(e) if noise else e;h=torch.tanh(s.a(torch.cat([x,e,torch.zeros(len(x),W) if z is None else z],1)));return s.c(torch.tanh(s.b(h))+h)
n=Net();o=torch.optim.AdamW(n.parameters(),3e-3,weight_decay=2e-3);steps=5000;sch=torch.optim.lr_scheduler.OneCycleLR(o,6e-3,total_steps=steps);t0=time.time()
w=torch.tensor(1/np.bincount(K[~test])[K[~test]]);
for i in range(steps):
    b=tr[torch.multinomial(w,1024,True)];z=n.code(b);z=z*(torch.rand(len(b),1)>.35);l=((n(X[b],Kt[b],.05,z)-T[b])**2).mean()+.004*(z**2).mean();o.zero_grad();l.backward();o.step();sch.step()
    if i%1500==0 or i==steps-1:
        with torch.no_grad():print(i,'train %.3f held out %.3f'%(l.item(),((n(X[te],Kt[te])-T[te])**2).mean().item()),'%.0fs'%(time.time()-t0),flush=True)
def ang(a,b):return np.degrees(np.arccos(np.clip((a*b).sum(1)/np.linalg.norm(a,axis=1)/np.linalg.norm(b,axis=1),-1,1)))
with torch.no_grad():O=n(X,Kt).numpy()*sd+mu
avg=np.array([Y[(K==0)&~test].mean(0)])
print('mean bone direction error on held-out steps, degrees (network | everyone walks Neutral)')
i0=(K==0);NO={}
with torch.no_grad():Z0=n(X,torch.zeros_like(Kt)).numpy()*sd+mu
for k,s in enumerate(S):
    m=test&(K==k);g=[3,12,15,21,24,27,30];print('%-15s %5.1f | %5.1f  frames %d'%(s,np.mean([ang(O[m][:,j:j+3],Y[m][:,j:j+3]).mean() for j in g]),np.mean([ang(Z0[m][:,j:j+3],Y[m][:,j:j+3]).mean() for j in g]),m.sum()),{a:round(float(info[s][a]),2) for a in('speed','duty','step','width','lift')})
q=lambda x:x.detach().numpy().astype('f')
spread=[];
with torch.no_grad():
    for k in range(len(S)):
        c=n.code(tr[Kt[tr]==k]);spread.append(c.std(0).numpy())
print('variation per style',dict(zip(S,np.round([x.mean() for x in spread],2).tolist())))
np.savez('style.npz',spread=np.array(spread,'f'),e=q(n.e),W0=q(n.a.weight),B0=q(n.a.bias),W1=q(n.b.weight),B1=q(n.b.bias),W2=q(n.c.weight),B2=q(n.c.bias),mu=mu,sd=sd,names=np.array(S),info=json.dumps({s:{a:float(b) for a,b in info[s].items()} for s in S}))
print('numbers in the network',sum(p.numel() for k,p in n.named_parameters() if k!='z'))
