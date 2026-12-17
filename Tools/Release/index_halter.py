"""Index only the new captures. Do not mix 0.6.1 evidence into the baseline."""
from pathlib import Path
import hashlib,sys,csv,json,shutil,zipfile,io
from PIL import Image,ImageChops
R=Path(__file__).resolve().parents[2]
D=R/'Docs';out=D/'Halter';out.mkdir(exist_ok=True)
qa,takes=[Path(x) for x in sys.argv[1:3]]
zip_path=R/'Dist/Afterform-0.6.1-Linux.zip'
def sha(f):
    with f.open('rb') as s:return hashlib.file_digest(s,'sha256').hexdigest()
app=R/'Saved/Lab/ReadyLinux'
files=[app/'Afterform/Binaries/Linux/Afterform-Linux-Shipping',app/'Afterform.sh',*sorted((app/'Afterform/Content/Paks').glob('*'))]
assert len(files)==7
build={p.relative_to(app).as_posix():sha(p)for p in files}
with zipfile.ZipFile(zip_path) as z:
    for key,h in build.items():
        with z.open('Afterform-Linux/'+key)as s:assert hashlib.file_digest(s,'sha256').hexdigest()==h
    assert z.read('Afterform-Linux/Start.html')==(D/'Start.html').read_bytes()
traces=sorted((qa/'instance/Saved/Measurements').glob('*.csv'));assert len(traces)==3
for f,key in zip(traces,('Cycle','Grab','Restored')):
    shutil.copyfile(f,out/(key+'.csv'))
for key in ('HalterFront','HalterBack','HalterRestored'):
    shutil.copyfile(qa/(key+'.png'),out/(key+'.png'))
reports={}
for name in ['FrontDry','FrontWet','BackDry','BackWet','Cap','Sport','Walk','Side','Soft','Retest']:
    p=takes/name;report=json.loads((p/'report.json').read_bytes());count=report['frames'];assert len(list(p.glob('frame*.png')))==count
    record={'report':report,'measurements':sha(p/'series.csv'),'png':[sha(p/f'frame{i:05d}.png')for i in range(count)]}
    if name in ('FrontDry','FrontWet','BackDry','BackWet'):
        plate=Image.open(D/'Images'/('Halter-'+name+'.png')).convert('RGB')
        ref=Image.open(p/'frame00011.png').convert('RGB').crop((640,8,1280,1051))
        assert ImageChops.difference(plate,ref).getbbox() is None
    reports[name]=record
paths=[D/'Start.html',*sorted((D/'Images').glob('Halter*')),*sorted((R/'SourceArt/Lab/Maps').glob('Mira_Halter*.png')),*sorted(p for p in out.glob('*')if p.name!='Index.json')]
record={'version':'0.6.1','build':build,'player_sha256':sha(zip_path),'files':{p.relative_to(R).as_posix():sha(p)for p in paths},'captures':reports,'video_sha256':sha(R/'Dist/Afterform-Halter.mp4')}
(out/'Index.json').write_text(json.dumps(record,indent=2)+'\n')
print('PASS: new player, all four unmodified guide crops,',len(reports),'takes,',sum(len(t['png'])for t in reports.values()),'actual frames and',len(paths),'files')
