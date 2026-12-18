"""A hydrophobic outer layer must not turn off runoff from another material."""

from pathlib import Path
import sys, json
import numpy as np

for path in map(Path, sys.argv[1:]):
    m = json.loads((path / "report.json").read_text())
    a = np.genfromtxt(path / "layers.csv", names=True, delimiter=",")
    assert all(n in a.dtype.names for n in ("fabric_drops", "skin_drops", "hair_drops")), (
        "No per-source runoff"
    )
    for key in ("fabric_drops", "skin_drops", "hair_drops"):
        assert np.min(np.diff(a[key])) >= 0
    if m["reference"] or m["quality"] == 0 or not (m["mask"] & 4):
        assert max(a["fabric_drops"] + a["hair_drops"] + a["skin_drops"]) == 0
    else:
        assert min(a["skin_drops"][-1], a["fabric_drops"][-1]) > 5
        if m["shell"]:
            dry = (a["wet"] < 0.05) & (a["skin_wet"] > 0.2)
            assert dry.sum() > 15 and np.ptp(a["skin_drops"][dry]) > 4, (
                "shell prematurely stops wet skin drips"
            )
            assert np.ptp(a["fabric_drops"][dry]) == 0
            if m["guides"]:
                assert np.ptp(a["hair_drops"][dry]) > 3, "wet hair attached to fabric gate"
        if m["guides"]:
            assert a["hair_drops"][-1] > 6
        else:
            assert a["hair_drops"][-1] == 0
    print(
        "PASS",
        path.name,
        "independent fabric / skin / hair drips",
        *(int(a[k][-1]) for k in ("fabric_drops", "skin_drops", "hair_drops")),
    )
