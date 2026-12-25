# Dances share one small network: a beat, a dance code, and a slow personal variation.
import torch,numpy as np,json,sys,clips
torch.manual_seed(3);torch.set_num_threads(10)
S=sys.argv[1:] or ['house','salsa'];raw=[clips.dance(s) for s in S]
K=np.concatenate([np.full(len(r[0]),i) for i,r in enumerate(raw)]);P=np.concatenate([r[0] for r in raw]);Y=np.concatenate([r[1] for r in raw]).astype('f');W,E,H,KN=6,8,96,10
off=0;ki=[];kf=[]
for r in raw:t=np.arange(len(r[0]))/KN;ki.append(off+t.astype(int));kf.append(t%1);off+=int(t[-1])+2
ki=torch.tensor(np.concatenate(ki));kf=torch.tensor(np.concatenate(kf).astype('f'))[:,None]
mu=Y.mean(0);sd=Y.std(0)+.02;w=2*np.pi*P;X=torch.tensor(np.stack([np.sin(w),np.cos(w),np.sin(2*w),np.cos(2*w),np.sin(3*w),np.cos(3*w),0*w],1).astype('f'));T=torch.tensor((Y-mu)/sd);Kt=torch.tensor(K)
class Net(torch.nn.Module):
    def __init__(s):super().__init__();s.e=torch.nn.Parameter(.4*torch.randn(len(S),E));s.z=torch.nn.Parameter(.01*torch.randn(off,W));s.a=torch.nn.Linear(7+E+W,H);s.b=torch.nn.Linear(H,H);s.c=torch.nn.Linear(H,Y.shape[1])
    def code(s):return s.z[ki]*(1-kf)+s.z[ki+1]*kf
    def forward(s,x,k,z,noise=0):e=s.e[k];e=e+noise*torch.randn_like(e);h=torch.tanh(s.a(torch.cat([x,e,z],1)));return s.c(torch.tanh(s.b(h))+h)
n=Net();o=torch.optim.AdamW(n.parameters(),4e-3,weight_decay=2e-3);N=4000;sch=torch.optim.lr_scheduler.OneCycleLR(o,6e-3,total_steps=N)
for i in range(N):
    z=n.code();z=z+.12*torch.randn_like(z);z=z*(torch.rand(len(z),1)>.2);l=((n(X,Kt,z,.05)-T)**2).mean()+.01*(z**2).mean();o.zero_grad();l.backward();o.step();sch.step()
with torch.no_grad():
    z=n.code();O=n(X,Kt,z).numpy()*sd+mu;O0=n(X,Kt,0*z).numpy()*sd+mu;spread=np.array([z[Kt==k].std(0).numpy() for k in range(len(S))],'f')
ang=lambda a,b:np.degrees(np.arccos(np.clip((a*b).sum(1)/np.linalg.norm(a,axis=1)/np.linalg.norm(b,axis=1),-1,1)));g=[3,9,12,15,21,24,27,30]
for k,s in enumerate(S):
    m=K==k;print('%-6s follows the clip within %.1f deg, average bar %.1f deg, foot %.1f%% of leg length, variation %.2f'%(s,np.mean([ang(O[m][:,j:j+3],Y[m][:,j:j+3]).mean() for j in g]),np.mean([ang(O0[m][:,j:j+3],Y[m][:,j:j+3]).mean() for j in g]),100*np.linalg.norm(O[m][:,38:40]-Y[m][:,38:40],axis=1).mean(),spread[k].mean()))
q=lambda x:x.detach().numpy().astype('f').ravel();info=[r[2] for r in raw]
hab=np.array([[0,0,i['period'],0,0] for i in info],'f')
a=np.concatenate([np.array([len(S),E,W,H],'f'),hab.ravel(),q(n.e),spread.ravel(),q(n.a.weight),q(n.a.bias),q(n.b.weight),q(n.b.bias),q(n.c.weight),q(n.c.bias),mu,sd]).astype('<f4');a.tofile('dances.afs');print('dances.afs',a.nbytes,'bytes')
np.savez('dances.npz',**{s:r[1] for s,r in zip(S,raw)},**{s+'_p':r[0] for s,r in zip(S,raw)})
