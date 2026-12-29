"""Play the single-file game offline with game input, using real time and the rendered page."""

import argparse
import base64
import hashlib
import os
from pathlib import Path
import re
import shutil
import time

from PIL import Image, ImageChops, ImageStat
from playwright.sync_api import sync_playwright

if not __debug__:
    raise SystemExit('Assertions must be enabled')


def verify_document(source):
    html = source.read_text(encoding='utf-8')
    assert not any(k in html.lower() for k in ('<iframe', '<script src', 'eval(', 'xmlhttprequest(',
                                                'file:///', 'localhost:', '127.0.0.1:', '/home/', '/users/'))
    assert html.count('<script>') == 1 and html.count('</script>') == 1
    code = html.split('<script>')[1].split('</script>')[0]
    assert 'sha256-' + base64.b64encode(hashlib.sha256(code.encode()).digest()).decode() in html
    assert 'wasm-unsafe-eval' in html and "connect-src 'none'" in html
    for credit in ('Three.js', 'MakeHuman', 'ICT-FaceKit', 'Ian Mason', 'LibriSpeech', 'Poly Haven', 'LLVM Exceptions'):
        assert credit in html, credit
    assert 'data:audio/' not in html and not re.search(r'<script[^>]+src=', html, re.I)


def run(page, out, narrow, voice):
    mode = 'narrow' if narrow else 'wide'
    page.set_viewport_size({'width':390,'height':844} if narrow else {'width':1280,'height':780})
    errors = []
    page.on('pageerror', lambda e: errors.append(str(e)[:200]))
    page.on('console', lambda m: errors.append(m.text[:240]) if m.type == 'error' else None)
    page.on('request', lambda r: errors.append('network request') if r.url.startswith(('http:', 'https:')) else None)
    page.goto(args.game.resolve().as_uri())
    try:
        page.locator('body[data-ready=yes]').wait_for(timeout=90000)
    except Exception:
        print(errors, page.locator('#status').text_content()[:300])
        raise
    assert not errors, errors[:4]

    def read():
        return page.locator('body').evaluate('b=>({...b.dataset})')

    def wait(condition, why, timeout=16):
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            state = read()
            if condition(state):
                return state
            if errors:
                raise AssertionError(errors[:4])
            page.wait_for_timeout(40)
        raise AssertionError((why,read()))

    def snap(name):
        file = out / (mode + '-' + name + '.png')
        page.screenshot(path=file,timeout=30000)
        image = Image.open(file).convert('RGB')
        w,h = image.size
        middle = image.crop((w//8,h//4,w*7//8,h*3//4))
        assert max(ImageStat.Stat(middle).stddev) > 12, 'blank gameplay'
        return middle

    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth && document.documentElement.scrollHeight <= innerHeight')
    inside = page.evaluate('''() => [...document.querySelectorAll('button:not([disabled])')].every(b=>{
        const r=b.getBoundingClientRect();return !r.width || (r.left>=0 && r.right<=innerWidth+.5 && r.top>=0 && r.bottom<=innerHeight+.5);
    })''')
    assert inside, 'control off screen'
    initial = read()
    assert int(initial['score']) == 0 and int(initial['bones']) >= 16
    before = snap('start')
    if narrow:
        p = page.locator('#right').bounding_box()
        session = page.context.new_cdp_session(page)
        session.send('Input.dispatchTouchEvent', {'type':'touchStart','touchPoints':[
            {'x':p['x']+p['width']/2,'y':p['y']+p['height']/2}]})
    else:
        page.keyboard.down('ArrowRight')
    moving = wait(lambda s: float(s['distance']) > 1 and int(s['landings']) >= 2, 'movement')
    after = snap('moving')
    assert max(ImageStat.Stat(ImageChops.difference(before,after)).mean) > 2
    got = wait(lambda s: int(s['score'])>0, 'first marker')
    if narrow:
        session.send('Input.dispatchTouchEvent', {'type':'touchEnd','touchPoints':[]})
    else:
        page.keyboard.up('ArrowRight')
    assert float(got['peakFoam'])>.05 and float(got['peakHair'])>.0001 and float(got['peakCloth'])>.005
    assert float(got['peakBody'])>.0001 and float(got['peakFace'])>.05
    assert not errors, errors
    page.locator('#splash').click()
    wait(lambda s: int(s['splashes'])>int(got['splashes']), 'splash')
    snap('splash')
    page.keyboard.press('Escape')
    stopped=wait(lambda s:s['paused']=='yes','pause')
    snap('paused')
    page.wait_for_timeout(400)
    assert read()['tick']==stopped['tick']
    page.locator('#pause').click()
    wait(lambda s:int(s['tick'])>int(stopped['tick'])+2,'resume')
    def keyboard_splash(view):
        previous = int(read()['splashes'])
        page.keyboard.press('Space')
        state = wait(lambda s: int(s['splashes']) > previous or s['view'] != view or s['paused']=='yes',
                     'Space after pointer activation')
        assert int(state['splashes']) == previous + 1 and state['view']==view and state['paused']=='no', state
    keyboard_splash('trail')
    page.locator('#camera').click()
    wait(lambda s:s['view']=='portrait','portrait')
    keyboard_splash('portrait')
    snap('face')
    if voice and not narrow:
        page.locator('input[type=file]').set_input_files(str(voice.resolve()))
        spoken=wait(lambda s: float(s['peakJaw'])>.04 and s['speaking']=='yes','file speech')
        snap('speaking')
        print('PASS local speech reacts to sample',spoken['peakJaw'])
    page.locator('#camera').click()
    wait(lambda s:s['view']=='trail','trail')
    page.keyboard.down('ArrowLeft')
    wait(lambda s:float(s['distance'])<float(got['distance'])-.18,'turn back')
    page.keyboard.up('ArrowLeft')
    page.keyboard.down('ArrowRight')
    end=wait(lambda s:s['state']=='finished','finish',55)
    page.keyboard.up('ArrowRight')
    assert end['score']==end['total'] and int(end['score'])>=3
    snap('finished')
    page.locator('#restart').click()
    restarted=wait(lambda s: s['state']=='playing' and s['score']=='0' and float(s['distance'])<.1,'restart')
    assert restarted['landings']=='0' and restarted['splashes']=='0' and not errors, errors
    print('PASS',mode,moving['renderer'], 'footfalls',end['landings'],'score',end['score'],
          'peak hair / cloth / body / face / foam',*[end['peak'+k] for k in ['Hair','Cloth','Body','Face','Foam']])


parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('game', type=Path)
parser.add_argument('out',type=Path)
parser.add_argument('--voice',type=Path)
parser.add_argument('--headed',action='store_true')
parser.add_argument('--wide-only',action='store_true')
args = parser.parse_args()
assert args.game.is_file(), 'No standalone browser game'
verify_document(args.game)
args.out.mkdir(parents=True,exist_ok=False)
with sync_playwright() as pw:
    flags = ['--ozone-platform=x11','--enable-gpu','--use-gl=angle','--use-angle=gl','--ignore-gpu-blocklist'] if args.headed else [
        '--use-angle=swiftshader','--enable-unsafe-swiftshader']
    browser = pw.chromium.launch(executable_path=os.getenv('CHROMIUM') or shutil.which('chromium'),headless=not args.headed,args=flags)
    try:
        for mobile in ([False] if args.wide_only else [False,True]):
            client=browser.new_context(offline=True,has_touch=mobile,device_scale_factor=1)
            run(client.new_page(),args.out,mobile,args.voice)
            client.close()
    finally:
        browser.close()
