"""Show actual front and back stills, a dry/wet comparison, and one measured export offline."""
from pathlib import Path
import sys,shutil,csv,base64,io
from playwright.sync_api import sync_playwright,expect
from PIL import Image,ImageChops,ImageStat
R=Path(__file__).resolve().parents[1]
site=Path(sys.argv[1]).resolve()
assert 'id="halterDetail"' in site.read_text(), 'No Halter in the offline wardrobe'
with sync_playwright() as pw:
    browser=pw.chromium.launch(headless=True,executable_path=shutil.which('chromium'),args=['--disable-gpu'])
    p=browser.new_page(viewport={'width':1360,'height':910},offline=True,has_touch=True)
    p.set_default_timeout(3700);errors=[]
    p.on('pageerror',lambda e:errors.append(str(e)));p.on('request',lambda r:errors.append(r.url)if r.url.startswith('http')else None)
    p.goto(site.as_uri()+'#studio');p.locator('#halterDetail').click()
    expect(p.locator('#lookName')).to_contain_text('Halter')
    for key,view in [('Mira','Front'),('Theo','Back')]:
        expect(p.locator('#caption'+key)).to_contain_text(view)
        for mode,finish in [('HDR','Dry'),('Lumen','Wet')]:
            el=p.locator('#look'+key+mode);data=el.evaluate('async e=>{await e.decode();return [e.alt,e.naturalWidth,e.src]}')
            assert data[1]>=540 and 'Mira' in data[0] and 'Theo' not in data[0] and finish in data[0]
            im=Image.open(io.BytesIO(base64.b64decode(data[2].split(',')[1]))).convert('RGB')
            orig=Image.open(R/'Docs/Images'/('Halter-'+view+finish+'.png')).convert('RGB');assert im.size==orig.size
            assert max(ImageStat.Stat(ImageChops.difference(im,orig)).mean)<4.0
    for width in [1360,960,760,390,320]:
        p.set_viewport_size({'width':width,'height':860});assert p.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
        p.locator('#lookHDR').tap();assert p.locator('#splitLight').input_value()=='100'
        p.locator('#lookLumen').tap();assert p.locator('#splitLight').input_value()=='0'
        p.locator('#lookSplit').tap();p.locator('#expandTheo').tap();expect(p.locator('#zoomLabel')).to_contain_text('Mira');p.keyboard.press('Escape')
        if width in [1360,390]:p.screenshot(path=str(R/'Saved/Lab'/f'Halter-{width}.png'),full_page=True)
    p.get_by_role('button',name='Training',exact=True).click();expect(p.locator('#captionTheo')).to_contain_text('Theo')
    if len(sys.argv)>2:
        f=Path(sys.argv[2]);r=list(csv.DictReader(f.open()));assert any(t['kit']=='4' for t in r)
        p.locator('#inspectTab').click()
        p.locator('#file').set_input_files(str(f));expect(p.locator('#warn')).to_be_empty();expect(p.locator('#recordName')).to_have_text(f.name)
        p.locator('#events button').first.click();expect(p.locator('#settings')).to_contain_text('Halter')
    browser.close();assert not errors,errors
print('PASS: front/back, wet and dry match cooked frames, controls and zoom at 5 widths, offline')
