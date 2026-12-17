"""Exercise both finishes in each room/outfit without replacing the pose or covering a gap with lighting."""

from pathlib import Path
import sys, json, csv
import numpy as np
import cv2 as cv
from finish_signal import measure

D = Path(sys.argv[1])
dry, wet = D / "KitsCleanLumen", D / "KitsWetLumen"
assert (wet / "report.json").exists(), "Missing the wet all-wardrobe pass"
assert (dry / "series.csv").read_bytes() == (wet / "series.csv").read_bytes()
rows = list(csv.DictReader((dry / "series.csv").open()))
assert len(rows) == 1440
for folder, on in ((dry, False), (wet, True)):
    info = json.loads((folder / "report.json").read_bytes())
    assert info["kits"] == 255 and info["wet_finish"] is on and info["lighting"] == "Lumen"
    assert info["frames"] == 360 and info["bindings_ok"]
for j in range(8):
    above = []
    for i in [19, 25, 33, 40]:
        k = j * 45 + i
        row = rows[k * 4 + 3]
        assert row["athlete"] == ("Mira" if j < 4 else "Theo") and int(row["kit"]) == j % 4
        a, b = [cv.imread(str(g / f"frame{k:05d}.png")) for g in (dry, wet)]
        # A second, fully dry launch can differ by >3 levels on the background
        # when Lumen refreshes the Track walls. Compare local texture energy
        # and large changes against both sides, not just one wall's brightness.
        ok, count, detail = measure(a, b)
        above.append(count)
        assert ok, ("Missing local material contrast", j, k, count, detail)
        assert np.mean(np.all(b[139:909, 793:1127] > 248, 2)) < 0.035
    print(j, above)
    assert min(above) > 780, "No visible film on this kit"
print(
    "PASS: wet and dry optical controls for all eight kits with bit-identical pose, inputs and response data"
)
