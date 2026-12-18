"""A visible wake has local, transient contact; wet tracks need real sole support."""

from pathlib import Path
import sys, json
import numpy as np

for path in map(Path, sys.argv[1:]):
    m = json.loads((path / "report.json").read_text())
    a = np.genfromtxt(path / "layers.csv", names=True, delimiter=",")
    assert "contact_foam" in a.dtype.names and "footprints" in a.dtype.names, (
        "No measured contact rim or wet footfalls"
    )
    assert len(a) == m["frames"] and m["shore_mode"] == 0
    assert np.isfinite(a.view(float)).all()
    if m["reference"] or not (m["mask"] & 4) or m["quality"] == 0:
        assert not a["contact_foam"].any() and not a["footprints"].any() and not m["deck_drops"]
    else:
        f = a["contact_foam"]
        marks = a["footprints"]
        support = a["feet_on_deck"]
        assert 0.28 < max(f) <= 1 and f[-1] < max(f) * 0.06 and np.sum(f > 0.1) > len(f) * 0.25
        assert np.min(np.diff(marks)) >= 0 and 4 <= marks[-1] <= 6
        assert np.all(marks[a["time_s"] < 7.10] == 0)
        starts = np.where(np.diff(marks) > 0)[0] + 1
        assert (support[starts] >= 1).all() and support[-1] == 2 and m["deck_drops"] > 16
        assert max(a["wave_cm"]) < 4.98, "constant saturation is not a wake"
        print("wet marks", len(starts), "steps", a["time_s"][starts].round(2), "deposits", m["deck_drops"])
    print("PASS", path.name, "local crest, drips, footprint contacts and opt-out")
