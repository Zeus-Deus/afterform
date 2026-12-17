"""Measure actual canvas ink bounds on the contact graph, including fractional negative ticks."""

from pathlib import Path
import sys
import shutil
from playwright.sync_api import sync_playwright, expect

root = Path(__file__).resolve().parents[1]
site = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else root / "Docs/Start.html"
source = Path(sys.argv[2]) if len(sys.argv) > 2 else root / "Docs/Examples/Live.csv"
assert source.is_file()
with sync_playwright() as pw:
    browser = pw.chromium.launch(
        headless=True, executable_path=shutil.which("chromium"), args=["--disable-gpu"]
    )
    p = browser.new_page(offline=True, viewport={"width": 1360, "height": 930})
    errors = []
    p.on("pageerror", lambda e: errors.append(str(e)))
    p.on("request", lambda r: errors.append(r.url) if r.url.startswith("http") else None)
    p.add_init_script("""
    window.__ink=[];
    const paint = CanvasRenderingContext2D.prototype.fillText;
    CanvasRenderingContext2D.prototype.fillText = function(t,x,y,...a){
        if(this.canvas.id==='wave'){
            const m=this.measureText(t);
            window.__ink.push([t,x-m.actualBoundingBoxLeft,x+m.actualBoundingBoxRight,
                y-m.actualBoundingBoxAscent,y+m.actualBoundingBoxDescent]);
        }
        return paint.call(this,t,x,y,...a);
    };
    """)
    p.goto(site.as_uri() + "#inspect")
    p.locator("#file").set_input_files(str(source))
    expect(p.locator("#recordName")).to_have_text(source.name)
    p.locator("#events button").nth(1).click()
    p.evaluate("document.fonts.ready")
    count = 0
    for width in (1360, 320, 390, 686, 811, 1024):
        p.set_viewport_size({"width": width, "height": 935})
        for channel in ("surface_mm", "distance_cm", "abdomen_z_mm"):
            p.locator("#channel").select_option(channel)
            ink = p.evaluate("()=>{window.__ink=[];draw();return __ink}")
            assert len(ink) >= 8
            rect = p.locator("#wave").bounding_box()
            for label, x1, x2, y1, y2 in ink:
                assert x1 >= 1 and x2 <= rect["width"] and y1 >= 0 and y2 <= rect["height"], (
                    "Clipped axis ink",
                    width,
                    channel,
                    label,
                    x1,
                    x2,
                    y1,
                    y2,
                )
            assert any(r[0].startswith(("-", "−")) for r in ink)
            axis = [float(t) for t, *_ in ink if not t.endswith(" s")]
            assert (
                len(axis) == 5
                and abs(2 * axis[1] - axis[0]) < 0.0001
                and abs(2 * axis[-2] - axis[-1]) < 0.0001
            )
            p.locator("#wave").scroll_into_view_if_needed()
            rect = p.locator("#wave").bounding_box()
            p.mouse.click(rect["x"] + 1, rect["y"] + 12)
            x = p.locator("#scrub")
            assert int(x.input_value()) == int(x.get_attribute("min"))
            p.mouse.click(rect["x"] + rect["width"] - 1, rect["y"] + 12)
            assert int(x.input_value()) == int(x.get_attribute("max"))
            # Hit the label-aligned grid origin, centre and end, not just clamped margins.
            ticks = [v for v in ink if v[0].endswith(" s")]
            assert len(ticks) >= 3
            mid = ticks[len(ticks) // 2]
            midx = (mid[1] + mid[2]) / 2
            p.mouse.click(rect["x"] + midx, rect["y"] + 12)
            lo, hi = int(x.get_attribute("min")), int(x.get_attribute("max"))
            assert abs(int(x.input_value()) - (lo + hi) / 2) <= max(2, 0.012 * (hi - lo)), (
                width,
                x.input_value(),
                lo,
                hi,
            )
            count += 1
    assert not errors, errors
    browser.close()
print("PASS: no clipped tick labels, pointer aligned to plot at", count, "channel/width combinations")
