"""Each physical side of the wipe must be identifiable even if the main control is offscreen."""

from pathlib import Path
import sys, shutil
from playwright.sync_api import sync_playwright, expect

root = Path(__file__).resolve().parents[1]
site = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else root / "Docs/Start.html"
assert "wipeSide" in site.read_text(), "No labels on the compared photographs"
with sync_playwright() as pw:
    browser = pw.chromium.launch(
        headless=True, executable_path=shutil.which("chromium"), args=["--disable-gpu"]
    )
    p = browser.new_page(viewport={"width": 1340, "height": 920}, offline=True)
    p.goto(site.as_uri() + "#studio")
    for i, labels in enumerate(
        [("HDR", "Lumen"), ("Dry", "Wet"), ("Fitted", "Strands"), ("Shade", "Bright")]
    ):
        if i == 1:
            p.locator("#compareVariant").click()
        if i == 2:
            p.locator("#hairDetail").click()
        if i == 3:
            p.locator("#looks button").nth(4).click()
            p.locator("#compareVariant").click()
        for width in (320, 390, 860, 1340):
            p.set_viewport_size({"width": width, "height": 855})
            p.locator("#lookSplit").click()
            for k in (0, 1):
                plate = p.locator("#picks .plates").nth(k)
                box = plate.bounding_box()
                x = box["x"] + box["width"] / 2
                for j in (0, 1):
                    label = plate.locator(".wipeSide").nth(j)
                    expect(label).to_have_text(labels[j])
                    expect(label).to_be_visible()
                    r = label.bounding_box()
                    assert r["x"] >= box["x"] and r["x"] + r["width"] <= box["x"] + box["width"] + 1
                    assert r["x"] + r["width"] < x - 1 if j == 0 else r["x"] > x + 1, (i, width, j, box, r)
            if i == 2 and width == 320:
                p.screenshot(path=str(root / "Saved/Lab/GuideQA/labeledHair.png"), full_page=True)
            p.locator("#lookHDR").click()
            expect(p.locator("#picks .wipeSide").nth(1)).to_be_hidden()
            p.locator("#lookLumen").click()
            expect(p.locator("#picks .wipeSide").nth(0)).to_be_hidden()
    browser.close()
print("PASS: both sides of each comparison are labeled and labels never cross the split line")
