"""Resolve the transparent lower margin of a fitted short cut in head space.
Run after fittings and fibres, before final RGB/alpha import. No change to body maps or UVs.
"""
from pathlib import Path
import numpy as np
import cv2 as cv
from PIL import Image
from fittings import C, hair_edge, smooth

R=Path(__file__).resolve().parents[2]

def paint():
    fit=np.load(C/'Theo_tailor.npz'); extra=np.load(C/'Theo_extras.npz')
    heads=extra['materials']==4
    tri=fit['p'][extra['f'][heads]]
    uv=extra['uv'][heads]*[2048,-2048]+[-.5,2047.5]
    path=R/'SourceArt/Lab/Maps/Theo_Hair.png'
    tex=np.array(Image.open(path));before=tex.copy()
    assert tex.shape==(2048,2048,4)
    fill=np.zeros((2048,2048),'f')
    # The supplied cards start below the actual ink by almost a centimetre. Fill
    # the gap with tapered, slanted roots, NOT a global alpha threshold adjustment.
    x,y,z=tri.transpose(2,0,1)
    candidate=((abs(x)<6.65)&(y< -8.)&(z>174.75)&(z<179.8)).any(1)
    for t,b in zip(tri[candidate],uv[candidate]):
        x0,y0=np.floor(b.min(0)).astype(int);x1,y1=np.ceil(b.max(0)).astype(int)
        yy,xx=np.mgrid[y0:y1+1,x0:x1+1]
        if abs(np.linalg.det(b[1:]-b[0]))<.01:continue
        weight=(np.stack((xx,yy),2)-b[0])@np.linalg.inv(b[1:]-b[0])
        ok=(weight.min(-1)>=-.0005)&(weight.sum(-1)<1.0005)
        if not ok.any():continue
        x,y,z=(t[0]+weight[ok]@(t[1:]-t[0])).T
        d=z-hair_edge(x)
        gate=smooth(-8.4,-10.65,y)*smooth(6.32,5.25,abs(x))*smooth(1.33,.68,d)
        comb=x+.46*d+.046*np.sin(3.1*x+3.8*d)+.09*np.sin(2.6*x+.33*d)
        strand=.56*np.sin(118.*comb+1.4*np.sin(11.9*comb))+.27*np.sin(64.3*comb+.39*d)+.17*np.sin(177.6*comb-.43*d)
        # Quasi-periodic clumps used to resolve to an evenly serrated
        # second contour. Separate the sparse leading tips from the root bed.
        variation=.057*np.sin(4.3*comb+.27*d)+.052*np.sin(15.7*comb+.36)+.025*np.sin(29.3*comb)
        origin=.47+variation-.51*strand
        ink=smooth(origin-.142,origin+.165,d)*smooth(-.24,.04,d)
        pigment=gate*ink*(.72+.21*np.sin(55*comb+.21))
        np.maximum.at(fill,(yy[ok],xx[ok]),pigment)
    # An anisotropic fringe, not an all-or-nothing stripe. Combine alpha once, in
    # linear coverage space; existing strands and previously opaque pixels are safe.
    a=tex[:,:,3].astype('f')/255.
    add=np.maximum(0,fill-a)
    tex[:,:,3]=np.rint((a+add)*255.).astype('uint8')
    gain=1.+.18*np.sin(11*fill)
    target=(np.array([49.,36.,29.])*gain[:,:,None]).astype('f')
    tex[:,:,:3]=np.uint8(np.clip(tex[:,:,:3].astype('f')*(1-add[:,:,None])+target*add[:,:,None],0,255))
    changed=tex[:,:,3]!=before[:,:,3]
    assert np.all(tex[:,:,3]>=before[:,:,3]) and np.array_equal(tex[fill==0],before[fill==0])
    assert 400<changed.sum()<175000,changed.sum()
    print('Fitted root fibres:',changed.sum(),'texture samples')
    Image.fromarray(tex).save(path)
if __name__=='__main__':
    paint()
