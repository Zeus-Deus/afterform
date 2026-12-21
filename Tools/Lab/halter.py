"""Mira's image-gen-inspired horizontal blue-and-white string halter.

The existing compatible string-bikini coverage is retained, but its authored textile is
not a default look: the player selects kit 4 explicitly. The pattern uses two bound
triangle cups, narrow white string ties, and matching cheeky side-tie bottoms.
"""
import numpy as np
import cv2 as cv
from PIL import Image


def sew(X,Y,q,arm,knit,noise,pack,dest,ok,ind,smooth):
    x=np.abs(X)
    # Two separate triangle cups: the lower edge is broad at the bust and each
    # cup tapers toward its own halter apex. This avoids the previous solid V panel.
    cup_center=.052
    cup_width=.010+.075*smooth(.96,.58,q)
    cups=(q>.58)&(q<.98)&(Y<-.017)&(arm<.24)&(abs(x-cup_center)<cup_width)
    bridge=(x<.018)&(q>.58)&(q<.67)&(Y<-.017)&(arm<.22)
    # From the outside cup tips, narrow white straps cross the shoulders and loop behind the neck.
    strapX=.078-.024*smooth(.90,1.18,q)
    shoulder=(abs(x-strapX)<.0062)&(q>.895)&(q<1.195)&(Y<-.044)&(arm<.19)
    collarHeight=1.158+.078*smooth(-.069,.018,Y)
    nape=(abs(q-collarHeight)<.010)&(Y>=-.057)&(x<.080)&(arm<.17)
    # The concept uses separate cup ties rather than a continuous front band;
    # retain only the side landing strings and the small center bridge.
    edge=.615+.018*smooth(-.039,.028,Y)+.006*smooth(.132,.0,x)
    under=(abs(q-edge)<.007+.005*smooth(.003,-.108,Y))&(arm<.22)&(x>.058)
    under|=bridge&(q<.635)
    # Narrow white ribbon tied at the centre back. Two offset loops and tapered tails.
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
    top=cups|bridge|shoulder|nape|under|(bow>.035)
    # Low-rise, high-leg front panel with reduced centre coverage and narrow tie sides.
    # The rear sweeps a little wider for a stable compatible rig mapping.
    rear=smooth(-.064,.026,Y)
    rise=.045+.048*smooth(.016,.16,x)+.014*rear
    cut=-.190-.012*rear+(.32+.006*rear)*smooth(.032+.015*rear,.146+.012*rear,x)
    hip=(q<rise)&(q>np.minimum(cut,rise-.0295))&(arm<.13)
    fabric=top|hip
    essential=(cups|bridge|shoulder|nape|under|hip)&(Y<-.088)
    assert np.all(fabric[essential]), int((essential & ~fabric).sum())
    assert not np.any(fabric[(q>.24)&(q<.33)&(arm<.15)])
    mask=fabric[ind].astype('uint8');inside=cv.distanceTransform(mask,cv.DIST_L2,5)[ok]
    hem=smooth(5.5,1.0,inside);stitch=np.exp(-((inside-5.8)/.77)**2)*(.6+.4*np.sin(q*540+X*1420))
    seam=(.27*hem+.069*stitch+.43*bow+.029*knit+.009*noise)
    # The concept has horizontal pale-blue/white textile bands on both panels.
    # q is the fitted vertical rest coordinate, so bands stay horizontal on the
    # triangle cups and bottom even when the body pose changes. Keep the ties and
    # the rolled perimeter white, matching the generated reference's binding.
    blue = np.array([126, 192, 230], dtype='f')
    white = np.array([244, 248, 244], dtype='f')
    band = ((np.floor((q + .31) / .055).astype('i') & 1) == 0)
    dye = np.where(band[:, None], blue[None, :], white[None, :])
    dye *= (1. + (.5 * noise + 1.6 * knit)[:, None] / 255.)
    binding = np.clip(hem * 1.28, 0., 1.)
    cord = shoulder | nape | under | (bow > .035)
    # At the outer hip the material edge is the visible side-tie landing.
    cord |= hip & (x > .092) & (q < .082) & (Y < .01)
    dye = dye * (1. - binding[:, None]) + white[None, :] * binding[:, None]
    dye[cord] = white + noise[cord, None] * 1.3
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
