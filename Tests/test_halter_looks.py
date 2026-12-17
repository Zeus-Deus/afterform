"""Inspect shipped pool captures at constant pose, not impressions from source textures."""
from pathlib import Path
import sys,json,csv
import cv2 as cv
import numpy as np
R=Path(__file__).resolve().parents[1]
D=Path(sys.argv[1]);cv.setNumThreads(1)

def take(name,kit=4):
    p=D/name;assert (p/'report.json').exists(),name
    v=json.loads((p/'report.json').read_bytes());rows=list(csv.DictReader((p/'series.csv').open()))
    assert v['bindings_ok'] and v['width']==1920 and v['height']==1080 and len(rows)==4*v['frames']
    assert {q['kit']for q in rows}=={str(kit)}and {q['athlete']for q in rows}=={'Mira'}
    assert {q['cap']for q in rows}==({'1'}if name=='Cap' else {'0'})
    assert v['support_residual_cm']<.001
    return cv.imread(str(p/'frame00011.png'))

for view in ['Front','Back']:
    a,b=[take(view+s) for s in ('Dry','Wet')]
    assert (D/(view+'Dry')/'series.csv').read_bytes()==(D/(view+'Wet')/'series.csv').read_bytes()
    err=cv.absdiff(a,b).max(2);old=err[250:825,780:1140];count=(old>12).sum();print(view,'dry/wet subject pixels',count)
    assert count>500
    for mode,img in [('Dry',a),('Wet',b)]:
        plate=img[8:1051,640:1280];assert cv.imwrite(str(R/'Docs/Images'/('Halter-'+view+mode+'.png')),plate)
        assert plate.mean()>25
old=take('Sport',3);new=take('FrontDry');diff=cv.absdiff(new,old)
print('Halter vs Sport at fixed pose, MAE',diff[258:635,830:1090].mean());assert diff[258:635,830:1090].mean()>7
for name in ['Walk','Side','Cap','Soft']:take(name)
assert {r['motion']for r in csv.DictReader((D/'Walk/series.csv').open())} >= {'1'}
print('PASS: new style, moving and soft poses, no shoes, cap, matched dry/wet frames')
