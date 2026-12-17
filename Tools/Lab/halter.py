"""Mira's fitted black halter. Pattern in rest metres; no separate undressed texture.
Run via textiles.py --halter on a checkout containing the atlas cache and MPFB inputs.
"""
import numpy as np
import cv2 as cv
from PIL import Image


def sew(X,Y,q,arm,knit,noise,pack,dest,ok,ind,smooth):
    x=np.abs(X)
    # Fully lined panels narrowing to the neck; keep the two sides joined below the V.
    inner=.835+.148*smooth(.0,.071,x)
    # Across the rib cage use arc length rather than X alone. At the side seam
    # the tape tapers into the band instead of ending in a squared off wing.
    arc=x+.84*np.maximum(Y+.119,0.)
    outer=.587+.388*smooth(.218,.063,arc)
    plunge=np.minimum(inner,outer)
    high=(q<plunge)&(q>.55)&(Y<-.017)&(arm<.24)
    wings=(q>.561)&(q<.598+.12*smooth(-.015,-.086,Y))&(Y<-.015)&(arm<.22)
    # From the tips of the panels, the folded tape crosses the shoulders and loops behind the neck.
    strapX=.078-.024*smooth(.90,1.18,q)
    shoulder=(abs(x-strapX)<.0062)&(q>.895)&(q<1.195)&(Y<-.044)&(arm<.19)
    collarHeight=1.158+.078*smooth(-.069,.018,Y)
    nape=(abs(q-collarHeight)<.016)&(Y>=-.057)&(x<.080)&(arm<.17)
    edge=.572+.03*smooth(-.039,.028,Y)+.011*smooth(.132,.0,x)
    under=(abs(q-edge)<.014+.014*smooth(.003,-.108,Y))&(arm<.22)
    # Narrow black ribbon tied at the centre back. Two offset loops and tapered tails.
    bow=np.zeros_like(q);base=.613
    sel=(Y>.002)&(q>.305)&(q<.72)&(x<.084)&(arm<.12)
    sx=X[sel];sz=(q[sel]-base)*.435; field=np.zeros_like(sx)
    def ribbon(ctrl,width,loft):
        a,b,c,d=np.asarray(ctrl);t=np.linspace(0,1,29,dtype='f')[:,None];pts=a*(1-t)**3+3*b*t*(1-t)**2+3*c*t*t*(1-t)+d*t**3
        near=np.full_like(sx,1.0)
        for (u,v),(s,z) in zip(pts,pts[1:]):
            dx=s-u;dy=z-v;f=np.clip(((sx-u)*dx+(sz-v)*dy)/(dx*dx+dy*dy+1e-14),0.,1.)
            near=np.minimum(near,(sx-u-dx*f)**2+(sz-v-dy*f)**2)
        field[:]=np.maximum(field,loft*smooth(width,width*.34,np.sqrt(near)))
    for sign in (-1,1):
        ribbon([(0,0),(.059*sign,.048),(.057*sign,-.023),(0,-.002)],.0046,.84)
        ribbon([(0,0),(.035*sign,-.036),(.012*sign,-.072),(.031*sign,-.096-.014*sign)],.0047,.73)
    field=np.maximum(field,smooth(1,.48,np.hypot(sx/.011,sz/.0085)))
    bow[sel]=field
    top=high|wings|shoulder|nape|under|(bow>.035)
    # A medium-coverage V panel with a high leg and a slim continuous side band.
    # Give the rear a broader sweep. The bridge between the legs always stays covered.
    rear=smooth(-.064,.026,Y)
    rise=.062+.072*smooth(.016,.16,x)+.017*rear
    cut=-.318-.012*rear+(.47+.006*rear)*smooth(.032+.015*rear,.146+.012*rear,x)
    hip=(q<rise)&(q>np.minimum(cut,rise-.0295))&(arm<.13)
    fabric=top|hip
    essential=((Y<-.088)&(q>.584)&(q<.812)&(x<.105)&(arm<.1))|((x<.046)&(q>-.26)&(q<.042)&(arm<.12))
    assert np.all(fabric[essential]), int((essential & ~fabric).sum())
    assert not np.any(fabric[(q>.24)&(q<.33)&(arm<.15)])
    # Subtle charcoal bound edges, black woven panels and cord highlights.
    mask=fabric[ind].astype('uint8');inside=cv.distanceTransform(mask,cv.DIST_L2,5)[ok]
    hem=smooth(5.5,1.0,inside);stitch=np.exp(-((inside-5.8)/.77)**2)*(.6+.4*np.sin(q*540+X*1420))
    seam=(.27*hem+.069*stitch+.43*bow+.029*knit+.009*noise)
    dye=np.array([24,26,32],dtype='f')+(.5*noise+1.6*knit+3*hem+2.6*stitch+14*bow)[:,None]
    rough=157+4.5*noise+4*knit-13*hem-13*bow
    pack('Halter',dye,seam,rough,~fabric,False)
    # Keep the original finish for the face, extremities, and every common exposed patch
    # away from old and new edges. No reference photograph is used in any map.
    prev=np.asarray(Image.open(dest/'Mira_SwimOptics.png'))[:,:,3]>0
    change=cv.dilate(np.uint8(prev|mask),np.ones((19,19),np.uint8))>0
    for slot in ('Base','Rough','Optics','N'):
        out=dest/('Mira_Halter'+slot+'.png');v=np.array(Image.open(out));src=np.array(Image.open(dest/('Mira_Swim'+slot+'.png')))
        v[~change]=src[~change];Image.fromarray(v).save(out,compress_level=4)
    print('Halter: lined panels, tie ribbon, folded binding',fabric.sum(),bow.max(),flush=True)
