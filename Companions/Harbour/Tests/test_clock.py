"""Drive only the presentation clock, then inspect the displayed results and export."""

import argparse
import csv
import os
import shutil
import socket
from pathlib import Path

from playwright.sync_api import sync_playwright

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("page", type=Path)
args = parser.parse_args()
if not __debug__:
    parser.error("Assertions must be enabled")
if {name for _, name in socket.if_nameindex()} != {"lo"} or any(
    key in os.environ for key in ("DISPLAY", "WAYLAND_DISPLAY", "NODE_OPTIONS", "XAUTHORITY")
):
    parser.error("An isolated network namespace and headless environment are required")

with sync_playwright() as pw:
    browser = pw.chromium.launch(
        headless=True,
        executable_path=shutil.which("chromium"),
        args=["--disable-background-networking", "--disable-extensions", "--disable-gpu"],
    )
    page = browser.new_page(offline=True, viewport={"width": 938, "height": 730}, accept_downloads=True)
    faults = []
    page.on("pageerror", lambda e: faults.append(str(e)))
    page.on("request", lambda r: faults.append(r.url[:36]) if r.url.startswith(("http:", "https:")) else None)
    page.add_init_script("""let calls=new Map(),seq=0;
        window.requestAnimationFrame=f=>{calls.set(++seq,f);return seq};
        window.cancelAnimationFrame=i=>calls.delete(i);
        window.pulse=t=>{const batch=[...calls.values()];calls.clear();for(const f of batch)f(t);};""")
    page.goto(args.page.resolve().as_uri())
    page.wait_for_selector("body[data-ready=yes]", state="attached", timeout=6000)
    checks = page.evaluate("""() => {
      const get=id=>document.getElementById(id);
      const input=(id,n)=>{get(id).value=n;get(id).dispatchEvent(new Event('input',{bubbles:true}))};
      const read=()=>({...document.body.dataset, zoneText:get('zone').textContent,
                      level:get('datum').textContent,disabled:get('height').disabled});
      get('stream').dispatchEvent(new KeyboardEvent('keydown',{key:'End'}));const dry=read();
      for(let i=0;i<7;i++)get('stream').dispatchEvent(new KeyboardEvent('keydown',{key:'ArrowLeft'}));
      input('height',-20); const bed=read();
      const airmax=Number(get('air').max);get('reset').click();const freq=[];
      for(const hz of [24,30,60,120,144]){
          get('cycle').click();for(let j=0;j<=hz*5;j++)pulse(j*1000/hz);freq.push(read());
      }
      get('play').click();pulse(5000);pulse(5900);const catchup=read();
      get('reset').click();get('cycle').click();pulse(0);pulse(100);get('play').click();pulse(3000);
      const stopped=read();get('step').click();const stepped=read();get('play').click();pulse(39000);
      const resumed=read();get('reverse').click();pulse(39050);const manual=read();
      for(let i=1;i<=180;i++)pulse(39050+i*1000/30);
      get('play').click(); const rolling=read();
      return {dry,bed,airmax,freq,catchup,stopped,stepped,resumed,manual,rolling};
    }""")
    assert all(
        r["tick"] == "300" and r["playing"] == "false" and abs(float(r["cotton"]) - 0.770268) < 2e-5
        for r in checks["freq"]
    )
    keys = ("catchup", "stopped", "stepped", "resumed", "manual", "rolling")
    assert [int(checks[s]["tick"]) for s in keys] == [306, 6, 7, 7, 10, 370]
    assert checks["manual"]["cycle"] == "false" and checks["manual"]["playing"] == "true"
    assert checks["bed"]["zoneText"] == "Below bed" and checks["bed"]["immersion"] == "0"
    assert checks["dry"]["disabled"] and "bank" in checks["dry"]["level"].lower()
    assert checks["airmax"] == 20  # The stock material curve saturates at 200 cm/s.
    with page.expect_download(timeout=6000) as ev:
        page.evaluate("document.getElementById('save').click()")
    with ev.value.path().open(newline="") as stream:
        rows = list(csv.DictReader(stream))
    assert [int(row["tick"]) for row in rows] == list(range(70, 371))
    assert all(float(row["drag_n"]) < 0 and float(row["immersed"]) == 1 for row in rows)
    assert not faults, faults
    browser.close()
print("PASS 24/30/60/120/144 Hz, catch-up, pause, manual override, bank, bed, rolling CSV")
