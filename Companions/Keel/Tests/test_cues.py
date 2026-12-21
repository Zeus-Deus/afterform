"""Check actual per-frame lift arrow geometry, hit alignment and fixed-clock motion on the packaged file."""

import argparse
import os
import shutil
import socket
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

p = argparse.ArgumentParser(description=__doc__)
p.add_argument("page", type=Path)
a = p.parse_args()
if (
    not __debug__
    or {n for i, n in socket.if_nameindex()} != {"lo"}
    or any(k in os.environ for k in ("DISPLAY", "WAYLAND_DISPLAY", "NODE_OPTIONS", "XAUTHORITY"))
):
    p.error("Use isolated browser")
# Measure real submitted arrow triangles at the actual device scale. The simulation is unmodified.
init = """(()=>{
 const proto=CanvasRenderingContext2D.prototype;
 let t=0, step=0,queue=[];window.requestAnimationFrame=f=>queue.push(f);
 const calls=[];window.report=[];
 for(const name of ['beginPath','lineTo','fill','stroke']){
   const fn=proto[name];proto[name]=function(...args){
    if(this.canvas.id==='scene'){
     if(name==='beginPath')calls.length=0;
     if(name==='lineTo')calls.push(args);
     if(name==='stroke'&&this.strokeStyle==='#f1edbf')window.waterline=calls.slice();
     if(name==='fill'&&this.fillStyle==='#fff0bb'&&calls.length===3){
         const [tip,a,b]=calls;const w=this.canvas.clientWidth,h=this.canvas.clientHeight;
         report.push({x:tip[0],y:tip[1],size:Math.abs(b[0]-a[0]),w,h,step});
     }
    }
    return fn.apply(this,args);
   }
 }
 window.run=(n,dt=1000/30)=>{for(let i=0;i<n;i++){
  const next=queue;queue=[];t+=dt;step++;for(const f of next)f(t);
 }};
})()"""


def check_paddle(page):
    # Compare real mouse clicks to the last stroked profile, not a second water query.
    def tap(x, z, wet):
        px, py, surface = page.evaluate(
            """([x,z])=>{
                const c=document.getElementById('scene'), b=c.getBoundingClientRect();
                const w=c.clientWidth,h=c.clientHeight,scale=Math.min(w/4.25,h*.43);
                const px=Math.round(b.left+w/2+x*scale), py=Math.round(b.top+h*.658-z*scale);
                const u=px-b.left, i=waterline.findIndex(([a])=>a>=u);
                const [a,y]=waterline[i-1],[d,v]=waterline[i];
                return [px,py,b.top+y+(v-y)*(u-a)/(d-a)];
            }""",
            [x, z],
        )
        assert (py >= surface) == wet, (x, z, py, surface)
        feedback = page.locator("#feedback")
        before = feedback.inner_text()
        page.mouse.click(px, py)
        applied = feedback.inner_text() != before
        if applied:
            assert page.evaluate("document.body.dataset.active") == "true"
        return applied

    page.evaluate("document.getElementById('swell').click()")
    assert page.evaluate("document.body.dataset.tick") == "0"
    air = tap(-1.6, 0.10, False)
    page.evaluate("""()=>{
        const click=id=>document.getElementById(id).click();
        click('clear');click('play');run(58);click('play');
    }""")
    assert page.evaluate("document.body.dataset.tick") == "114"
    crest = tap(1.7, 0.14, True)
    page.evaluate("""()=>{
        const click=id=>document.getElementById(id).click();
        click('clear');click('basin');click('grid');click('wash');
        for(let i=0;i<4;i++)click('step');
    }""")
    page.set_viewport_size({"width": 707, "height": 829})
    # Refresh the feedback without clearing the moving grid, and repaint at the new size.
    page.evaluate("document.getElementById('basin').click()")
    assert page.evaluate("document.body.dataset.active") == "true"
    above = tap(1.1, 0.10, False)
    page.evaluate("document.getElementById('basin').click()")
    wash = tap(1.1, 0.03, True)  # above still water but inside the wake
    assert (air, crest, above, wash) == (False, True, False, True), (air, crest, above, wash)
    print("PASS paddle at swell trough and crest, resized active grid")


with sync_playwright() as pw:
    browser = pw.chromium.launch(
        headless=True,
        executable_path=shutil.which("chromium"),
        args=["--disable-gpu", "--disable-extensions", "--disable-background-networking"],
    )
    try:
        for w, h in [(1366, 820), (390, 844), (320, 700)]:
            page = browser.new_page(viewport={"width": w, "height": h}, offline=True, reduced_motion="reduce")
            page.add_init_script(init)
            page.goto(a.page.resolve().as_uri())
            expect(page.locator("body")).to_have_attribute("data-ready", "yes")
            status = page.evaluate("""()=>{
            const el=id=>document.getElementById(id);el('right').click();el('play').click();run(1);report.length=0;run(75);
            let anchor=el('cargo').getBoundingClientRect(), c=el('scene').getBoundingClientRect(),x=anchor.x+anchor.width/2-c.x,y=anchor.y+anchor.height/2-c.y;
            const error=Math.hypot(x-parseFloat(el('cargo').style.left),y-parseFloat(el('cargo').style.top));
            const n=report.length;let safe=report.filter(o=>o.y>=o.h*.658+3), count=report.filter(o=>o.size<7);
            el('left').click();run(75);el('swell').click();run(220);
            return [n,safe.length,count.length,error,report.length,document.body.dataset.tick];}""")
            print(
                "arrow heads, visible below still water, undersize, anchor error px, total heads and ticks",
                w,
                status,
                flush=True,
            )
            n, visible, small, error, total, ticks = status
            assert n == 150 and int(ticks) == 740 and total > 690
            assert visible == n, ("head clipped at the waterline", w, visible, n)
            assert not small and error < 1.1, ("touch marker or arrow undersized", w, small, error)
            if w == 1366:
                page.evaluate("document.getElementById('reset').click()")
                expect(page.locator("body")).to_have_attribute("data-ready", "yes")
                check_paddle(page)
            page.close()
    finally:
        browser.close()
