"""Drop real local data during a recorded review. Pictures must never outlive their data."""

from pathlib import Path
import shutil, sys
from playwright.sync_api import sync_playwright, expect

project = Path(__file__).resolve().parents[1]
site = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else project / "Docs/Start.html"
examples = project / "Docs/Examples"
with sync_playwright() as pw:
    browser = pw.chromium.launch(
        headless=True, executable_path=shutil.which("chromium"), args=["--disable-gpu"]
    )
    p = browser.new_page(viewport={"width": 1260, "height": 930}, offline=True, has_touch=True)
    p.set_default_timeout(3900)
    errors = []
    p.on("pageerror", lambda e: errors.append(str(e)))
    p.on("request", lambda r: errors.append(r.url[:66]) if r.url.startswith("http") else None)
    el = lambda name: p.locator("#" + name)

    def drop(name):
        data = (examples / name).read_text()
        p.evaluate(
            """([s,name])=>{
          const d=new DataTransfer();d.items.add(new File([s],name,{type:'text/csv'}));
          const here=document.querySelector('dialog[open]')||document;
          here.dispatchEvent(new DragEvent('drop',{bubbles:true,cancelable:true,dataTransfer:d}));
        }""",
            [data, name],
        )
        expect(el("recordName")).to_have_text(name)
        assert not p.locator("dialog[open]").count(), "A recording dialog covered the newly imported file"
        expect(el("sampleShot")).to_be_hidden()
        expect(el("pairOpen")).to_be_hidden()
        expect(el("inspect")).to_be_visible()
        expect(el("warn")).to_be_empty()

    p.goto(site.as_uri() + "#inspect")
    el("showRepeat").click()
    el("pairOpen").click()
    el("pairPlay").click()
    drop("Movement.csv")
    expect(el("pairPlay")).to_have_attribute("aria-pressed", "false")
    el("showDepth").click()
    el("stillWrap").click()
    drop("Impulses.csv")
    el("studioTab").click()
    el("expandMira").click()
    drop("Live.csv")
    el("guideTab").click()
    assert el("jumpPair").count() == 1, "Missing direct comparison link next to Enter"
    el("jumpPair").click()
    expect(el("pairedView")).to_be_visible()
    el("pairClose").click()
    expect(el("showRepeat")).to_have_attribute("aria-pressed", "true")
    p.goto(site.as_uri())
    p.reload()
    p.goto(site.as_uri() + "#repeat")
    p.reload()
    expect(el("pairedView")).to_be_visible()
    expect(el("pairPlay")).to_have_attribute("aria-pressed", "false")
    assert not errors, errors
    browser.close()
print("PASS: direct repeat link, all three full-screen views surrender recorded images on CSV drop, offline")
