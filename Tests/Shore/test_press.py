"""A visible glove alone is not contact: expect a time-varying fabric reaction and a moving live tissue signal."""

from pathlib import Path
import sys, csv

p = Path(sys.argv[1])
r = list(csv.DictReader((p / "layers.csv").open()))
get = lambda k: [float(x[k]) for x in r]
load = get("body_load")
off = get("body_cm")
tips = get("pressure_cm")
print(p.name, max(load), max(off), max(tips))
assert max(tips) > 1.3 and max(load) > max(load[:6]) + 125 and max(off) > max(off[:6]) + 0.04
if len(sys.argv) > 2:
    q = list(csv.DictReader((Path(sys.argv[2]) / "layers.csv").open()))
    assert len(q) == len(r)
    for i, j in zip(r, q):
        assert all(
            i[k] == j[k]
            for k in (
                "time_s",
                "mode",
                "quality",
                "features",
                "root_x",
                "root_z",
                "head_x",
                "head_y",
                "head_z",
                "pressure_cm",
            )
        )
        assert float(j["body_load"]) == 0 and float(j["feed_count"]) == 0
    gap = max(abs(float(i["body_cm"]) - float(j["body_cm"])) for i, j in zip(r, q))
    assert gap > 0.04
    print("PASS feedback made a measurable difference under identical input", gap, "cm")
