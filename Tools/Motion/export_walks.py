import numpy as np,json
d=np.load('style.npz');I=json.loads(str(d['info']));N=[str(x) for x in d['names']]
hab=np.array([[I[n][k] for k in('speed','step','period','width','lift')] for n in N],'f')
e,sp=d['e'],d['spread'];h=d['W0'].shape[0]
a=np.concatenate([np.array([len(N),e.shape[1],sp.shape[1],h],'f'),hab.ravel(),e.ravel(),sp.ravel(),d['W0'].ravel(),d['B0'],d['W1'].ravel(),d['B1'],d['W2'].ravel(),d['B2'],d['mu'],d['sd']]).astype('<f4')
a.tofile('walks.afs');print(len(a),a.nbytes,N)
