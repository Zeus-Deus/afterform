"""Exercise only a fresh player profile through the private X11 window in Desktop.py."""
from pathlib import Path
import sys,csv
import numpy as np
import cv2 as cv
root=Path(sys.argv[1]);export=root/'instance/Saved/Measurements'
assert (root/'HalterFront.png').is_file(), 'No installed-player Halter selection'
files=sorted(export.glob('*.csv'))
assert len(files)>=2
runs=[list(csv.DictReader(f.open()))for f in files]
assert all(len(r)>100 for r in runs)
ordered=[]
for q in runs[0]:
    p=(q['athlete'],int(q['kit']))
    if not ordered or ordered[-1]!=p:ordered.append(p)
print('wardrobe switch order',ordered)
assert ordered==[('Mira',n) for n in [0,1,2,3,4,0,4]]+[('Theo',n) for n in [0,1,2,3,0]]+[('Mira',4)]
assert all(t['cap']=='0' for t in runs[0] if t['athlete']=='Theo' and int(t['kit']) in (0,1,3))
assert all(t['cap']=='1' for t in runs[0] if t['athlete']=='Theo' and t['kit']=='2')
g=[t for t in runs[1] if t['tool']=='grab'];assert len(g)>90
assert len({r['anchor_tri']for r in g})==1 and all(r['kit']=='4' and r['athlete']=='Mira' for r in g)
assert max(float(r['surface_mm'])for r in g)>9 and min(float(r['surface_mm'])for r in g)<-9
assert g[-1]['held']=='0' and float(g[-1]['distance_cm'])<.1
print('grip',len(g),g[0]['anchor_tri'],[round(fun(float(r['surface_mm'])for r in g),2)for fun in (min,max)])
if '--restart' in sys.argv:
    assert len(files)==3
    assert all(r['kit']=='4' and r['athlete']=='Mira' and r['cap']=='1' for r in runs[-1])
    cfg=next((root/'instance/Saved/Config').rglob('GameUserSettings.ini')).read_text()
    assert all(k in cfg for k in ('Moisture=256','Caps=21','Kit0=4','Kit1=0'))
    for tag in ('HalterFront','HalterBack','HalterGrip','HalterRestored'):
        x=cv.imread(str(root/(tag+'.png')));assert x.shape==(810,1440,3)
    print('PASS: fifth look selected from L and the panel, independent cap/finish, restored on restart')
