"""Plate and short motion study. Full-height crops, in-engine lighting, no generated images."""
from pathlib import Path
import sys, csv, json,subprocess
import numpy as np
import cv2 as cv
from PIL import Image,ImageDraw
from boards import header,label,mint,quiet,bg,line,warm,white,font
R=Path(__file__).resolve().parents[2]
D=Path(sys.argv[1]);out=R/'Dist';out.mkdir(exist_ok=True)
def frame(shot,i=11):
    p=D/shot
    assert json.loads((p/'report.json').read_bytes())['bindings_ok']
    with (p/'series.csv').open()as f:state=list(csv.DictReader(f))[i*4+3]
    assert state['athlete']=='Mira' and state['kit']==('3'if shot=='Sport' else '4')
    return Image.open(p/f'frame{i:05d}.png').convert('RGB')
img=Image.new('RGB',(1912,1292),bg);d=header(img,'Halter  /  Mira','POOL DECK      •      LUMEN      /      0.6.1')
for j,(name,title,copy)in enumerate([('FrontDry','Front','Pale-blue/white horizontal stripes'),('Side','Profile','Triangle cups and side ties'),('BackDry','Back','White halter loop and tied band'),('Cap','Pool','Wet finish and cap')]):
    x=40+j*462;src=frame(name);t=src.crop((738,0,1182,1080));img.paste(t,(x,119))
    label(d,x,1231,title,22,mint,660);label(d,x,1264,copy,18,quiet,510)
img.save(out/'Afterform-Halter.jpg',quality=96,subsampling=0);(R/'Docs/Images/Halter.jpg').write_bytes((out/'Afterform-Halter.jpg').read_bytes())
movie=out/'Afterform-Halter.mp4';tmp=out/'Fitting.partial.mp4'
cmd=['ffmpeg','-hide_banner','-v','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s','1560x1040','-r','30','-i','pipe:0','-an','-vcodec','libx264','-preset','medium','-crf','16','-pix_fmt','yuv420p','-movflags','+faststart',str(tmp)]
with subprocess.Popen(cmd,stdin=subprocess.PIPE)as pipe:
    for i in range(156):
        page=Image.new('RGB',(1560,1040),bg);d=ImageDraw.Draw(page)
        for col,(shot,t) in enumerate([('FrontDry','Front  /  Dry'),('Walk','In motion  /  Wet'),('BackDry','Back  /  Dry')]):
            ox=col*520;plate=frame(shot,i//2 if col==1 else 11).crop((670,0,1250,1080)).resize((516,960),Image.Resampling.LANCZOS)
            page.paste(plate,(ox+2,0));label(d,ox+28,1000,t,24,white,590)
        label(d,1530,1000,'MIRA   /   HALTER',18,mint,630,'rm');label(d,1015,1000,'0.5×',19,mint,600,'rm')
        pipe.stdin.write(page.tobytes())
    pipe.stdin.close();assert pipe.wait()==0
v=cv.VideoCapture(str(tmp));assert v.isOpened();errs=[]
for i in range(156):
    ok,x=v.read();assert ok and x.shape==(1040,1560,3)
    if i%2==0:
        src=np.asarray(frame('Walk',i//2).crop((670,0,1250,1080)).resize((516,960),Image.Resampling.LANCZOS));errs.append(cv.absdiff(cv.cvtColor(x[:960,522:1038],cv.COLOR_BGR2GRAY),cv.cvtColor(src,cv.COLOR_RGB2GRAY)).mean())
assert not v.read()[0] and max(errs)<4;v.release();tmp.replace(movie);print('PASS: all 78 moving frames in order; maximum luma error',max(errs),movie.stat().st_size)
