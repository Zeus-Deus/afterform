"""Use exact downloads, replay emitted responses in Node and check several browser clocks."""

import argparse
import csv
import json
import math
import os
import shutil
import socket
import subprocess as sp
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

p = argparse.ArgumentParser(description=__doc__)
p.add_argument("page", type=Path)
p.add_argument("out", type=Path)
a = p.parse_args()
if (
    not __debug__
    or {n for i, n in socket.if_nameindex()} != {"lo"}
    or any(k in os.environ for k in ("DISPLAY", "WAYLAND_DISPLAY", "NODE_OPTIONS", "XAUTHORITY"))
):
    p.error("Use isolated, offline Chromium with assertions enabled")
source = a.page.resolve()
assert source.is_file()
root = a.out.resolve()
root.mkdir(mode=0o700)
err = []
shim = """(()=>{
 let queue=new Map(),seq=0,t=0;
 window.requestAnimationFrame=f=>{queue.set(++seq,f);return seq};
 window.cancelAnimationFrame=h=>queue.delete(h);
 window.drive=duration=>{const before=queue;queue=new Map();t+=duration;for(const f of before.values())f(t);return queue.size};
})()"""


# Do not use locator.click() to wait for stable layout against a deliberately stopped rAF.
def clicks(page, items):
    page.evaluate("ids=>ids.forEach(id=>document.getElementById(id).click())", items.split())


def frames(page, n, hz):
    return page.evaluate(
        """([n,hz])=>{let count=0;for(let i=0;i<n;i++)count=Math.max(count,drive(1000/hz));return [count,{...document.body.dataset}]}""",
        [n, hz],
    )


with sync_playwright() as pw:
    browser = pw.chromium.launch(
        headless=True,
        executable_path=shutil.which("chromium"),
        args=["--disable-background-networking", "--disable-extensions", "--disable-gpu"],
    )
    try:
        page = browser.new_page(
            viewport={"width": 1310, "height": 920},
            offline=True,
            accept_downloads=True,
            reduced_motion="reduce",
        )
        page.add_init_script(shim)
        page.on("pageerror", lambda e: err.append(str(e)[:160]))
        page.on("console", lambda m: err.append(m.text[:160]) if m.type == "error" else None)
        page.on(
            "request", lambda r: err.append(r.url[:65]) if r.url.startswith(("http:", "https:")) else None
        )
        page.goto(source.as_uri())
        body = page.locator("body")
        expect(body).to_have_attribute("data-ready", "yes")
        assert page.locator("#saveData").is_disabled()
        page.evaluate("document.querySelector('summary').click()")

        def save(key, name):
            with page.expect_download(timeout=6000) as pending:
                clicks(page, key)
            transfer = pending.value
            assert transfer.suggested_filename == name
            path = root / name
            transfer.save_as(str(path))
            return path

        for key, name in [("saveModule", "AfterformKeel.mjs"), ("saveTender", "Tender.mjs")]:
            token = save(key, name)
            assert token.read_bytes() == (source.parent / name).read_bytes(), name
        clocks = []
        for hz in [24, 30, 60, 90, 120, 144]:
            clicks(page, "reset")
            expect(body).to_have_attribute("data-ready", "yes")
            expect(body).to_have_attribute("data-tick", "0")
            clicks(page, "swell right wash play")
            assert frames(page, 1, hz)[1]["tick"] == "0"
            active, x = frames(page, hz * 2, hz)
            assert x["tick"] == "120" and active == 1 and x["running"] == "true", x
            clicks(page, "play")
            assert frames(page, 1, 0.1)[1]["tick"] == "120"
            clicks(page, "grid discard left play")
            assert frames(page, 1, hz)[1]["tick"] == "120"
            _, y = frames(page, hz * 2, hz)
            assert y["tick"] == "240" and y["method"] == "grid"
            clicks(page, "play")
            clocks.append([x["angle"], x["right"], y["angle"], y["right"]])
        assert len({tuple(v) for v in clocks}) == 1, clocks
        data = save("saveData", "Keel.csv")
        rows = list(csv.DictReader(data.read_text().splitlines()))
        assert len(rows) == 240 and all(
            int(row["step"]) == j + 1
            and float(row["time_s"]) == (j + 1) / 60
            and row["wake"] == ("rings" if j < 120 else "grid")
            and row["source"] == "swell"
            for j, row in enumerate(rows)
        )
        # A long display stall must not make the game replay seconds at once.
        clicks(page, "play")
        frames(page, 1, 30)
        assert frames(page, 1, 0.1)[1]["tick"] == "246"
        clicks(page, "play")
        before = page.evaluate("document.body.dataset.tick")
        assert frames(page, 1, 0.1)[1]["tick"] == before
        clicks(page, "reset")
        expect(body).to_have_attribute("data-ready", "yes")
        expect(body).to_have_attribute("data-tick", "0")
        assert page.locator("#saveData").is_disabled()
        assert not err, err
    finally:
        browser.close()

replay = """import {createKeel} from './AfterformKeel.mjs';import {makeTender,newSea,swell} from './Tender.mjs';
const w=await newSea(createKeel),f=makeTender(w);if(!f.use(swell)||!f.setCargo(1)||!f.splash(1.1))throw Error('input');
for(let i=0;i<240;i++){
 if(i===120&&(!w.setWakes('grid',{discard:true})||!f.setCargo(-1)))throw Error('change');
 if(!f.tick())throw Error('coverage');const s=f.read();
 console.log(JSON.stringify([s.tick,s.timeS,s.offset,s.heave,s.angle,s.points[0].upN,s.points[1].upN,s.weightN,s.momentNm]));}"""
keys = [
    "step",
    "time_s",
    "rail_m",
    "heave_m",
    "angle_rad",
    "left_force_N",
    "right_force_N",
    "weight_N",
    "net_moment_Nm",
]
raw = sp.check_output(
    ["node", "--input-type=module", "-e", replay], cwd=root, text=True, timeout=20
).splitlines()
diff = 0
for line, row in zip(raw, rows, strict=True):
    for key, v in zip(keys, json.loads(line), strict=True):
        dv = abs(float(row[key]) - v)
        assert math.isfinite(dv) and dv < 1e-5, (key, dv)
        diff = max(diff, dv)
print(
    "PASS: 6 display cadences, pause/resume, six-step cap, two byte-identical downloads and replay of",
    len(rows),
    "CSV steps; largest numeric delta",
    diff,
)
