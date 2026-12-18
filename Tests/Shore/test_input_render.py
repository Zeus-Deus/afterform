"""An accepted hotkey is not a pass if an engine debug binding changed the viewport at the same time."""

from pathlib import Path
import sys, cv2 as cv

p = Path(sys.argv[1])
log = p / "instance/Saved/Logs/Afterform.log"
if log.is_file():
    bad = [
        s[-90:]
        for s in log.read_text(errors="replace").splitlines()
        if "Set new viewmode:" in s or "Ensure condition failed" in s or "Unhandled Exception:" in s
    ]
    assert not bad, bad
for label in ["Fit", "Surface", "Guides", "Pressure", "Stride", "RestoredLab"]:
    im = cv.imread(str(p / (label + ".png")))
    h, w = im.shape[:2]
    roi = im[h // 8 : h * 7 // 8, w // 3 : w * 2 // 3]
    b, g, r = cv.split(roi)
    cast = ((g.astype("f") > r * 1.6) & (g.astype("f") > b * 1.6) & (g > 75)).mean()
    assert cast < 0.18 and cv.cvtColor(roi, cv.COLOR_BGR2GRAY).std() > 14, (label, cast)
print("PASS normal rendered scene after step, quality, guides, pressure and restored legacy lab")
