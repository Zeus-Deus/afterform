"""The moving roots must meet the back of Mira's short undercoat, not the old low tail.
The authored bind mesh at 160–162 cm has outer rear cards 7–9 cm behind the head pivot line.
"""

from pathlib import Path
import sys, json, numpy as np

for arg in sys.argv[1:]:
    p = Path(arg)
    r = json.loads((p / "report.json").read_text())
    a = np.genfromtxt(p / "layers.csv", names=True, delimiter=",")
    assert r["shore_mode"] == 2 and r["guides"] >= 4 and len(a) == r["frames"]
    assert "gather_bind" in r, "No exported location for the elastic"
    x, y, z = r["gather_bind"]
    assert abs(x) < 0.65 and -9.1 < y < -6.75 and 160 < z < 162.2, (x, y, z)
    assert abs(r["gather_mask_cm"] - z) < 0.85, "skin/guide height disagreement"
    assert np.max(a["root_error_cm"]) < 0.001 and np.isfinite(a.view(float)).all()
    print("PASS fitted gather", p.name, (x, y, z), "masked at", r["gather_mask_cm"])
